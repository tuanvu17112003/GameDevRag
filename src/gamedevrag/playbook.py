from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .guardrails import GuardrailValidator
from .models import ChunkRecord, DocumentRecord, PitfallRecord, PlaybookCard, SectionRecord
from .text_utils import (
    content_sha256,
    extract_code_symbols,
    parse_frontmatter,
    slugify,
    split_markdown_sections,
    split_preserving_code,
)

_SECTION_KIND_MAP = [
    (("pitfall", "cạm bẫy", "anti-pattern", "lỗi thường gặp"), "pitfalls"),
    (("bài toán", "problem", "context", "bối cảnh"), "problem"),
    (("thông số", "kiểm chứng", "metrics", "verification", "starting numbers", "qa"), "metrics_qa"),
    (("pattern", "mẫu thiết kế", "kiến trúc", "architecture", "luồng dữ liệu"), "pattern"),
]


def _classify_section_kind(heading: str) -> str:
    low = heading.lower()
    for triggers, kind in _SECTION_KIND_MAP:
        if any(t in low for t in triggers):
            return kind
    return "general"


def _extract_pitfalls_from_markdown(
    doc_id: str,
    domain: str,
    unity_version: str,
    source_url: str,
    sections: list[tuple[int, str, str]],
) -> list[PitfallRecord]:
    """Parse structured pitfalls from Markdown tables inside Pitfalls sections."""
    records: list[PitfallRecord] = []
    counter = 0
    for _lvl, heading, body in sections:
        if _classify_section_kind(heading) != "pitfalls":
            continue
        for line in body.splitlines():
            s = line.strip()
            if not s.startswith("|"):
                continue
            cells = [c.strip() for c in s.strip("|").split("|")]
            if len(cells) < 3:
                continue
            # Skip table headers and markdown separator lines
            if re.fullmatch(r"[\s:\-]+", cells[0]) or cells[0].lower() in {"#", "triệu chứng", "symptom", "bug", "lỗi"}:
                continue
            # Support 3-col (Symptom | Root Cause | Fix) or 4-col (# | Symptom | Root Cause | Fix)
            if len(cells) >= 4 and cells[0].isdigit():
                symptom, root_cause, fix = cells[1], cells[2], cells[3]
            else:
                symptom, root_cause, fix = cells[0], cells[1], cells[2]
            if not symptom or not fix:
                continue
            counter += 1
            records.append(
                PitfallRecord(
                    pitfall_id=f"{doc_id}_pf_{counter:03d}",
                    doc_id=doc_id,
                    domain=domain,
                    unity_version=unity_version,
                    symptom=symptom,
                    root_cause=root_cause,
                    fix=fix,
                    severity="high",
                    source_url=source_url,
                )
            )
    return records


def parse_playbook_markdown(
    markdown_text: str,
    *,
    source_path: str = "",
    validator: GuardrailValidator | None = None,
) -> PlaybookCard:
    meta, body = parse_frontmatter(markdown_text)
    if not meta.get("doc_id") or not meta.get("title") or not meta.get("domain"):
        raise ValueError(
            f"Playbook {source_path or '<memory>'} missing required frontmatter keys: doc_id, title, domain"
        )

    doc_id = str(meta["doc_id"]).strip()
    title = str(meta["title"]).strip()
    domain = str(meta["domain"]).strip()
    subtopics = [str(x) for x in (meta.get("subtopics") or [])]
    engine_scope = str(meta.get("engine_scope", "unity"))
    unity_version = str(meta.get("unity_version", "6000.3"))
    render_pipeline = str(meta.get("render_pipeline", "URP"))
    scale_context = str(meta.get("scale_context", "solo_indie"))
    trust_tier = int(meta.get("trust_tier", 1))
    evidence_ids = [str(x) for x in (meta.get("evidence_ids") or [])]
    sources = [str(x) for x in (meta.get("sources") or [])]
    starting_numbers = dict(meta.get("starting_numbers") or {})
    source_url = source_path or (sources[0] if sources else "")

    raw_sections = split_markdown_sections(body)
    sec_map: dict[str, str] = {}
    for _lvl, heading, content in raw_sections:
        if heading:
            sec_map[heading] = content

    pitfalls: list[PitfallRecord] = []
    for idx, item in enumerate(meta.get("pitfalls") or [], start=1):
        if isinstance(item, dict) and item.get("symptom") and item.get("fix"):
            pitfalls.append(
                PitfallRecord(
                    pitfall_id=f"{doc_id}_pf_{idx:03d}",
                    doc_id=doc_id,
                    domain=domain,
                    unity_version=unity_version,
                    symptom=str(item["symptom"]),
                    root_cause=str(item.get("root_cause", "")),
                    fix=str(item["fix"]),
                    severity=str(item.get("severity", "high")),
                    source_url=source_url,
                )
            )
    if not pitfalls:
        pitfalls = _extract_pitfalls_from_markdown(doc_id, domain, unity_version, source_url, raw_sections)

    issues = validator.scan_text(body, respect_warning_context=True) if validator else []
    return PlaybookCard(
        doc_id=doc_id,
        title=title,
        domain=domain,
        subtopics=subtopics,
        engine_scope=engine_scope,
        unity_version=unity_version,
        render_pipeline=render_pipeline,
        scale_context=scale_context,
        trust_tier=trust_tier,
        evidence_ids=evidence_ids,
        sources=sources,
        starting_numbers=starting_numbers,
        pitfalls=pitfalls,
        sections=sec_map,
        raw_markdown=markdown_text,
        source_path=source_path,
        guardrail_issues=issues,
    )


