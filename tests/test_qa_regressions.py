from __future__ import annotations

import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace

import pytest

from gamedevrag import cli
from gamedevrag.bilingual import expand_bilingual_query
from gamedevrag.config import load_settings
from gamedevrag.embedder import OnnxBGEEmbedder
from gamedevrag.mcp_server import server as mcp_server
from gamedevrag.references import get_design_reference
from gamedevrag.models import ChunkRecord, DocumentRecord, GuardrailIssue, SectionRecord
from gamedevrag.retrieval.engine import RetrievalEngine
from gamedevrag.storage.sqlite_store import SQLiteStore, _safe_fts_query
from gamedevrag.text_utils import extract_code_symbols, split_preserving_code


def test_bilingual_stops_vietnamese_fillers_and_dedupes_phrases() -> None:
    expanded, tokens, _symbols, _intent = expand_bilingual_query(
        "lam sao de nhan vat dash qua ho sau ma khong ket"
    )
    assert len(tokens) == len(dict.fromkeys(tokens))
    for sw in ("lam", "sao", "de", "ma", "khong"):
        assert sw not in tokens
    assert expanded.count("PlayerDash") == 1
    assert expanded.count("Pit_Water") == 1

    fts_expr = _safe_fts_query(["and", "or", "the", "Rigidbody2D", "lam"], ["Rigidbody2D.linearVelocity"])
    assert '"and"' not in fts_expr
    assert '"lam"' not in fts_expr
    assert '"Rigidbody2D"' in fts_expr

    # Accented Vietnamese content words must NOT collide with English/unaccented stopwords
    assert "vẽ" in expand_bilingual_query("vẽ sprite pixel art")[1]
    assert "đồ" in expand_bilingual_query("chế đồ bán shop")[1]
    assert "độ" in expand_bilingual_query("tốc độ di chuyển")[1]
    assert "tố" in expand_bilingual_query("nguyên tố lửa băng")[1]
    assert "cân" in expand_bilingual_query("cân bằng kinh tế")[1]
    assert "thể" in expand_bilingual_query("vật thể va chạm")[1]
    vi_stop_toks = expand_bilingual_query("làm sao để nhân vật về đích")[1]
    assert "về" not in vi_stop_toks and "làm" not in vi_stop_toks


def test_extract_code_symbols_keeps_uppercase_tech_terms_and_underscores() -> None:
    tech = "IL2CPP HLSL GLSL JSON YAML DOTS ECS SRP PPU LOD UGUI AABB TMP_Text"
    syms = extract_code_symbols(tech)
    for expected in ("IL2CPP", "HLSL", "GLSL", "JSON", "YAML", "DOTS", "ECS", "SRP", "PPU", "LOD", "UGUI", "AABB", "TMP_Text"):
        assert expected in syms
    assert extract_code_symbols("AND OR NOT NEAR") == []


def test_inline_and_unclosed_fences_always_balance_in_chunks() -> None:
    malformed = (
        "1. Create a new C# script in Unity.\n"
        "2. Add the Input System statement to your script: ```\n"
        "using UnityEngine.InputSystem;\n"
        "```\n"
        "3. Declare fields:\n"
        "```csharp\nInputAction moveAction;\n```\n\n"
        "Single line: ```int x = 1;```\n\n"
        "4. Trailing incomplete fence:\n"
        "```csharp\nVector2 move = Vector2.zero;\n"
    )
    chunks = split_preserving_code(malformed, max_chars=240)
    assert chunks
    for chk in chunks:
        assert chk.count("```") % 2 == 0, f"Unbalanced fence in chunk:\n{chk}"

    # Valid code blocks containing string literals with odd backticks must stay intact without bogus extra fences
    literal_fence_md = 'Intro text.\n\n```csharp\nvar marker = "```";\nvar x = 42;\n```\n\nOutro text.'
    lit_chunks = split_preserving_code(literal_fence_md, max_chars=240)
    assert len(lit_chunks) == 1
    assert 'var marker = "```";\nvar x = 42;' in lit_chunks[0]
    assert lit_chunks[0].count("```") == 3


