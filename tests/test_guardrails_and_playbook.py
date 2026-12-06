from __future__ import annotations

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
