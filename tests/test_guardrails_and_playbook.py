from __future__ import annotations

import re
import struct
from pathlib import Path

from gamedevrag.config import repo_root
from gamedevrag.guardrails import GuardrailValidator
from gamedevrag.ingest.repo_filters import iter_clean_repo_files
from gamedevrag.playbook import compile_playbook_records, load_playbook_file, parse_playbook_markdown
from gamedevrag.references import get_design_reference
from gamedevrag.text_utils import parse_frontmatter


def test_guardrail_flags_deprecated_unity_code_but_allows_warning_prose():
    validator = GuardrailValidator(repo_root() / "config" / "guardrails.yaml")
    text = """
## Pattern
```csharp
void FixedUpdate() {
    rb.velocity = moveInput * speed;
    var cam = FindObjectOfType<CinemachineVirtualCamera>();
}
```

## Pitfalls
- Tránh dùng `rb.velocity` cũ, hãy thay bằng `rb.linearVelocity`.
"""
    issues = validator.scan_text(text, respect_warning_context=True)
    rule_ids = {i.rule_id for i in issues}
    assert "U6_RB_VELOCITY" in rule_ids
    assert "U6_FIND_OBJECT_OF_TYPE" in rule_ids
    assert "U6_CM2_VIRTUAL_CAMERA" in rule_ids
    # Pitfall prose line must NOT be flagged
    assert all(i.line_no < 10 for i in issues)

    status, warnings = validator.evaluate_status(issues, strict_playbook=True)
    assert status == "quarantined"
    assert warnings


def test_seed_playbooks_pass_guardrails_and_compile():
    validator = GuardrailValidator(repo_root() / "config" / "guardrails.yaml")
    playbooks_dir = repo_root() / "playbooks"
    files = sorted(playbooks_dir.glob("*.md"))
    assert len(files) >= 2
    for path in files:
        card = load_playbook_file(path, validator=validator)
        errors = [i for i in card.guardrail_issues if i.severity == "error"]
        assert not errors, f"{path.name} failed guardrail check: {errors}"
        assert len(card.pitfalls) >= 3
        doc, sections, chunks, edges = compile_playbook_records(card, validator=validator)
        assert doc.validation_status == "approved"
        assert doc.tier == "playbook"
        assert len(sections) >= 4
        assert len(chunks) >= 4
        assert any(e[1] == "supported_by" for e in edges)


def test_playbook_parser_reads_yaml_pitfalls_and_starting_numbers():
    md = """---
doc_id: pb_test_sample
title: "Sample Test Playbook"
domain: combat_feel
unity_version: "6000.3"
starting_numbers:
  hitstop_ms: 60
pitfalls:
  - symptom: "Sword deals damage 5 times per swing"
    root_cause: "Missing per-swing hit memory"
    fix: "Track hit Collider2D in HashSet cleared per swing"
---

## Bài toán & Bối cảnh
Testing YAML pitfall extraction.
"""
    card = parse_playbook_markdown(md)
    assert card.starting_numbers["hitstop_ms"] == 60
    assert len(card.pitfalls) == 1
    assert card.pitfalls[0].fix.startswith("Track hit Collider2D")


def test_legacy_frontmatter_unquoted_colon_and_repo_filter(tmp_path: Path):
    raw = "---\ntitle: Top-Down RPG Systems: Inventory, Dialogue & Saves\n---\n\n## Body\nHello"
    meta, body = parse_frontmatter(raw)
    assert meta["title"].startswith("Top-Down RPG Systems:")
    assert "## Body" in body

    (tmp_path / "Assets" / "Scripts").mkdir(parents=True)
    (tmp_path / "Library" / "PackageCache").mkdir(parents=True)
    (tmp_path / "Assets" / "Scripts" / "Motor.cs").write_text("class Motor {}", encoding="utf-8")
    (tmp_path / "Library" / "PackageCache" / "Noise.cs").write_text("class Noise {}", encoding="utf-8")
    clean = [p.name for p in iter_clean_repo_files(tmp_path)]
    assert clean == ["Motor.cs"]

    ref = get_design_reference("layers")
    assert 6 in ref["data"]["physics2d_layers"]
    assert 18 in ref["data"]["physics2d_layers"]
    elev = get_design_reference("elevation_layers")["data"]
    assert elev["max_elevation_tiers"] == 3
    adv_metrics = get_design_reference("adventure_combat_metrics")["data"]
    assert adv_metrics["parry_window_ms"] == 135


def test_pixel_art_references_include_all_9_pngs_and_modern_palettes():
    root = repo_root()
    refs = get_design_reference("pixel_art_refs", root=root)["data"]
    assert len(refs) == 9
    keys = {item["key"] for item in refs}
    assert {
        "anime_eyes",
        "chibi_64px",
        "hair_equipment",
        "hex_palettes",
        "mask_shading",
        "topdown_autotile",
        "sample_chibi_knight",
        "elevation_shadows",
        "adventure_32x48",
    } <= keys

    for item in refs:
        p = Path(item["path"])
        assert p.is_file(), f"Missing pixel art reference PNG: {p}"

    knight = next(item for item in refs if item["key"] == "sample_chibi_knight")
    ihdr = Path(knight["path"]).read_bytes()[:24]
    assert ihdr[:8] == b"\x89PNG\r\n\x1a\n"
    w, h = struct.unpack(">II", ihdr[16:24])
    assert (w, h) == (64, 64)

    palettes = get_design_reference("palettes", root=root)["data"]
    expected_ramps = {
        "skin_warm",
        "hair_indigo",
        "steel_armor",
        "gold_trim",
        "crimson_cape",
        "forest_ground_muted",
        "cavern_stone_core_keeper",
        "sea_of_stars_magic",
        "drova_peat_iron",
        "hdr_emissive_bloom",
    }
    assert expected_ramps <= set(palettes)
    for ramp_name in expected_ramps:
        colors = palettes[ramp_name]
        assert len(colors) >= 4
        assert all(re.fullmatch(r"#[0-9A-Fa-f]{6}", c) for c in colors)


def test_guardrail_flags_ignore_layer_collision_and_legacy_render_pass():
    validator = GuardrailValidator(repo_root() / "config" / "guardrails.yaml")
    bad_code = """
```csharp
void OnRenderImage(RenderTexture src, RenderTexture dst) { }
void CrossBridge() { Physics2D.IgnoreLayerCollision(8, 6, true); }
```
"""
    rule_ids = {i.rule_id for i in validator.scan_text(bad_code)}
    assert "U6_URP_LEGACY_ON_RENDER_IMAGE" in rule_ids
    assert "U6_GLOBAL_IGNORE_LAYER_COLLISION" in rule_ids