def test_read_document_rejects_missing_section_and_clamps_bounds(tmp_path: Path) -> None:
    store = SQLiteStore(tmp_path / "test.sqlite3")
    try:
        doc = DocumentRecord(
            doc_id="doc_bounds",
            title="Bounds Doc",
            tier="playbook",
            domain="foundation",
            engine_scope="unity",
            unity_version="6000.3",
            validation_status="deprecated_warn",
            raw_markdown="0123456789ABCDEF",
            content_hash="abc",
        )
        sec = SectionRecord(
            section_id="doc_bounds__sec_000",
            doc_id="doc_bounds",
            heading="Intro",
            section_order=0,
            section_kind="overview",
            content="SectionBody123",
            char_count=14,
        )
        chk = ChunkRecord(
            chunk_id="doc_bounds__chk_0000",
            doc_id="doc_bounds",
            section_id="doc_bounds__sec_000",
            tier="playbook",
            domain="foundation",
            engine_scope="unity",
            unity_version="6000.3",
            trust_tier=1,
            validation_status="approved",
            heading="Intro",
            symbols=[],
            content="SectionBody123",
            chunk_order=0,
        )
        store.upsert_document(
            doc,
            [sec],
            [chk],
            [],
            [],
            [
                GuardrailIssue(
                    rule_id="warn",
                    severity="warning",
                    line_no=1,
                    snippet="x",
                    message="w",
                    replacement="y",
                )
            ],
        )

        with pytest.raises(ValueError, match="not found"):
            store.read_document("doc_bounds", section_id="missing_section")

        res = store.read_document("doc_bounds", offset=-10, limit=0)
        assert res is not None
        assert res["content"] == "0"
        assert store.count_review_queue() == 1
        assert len(store.review_queue(limit=1)) == 1
    finally:
        store.close()


def test_mcp_get_engine_cold_start_is_thread_safe(monkeypatch: pytest.MonkeyPatch) -> None:
    orig_engine = mcp_server._ENGINE
    init_calls = 0
    counter_lock = threading.Lock()

    class DummyEngine:
        def __init__(self, *, read_only: bool = True) -> None:
            nonlocal init_calls
            assert read_only is True
            with counter_lock:
                init_calls += 1
            time.sleep(0.05)
            self.embedder = object()
            self.vector_store = object()

    mcp_server._ENGINE = None
    monkeypatch.setattr(mcp_server, "RetrievalEngine", DummyEngine)
    try:
        barrier = threading.Barrier(6)

        def worker() -> int:
            barrier.wait(timeout=5)
            return id(mcp_server._get_engine())

        with ThreadPoolExecutor(max_workers=6) as pool:
            ids = list(pool.map(lambda _i: worker(), range(6)))

        assert init_calls == 1
        assert len(set(ids)) == 1
    finally:
        mcp_server._ENGINE = orig_engine