def compile_playbook_records(
    card: PlaybookCard,
    *,
    validator: GuardrailValidator | None = None,
    max_chunk_chars: int = 1100,
) -> tuple[
    DocumentRecord,
    list[SectionRecord],
    list[ChunkRecord],
    list[tuple[str, str, str, dict[str, Any]]],
]:
    """Compile a PlaybookCard into relational Document, Sections, Child Chunks, and Graph Edges."""
    val = validator or GuardrailValidator()
    issues = card.guardrail_issues or val.scan_text(card.raw_markdown, respect_warning_context=True)
    status, warnings = val.evaluate_status(issues, strict_playbook=(card.engine_scope == "unity"))

    _, body = parse_frontmatter(card.raw_markdown)
    raw_sections = split_markdown_sections(body)

    doc = DocumentRecord(
        doc_id=card.doc_id,
        title=card.title,
        tier="playbook",
        domain=card.domain,
        subtopics=card.subtopics,
        engine_scope=card.engine_scope,
        unity_version=card.unity_version,
        render_pipeline=card.render_pipeline,
        source_type="playbook",
        source_url=card.source_path,
        author="GameDevRag Curated Playbook",
        published_at="2026-12-06",
        trust_tier=card.trust_tier,
        evidence_type="verified_case",
        scale_context=card.scale_context,
        validation_status=status,
        warnings=warnings,
        metadata={
            "starting_numbers": card.starting_numbers,
            "evidence_ids": card.evidence_ids,
            "sources": card.sources,
        },
        content_hash=content_sha256(card.raw_markdown),
        raw_markdown=card.raw_markdown,
    )

    sections: list[SectionRecord] = []
    chunks: list[ChunkRecord] = []
    edges: list[tuple[str, str, str, dict[str, Any]]] = []

    for ev_id in card.evidence_ids:
        edges.append((card.doc_id, "supported_by", ev_id, {}))

    chunk_counter = 0
    seen_symbols: set[str] = set()
    for sec_idx, (_lvl, heading, content) in enumerate(raw_sections, start=1):
        clean_heading = heading or card.title
        sec_text = f"## {clean_heading}\n\n{content}".strip() if content else clean_heading
        section_id = f"{card.doc_id}__sec_{sec_idx:02d}_{slugify(clean_heading, max_len=32)}"
        sections.append(
            SectionRecord(
                section_id=section_id,
                doc_id=card.doc_id,
                heading=clean_heading,
                section_order=sec_idx,
                section_kind=_classify_section_kind(clean_heading),
                content=sec_text,
                char_count=len(sec_text),
            )
        )

        sub_chunks = split_preserving_code(content, max_chars=max_chunk_chars) if content else []
        for piece in sub_chunks:
            chunk_counter += 1
            full_chunk_text = f"[{card.title} | {clean_heading}]\n{piece}"
            symbols = extract_code_symbols(full_chunk_text)
            seen_symbols.update(symbols)
            chunks.append(
                ChunkRecord(
                    chunk_id=f"{card.doc_id}__chk_{chunk_counter:04d}",
                    doc_id=card.doc_id,
                    section_id=section_id,
                    tier="playbook",
                    domain=card.domain,
                    engine_scope=card.engine_scope,
                    unity_version=card.unity_version,
                    trust_tier=card.trust_tier,
                    validation_status=status,
                    heading=clean_heading,
                    symbols=symbols,
                    content=full_chunk_text,
                    chunk_order=chunk_counter,
                    source_url=card.source_path,
                    warnings=warnings,
                )
            )

    for sym in sorted(seen_symbols)[:20]:
        edges.append((card.doc_id, "uses_api", sym, {"unity_version": card.unity_version}))

    return doc, sections, chunks, edges


def load_playbook_file(path: str | Path, *, validator: GuardrailValidator | None = None) -> PlaybookCard:
    p = Path(path)
    return parse_playbook_markdown(
        p.read_text(encoding="utf-8"),
        source_path=p.as_posix(),
        validator=validator,
    )
