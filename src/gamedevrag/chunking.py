from __future__ import annotations

import re
from typing import Any

from .config import load_taxonomy
from .guardrails import GuardrailValidator
from .models import ChunkRecord, DocumentRecord, SectionRecord
from .text_utils import (
    content_sha256,
    extract_code_symbols,
    slugify,
    split_markdown_sections,
    split_preserving_code,
)


def _keyword_score(lowered: str, kw: str) -> int:
    if re.fullmatch(r"[\w .+-]+", kw):
        hits = len(re.findall(r"(?<!\w)" + re.escape(kw) + r"(?!\w)", lowered))
        return hits * (4 if (" " in kw or "-" in kw) else 1)
    return lowered.count(kw)


def infer_domain(text: str, taxonomy: list[dict[str, Any]] | None = None) -> str:
    domains = taxonomy if taxonomy is not None else load_taxonomy()
    if not domains:
        return "general"
    lowered = text.lower()
    best_id = "general"
    best_score = 0
    for item in domains:
        score = sum(_keyword_score(lowered, str(kw).lower()) for kw in item.get("keywords", []))
        if score > best_score:
            best_score = score
            best_id = str(item["id"])
    return best_id


def build_document_records(
    *,
    doc_id: str,
    title: str,
    markdown_text: str,
    tier: str = "evidence",
    domain: str | None = None,
    subtopics: list[str] | None = None,
    engine_scope: str = "unity",
    unity_version: str = "6000.3",
    render_pipeline: str = "URP",
    source_type: str = "article",
    source_url: str = "",
    author: str = "",
    published_at: str = "",
    trust_tier: int = 2,
    evidence_type: str = "experience",
    scale_context: str = "agnostic",
    max_chunk_chars: int = 1100,
    validator: GuardrailValidator | None = None,
    taxonomy: list[dict[str, Any]] | None = None,
) -> tuple[DocumentRecord, list[SectionRecord], list[ChunkRecord], list[Any]]:
    """Build Document + Parent Sections + Code-safe Child Chunks + Guardrail Issues."""
    val = validator or GuardrailValidator()
    issues = val.scan_text(markdown_text, respect_warning_context=True) if engine_scope == "unity" else []
    status, warnings = val.evaluate_status(issues, strict_playbook=False)

    resolved_domain = domain or infer_domain(f"{title}\n{markdown_text[:4000]}", taxonomy=taxonomy)
    doc = DocumentRecord(
        doc_id=doc_id,
        title=title,
        tier=tier,
        domain=resolved_domain,
        subtopics=subtopics or [],
        engine_scope=engine_scope,
        unity_version=unity_version,
        render_pipeline=render_pipeline,
        source_type=source_type,
        source_url=source_url,
        author=author,
        published_at=published_at,
        trust_tier=trust_tier,
        evidence_type=evidence_type,
        scale_context=scale_context,
        validation_status=status,
        warnings=warnings,
        metadata={},
        content_hash=content_sha256(markdown_text),
        raw_markdown=markdown_text,
    )

    raw_sections = split_markdown_sections(markdown_text)
    if not raw_sections:
        raw_sections = [(1, title, markdown_text)]

    sections: list[SectionRecord] = []
    chunks: list[ChunkRecord] = []
    chunk_counter = 0

    for sec_idx, (_lvl, heading, content) in enumerate(raw_sections, start=1):
        clean_heading = heading or title
        body_text = content or clean_heading
        sec_full = f"## {clean_heading}\n\n{body_text}".strip()
        section_id = f"{doc_id}__sec_{sec_idx:03d}_{slugify(clean_heading, max_len=30)}"
        sections.append(
            SectionRecord(
                section_id=section_id,
                doc_id=doc_id,
                heading=clean_heading,
                section_order=sec_idx,
                section_kind="general",
                content=sec_full,
                char_count=len(sec_full),
            )
        )
        pieces = split_preserving_code(body_text, max_chars=max_chunk_chars)
        for piece in pieces:
            if len(piece.strip()) < 40:
                continue
            chunk_counter += 1
            text_with_ctx = f"[{title} | {clean_heading}]\n{piece}"
            chunks.append(
                ChunkRecord(
                    chunk_id=f"{doc_id}__chk_{chunk_counter:04d}",
                    doc_id=doc_id,
                    section_id=section_id,
                    tier=tier,
                    domain=resolved_domain,
                    engine_scope=engine_scope,
                    unity_version=unity_version,
                    trust_tier=trust_tier,
                    validation_status=status,
                    heading=clean_heading,
                    symbols=extract_code_symbols(text_with_ctx),
                    content=text_with_ctx,
                    chunk_order=chunk_counter,
                    source_url=source_url,
                    warnings=warnings,
                )
            )

    return doc, sections, chunks, issues