def test_cli_lookup_api_uses_read_only_engine(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[bool] = []

    class FakeEngine:
        def __init__(self, _settings, *, embedder_name: str = "hash", read_only: bool = True) -> None:
            seen.append(read_only)

        def lookup_unity_api(self, _query: str, **_kwargs):
            return []

        def close(self) -> None:
            pass

    monkeypatch.setattr(cli, "RetrievalEngine", FakeEngine)
    rc = cli.cmd_lookup_api(
        SimpleNamespace(query="Rigidbody2D", version="6000.3", kind=None, product=None, limit=5)
    )
    assert rc == 0
    assert seen == [True]


def test_live_qa_regressions_against_built_indexes() -> None:
    settings = load_settings()
    if not settings.sqlite_db.exists():
        pytest.skip("Built sqlite index not present")

    eng = RetrievalEngine(settings, read_only=True)
    try:
        for blank in ("", "   \n\t "):
            with pytest.raises(ValueError):
                eng.search_playbooks(blank)
            with pytest.raises(ValueError):
                eng.search_evidence(blank)
            with pytest.raises(ValueError):
                eng.search_pitfalls(blank)
            with pytest.raises(ValueError):
                eng.lookup_unity_api(blank)

        dash_res = eng.search_playbooks("lam sao de nhan vat dash qua ho sau ma khong ket", limit=3)
        doc_ids = [r["doc_id"] for r in dash_res["results"]]
        assert "pb_movement_2d_topdown_controller" in doc_ids
        assert dash_res["low_confidence"] is False
        assert "vector_similarity" in dash_res["results"][0]

        fuzz_pb = eng.search_playbooks("AND OR *", limit=3)
        assert fuzz_pb["results"] == []
        assert fuzz_pb["low_confidence"] is True

        # Valid paraphrased query with no exact stem hit must NOT false-positive low_confidence
        valid_para = eng.search_playbooks("how to prevent enemies from clumping on one spot", limit=3)
        assert valid_para["results"]
        assert valid_para["results"][0]["doc_id"] == "pb_enemy_ai_fsm_context_steering"
        assert valid_para["low_confidence"] is False

        # Live RAG user questions patched to hit Tier-1 directly
        dmg_res = eng.search_playbooks(
            "Làm sao để thiết kế hiển thị damage gây ra khi bị đánh trúng, cả trên enemy cả trên player",
            limit=3,
        )
        assert dmg_res["low_confidence"] is False
        assert dmg_res["results"][0]["doc_id"] == "pb_combat_damage_numbers_and_feedback"

        day0_res = eng.search_playbooks(
            "Khi mới khởi tạo project Unity thì nên xây dựng collider layer, render layer các thứ nền như nào cho game 2D top down",
            limit=3,
        )
        assert day0_res["low_confidence"] is False
        assert day0_res["results"][0]["doc_id"] == "pb_day0_foundation_layers_asmdef"

        mem_res = eng.search_playbooks("tối ưu bộ nhớ thay cho Resources", limit=3)
        assert mem_res["low_confidence"] is False
        assert mem_res["results"][0]["doc_id"] == "pb_profiling_memory_and_unit_tests"

        layers_ref = get_design_reference("layers")["data"]
        assert 16 in layers_ref["physics2d_layers"]
        assert "WorldUI" in layers_ref["sorting_layers"]

        # Out-of-scope engine & non-gamedev queries MUST flag low_confidence
        for oos_q in (
            "Unreal Engine 5 Nanite Lumen setup",
            "Unreal Engine 5 Lumen lighting setup",
            "Godot 4 TileMapLayer collision setup",
            "PyTorch CUDA mixed precision training",
            "Phaser 3 arcade physics overlap",
            "Solidity Ethereum smart contract ERC20 gas optimization",
        ):
            oos_res = eng.search_playbooks(oos_q, limit=3)
            assert oos_res["low_confidence"] is True, f"Expected low_confidence=True for {oos_q}"
            assert oos_res["confidence_warning"]

        for oos_ev in (
            "Unreal Engine 5 Nanite Lumen setup",
            "Godot 4 GDScript RPG inventory tutorial",
            "PyTorch CUDA mixed precision training",
        ):
            ev_oos = eng.search_evidence(oos_ev, limit=3)
            assert ev_oos["low_confidence"] is True, f"Expected low_confidence=True for evidence {oos_ev}"

        rq = eng.audit("review_queue", limit=5)
        assert rq["total_flagged"] >= rq["returned"] == 5
        assert rq["truncated"] is (rq["total_flagged"] > 5)

        if eng.unity_docs.is_available():
            t0 = time.perf_counter()
            assert eng.unity_docs.lookup_api("AND OR *", version="6000.3", limit=5) == []
            assert time.perf_counter() - t0 < 1.0

            t1 = time.perf_counter()
            eng.unity_docs.lookup_api("Unreal Engine 5 Nanite Lumen setup", version="6000.3", limit=5)
            assert time.perf_counter() - t1 < 1.0

            # Manual 6000.3 OR-fallback queries must NOT be starved by cross-version pre-caps
            for manual_q in (
                "Tilemap refresh tile extrude",
                "CompositeCollider2D tilemap geometry",
                "AudioMixer volume attenuation foobar",
            ):
                t_m = time.perf_counter()
                m_hits = eng.unity_docs.lookup_api(manual_q, version="6000.3", kind="manual", limit=5)
                assert time.perf_counter() - t_m < 2.0
                assert len(m_hits) == 5, f"Expected 5 manual hits for {manual_q}, got {len(m_hits)}"
                assert all(h["version"] == "6000.3" and h["kind"] == "manual" for h in m_hits)

            rb_hits = eng.lookup_unity_api("Rigidbody2D.linearVelocity", version="6000.3", limit=5)
            assert rb_hits and "Rigidbody2D-linearVelocity" in rb_hits[0]["symbol"]
    finally:
        eng.close()


def test_onnx_embedder_prefers_fp16_on_cuda_and_preserves_cosine_parity(monkeypatch: pytest.MonkeyPatch) -> None:
    model_dir = load_settings().models_dir / "bge-m3-onnx"
    fp16_file = model_dir / "onnx" / "model_fp16.onnx"
    fp32_file = model_dir / "onnx" / "model.onnx"
    if not (fp16_file.exists() and fp32_file.exists()):
        pytest.skip("Both FP16 and FP32 bge-m3 ONNX models required for parity test")

    monkeypatch.delenv("GAMEDEV_ORT_DEVICE", raising=False)
    monkeypatch.delenv("GAMEDEV_ORT_PRECISION", raising=False)
    emb_fp16 = OnnxBGEEmbedder(model_dir)
    if "cuda" not in emb_fp16.name:
        pytest.skip("CUDAExecutionProvider unavailable")
    assert emb_fp16.name == "bge-m3-onnx-fp16-cuda"
    v_fp16 = emb_fp16.embed(["lam sao de nhan vat dash qua ho sau ma khong ket"])[0]
    del emb_fp16

    monkeypatch.setenv("GAMEDEV_ORT_PRECISION", "fp32")
    emb_fp32 = OnnxBGEEmbedder(model_dir)
    assert emb_fp32.name == "bge-m3-onnx-fp32-cuda"
    v_fp32 = emb_fp32.embed(["lam sao de nhan vat dash qua ho sau ma khong ket"])[0]
    cos = sum(a * b for a, b in zip(v_fp16, v_fp32))
    assert cos >= 0.9999


def test_25d_playbook_isolation_and_pitfall_raw_token_ranking() -> None:
    engine = RetrievalEngine(load_settings(), read_only=True)
    try:
        r2d = engine.search_playbooks("làm game 2D top-down pixel art camera và tilemap", limit=5)
        assert r2d["results"][0]["doc_id"] != "pb_pixel_art_25d_urp3d_terrain_and_rigs"

        r25d = engine.search_playbooks("làm game 2.5D địa hình 3D pixel art giống Alabaster Dawn", limit=3)
        assert r25d["results"][0]["doc_id"] == "pb_pixel_art_25d_urp3d_terrain_and_rigs"

        pf_bleed = engine.search_pitfalls("tile bleed hairline seams between floor tiles", limit=3)
        assert pf_bleed and "extrude" in f"{pf_bleed[0]['symptom']} {pf_bleed[0]['fix']}".lower()

        pf_pillow = engine.search_pitfalls("pillow shading radial gradient band", limit=3)
        assert pf_pillow and "light" in f"{pf_pillow[0]['symptom']} {pf_pillow[0]['fix']}".lower()
    finally:
        engine.close()
