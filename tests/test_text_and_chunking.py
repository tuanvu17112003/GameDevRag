from __future__ import annotations

from gamedevrag.chunking import infer_domain
from gamedevrag.config import load_taxonomy
from gamedevrag.text_utils import extract_code_symbols, split_preserving_code


def test_split_preserving_code_never_breaks_fenced_blocks():
    code = "\n\n".join(
        [
            "public void StepOne() {\n    var a = 1;\n}",
            "public void StepTwo() {\n    var b = 2;\n}",
            "public void StepThree() {\n    var c = 3;\n}",
        ]
    )
    md = f"Intro paragraph explaining the controller.\n\n```csharp\n{code}\n```\n\nClosing paragraph."
    chunks = split_preserving_code(md, max_chars=140)
    # Every fenced block in output chunks must have balanced ``` fences
    for chunk in chunks:
        assert chunk.count("```") % 2 == 0, f"Unbalanced code fence in chunk:\n{chunk}"
    combined = "\n".join(chunks)
    assert "StepOne" in combined and "StepThree" in combined


def test_split_preserves_markdown_table_header():
    rows = "\n".join(f"| Symptom {i} | Cause {i} | Fix {i} |" for i in range(25))
    table = f"| Symptom | Cause | Fix |\n| --- | --- | --- |\n{rows}"
    chunks = split_preserving_code(table, max_chars=260)
    assert len(chunks) > 1
    for ch in chunks:
        assert "| Symptom | Cause | Fix |" in ch


def test_extract_code_symbols_detects_unity_apis():
    text = "Use Rigidbody2D.linearVelocity and TilemapCollider2D with Vector2.ClampMagnitude and CinemachineConfiner2D."
    syms = extract_code_symbols(text)
    assert "Rigidbody2D.linearVelocity" in syms
    assert "TilemapCollider2D" in syms
    assert "Vector2.ClampMagnitude" in syms
    assert "CinemachineConfiner2D" in syms


def test_infer_domain_respects_word_boundaries():
    taxonomy = load_taxonomy()
    assert infer_domain("How to configure CompositeCollider2D and Rigidbody2D.linearVelocity", taxonomy) == "movement_physics"
    assert infer_domain("Aseprite export sprite atlas with 1px extrude and Point filter", taxonomy) == "pixel_art_pipeline"
