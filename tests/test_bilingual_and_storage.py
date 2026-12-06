from __future__ import annotations

from pathlib import Path

from gamedevrag.bilingual import expand_bilingual_query
from gamedevrag.chunking import build_document_records
from gamedevrag.config import Settings, repo_root
from gamedevrag.playbook import compile_playbook_records, load_playbook_file
from gamedevrag.retrieval.engine import RetrievalEngine


def _temp_settings(tmp_path: Path, *, embedder: str = "hash") -> Settings:
    base = repo_root()
    return Settings(
        root=base,
        default_unity_version="6000.3",
        default_render_pipeline="URP",
        sqlite_db=tmp_path / "gamedev.sqlite3",
        lancedb_dir=tmp_path / "lancedb",
        playbooks_dir=base / "playbooks",
        vault_dir=tmp_path / "vault",
        models_dir=base / "models",
        unity_docs_db=Path("H:/TestAI/UnityDocs/data/unity.sqlite3"),
        embedder=embedder,
        reranker="bge-reranker-base-onnx",
        enable_conditional_rerank=False,
        rrf_k=60,
        default_top_k=5,
        max_child_chars=1100,
        max_parent_chars=4500,
    )


def test_bilingual_expander_handles_vi_and_intent():
    expanded, tokens, syms, intent = expand_bilingual_query("nhân vật đi chuyển chéo nhanh và rơi xuyên tilemap")
    assert "TilemapCollider2D" in expanded
    assert "compositecollider2d" in tokens
    assert intent == "symptom_design"

    _e2, _t2, syms2, intent2 = expand_bilingual_query("Rigidbody2D.linearVelocity")
    assert "Rigidbody2D.linearVelocity" in syms2
    assert intent2 == "exact_api"


def test_three_tier_isolation_and_idempotent_upsert(tmp_path: Path):
    settings = _temp_settings(tmp_path, embedder="hash")
    engine = RetrievalEngine(settings, embedder_name="hash", read_only=False)
    try:
        playbook_files = sorted((repo_root() / "playbooks").glob("*.md"))
        # Ingest Tier-1 Playbooks twice (idempotent check)
        for _ in range(2):
            for path in playbook_files:
                card = load_playbook_file(path)
                doc, secs, chks, edges = compile_playbook_records(card)
                vecs = engine.embedder.embed([c.content for c in chks])
                engine.sqlite.upsert_document(doc, secs, chks, card.pitfalls, edges, card.guardrail_issues)
                engine.vector_store.upsert_doc_chunks(doc.doc_id, chks, vecs)

        # Ingest Tier-3 Evidence doc
        ev_doc, ev_secs, ev_chks, ev_issues = build_document_records(
            doc_id="ev_celeste_feel_talk",
            title="Celeste Game Feel GDC Transcript",
            markdown_text="## Coyote Time\n\nAllow jumping 100ms after leaving a ledge for better platforming feel.",
            tier="evidence",
            domain="combat_feel",
            engine_scope="agnostic",
            unity_version="agnostic",
            source_type="talk",
            source_url="https://www.youtube.com/watch?v=example&t=120",
            author="Maddy Thorson",
        )
        ev_vecs = engine.embedder.embed([c.content for c in ev_chks])
        engine.sqlite.upsert_document(ev_doc, ev_secs, ev_chks, [], [], ev_issues)
        engine.vector_store.upsert_doc_chunks(ev_doc.doc_id, ev_chks, ev_vecs)

        stats = engine.audit("stats")
        assert stats["documents_by_tier"]["playbook"] == len(playbook_files)
        assert stats["documents_by_tier"]["evidence"] == 1
        assert stats["chunks_total"] == stats["vector_rows"]

        # Playbook search MUST NEVER return Tier-3 evidence docs
        pb_res = engine.search_playbooks("coyote time ledge jump feel", limit=5)
        assert all(r["tier"] == "playbook" for r in pb_res["results"])

        # Evidence search MUST ONLY return Tier-3 evidence/curated docs
        ev_res = engine.search_evidence("coyote time ledge jump feel", limit=5)
        assert len(ev_res["results"]) == 1
        assert ev_res["results"][0]["doc_id"] == "ev_celeste_feel_talk"

        # Vietnamese symptom search finds the movement playbook + parent section + starting numbers
        vi_pb = engine.search_playbooks("nhân vật di chuyển chéo nhanh hơn và bị kẹt góc tường", limit=2)
        assert vi_pb["results"]
        assert vi_pb["results"][0]["doc_id"] == "pb_movement_2d_topdown_controller"
        assert vi_pb["results"][0]["parent_section"] is not None
        assert vi_pb["results"][0]["starting_numbers"]["dash_duration_sec"] == 0.16

        # Structured pitfall search
        pfs = engine.search_pitfalls("kẻ sọc đường kẻ tilemap")
        assert any("Point" in p["fix"] for p in pfs)
    finally:
        engine.close()


def test_real_bge_m3_onnx_embeddings_and_search(tmp_path: Path):
    model_file = repo_root() / "models" / "bge-m3-onnx" / "onnx" / "model_int8.onnx"
    if not model_file.exists():
        return
    settings = _temp_settings(tmp_path, embedder="bge-m3-onnx")
    engine = RetrievalEngine(settings, embedder_name="bge-m3-onnx", read_only=False)
    try:
        for path in sorted((repo_root() / "playbooks").glob("*.md")):
            card = load_playbook_file(path)
            doc, secs, chks, edges = compile_playbook_records(card)
            vecs = engine.embedder.embed([c.content for c in chks])
            engine.sqlite.upsert_document(doc, secs, chks, card.pitfalls, edges, card.guardrail_issues)
            engine.vector_store.upsert_doc_chunks(doc.doc_id, chks, vecs)

        # Pure semantic Vietnamese query with NO exact English trigger words
        res = engine.search_playbooks("làm sao để cây che nhân vật đúng chiều sâu trước sau", limit=2)
        assert res["results"]
        assert res["results"][0]["doc_id"] == "pb_tilemap_ysort_camera_pixel_perfect"
    finally:
        engine.close()
