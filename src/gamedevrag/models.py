from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class DocumentRecord:
    doc_id: str
    title: str
    tier: str  # playbook | evidence | curated
    domain: str
    subtopics: list[str] = field(default_factory=list)
    engine_scope: str = "unity"  # unity | aseprite | ldtk_tiled | agnostic
    unity_version: str = "6000.3"  # 6000.3 | 6000.0 | 2022.3 | legacy | agnostic
    render_pipeline: str = "URP"
    source_type: str = "playbook"  # playbook | article | talk | postmortem | docs | code_ref | interview
    source_url: str = ""
    author: str = ""
    published_at: str = ""
    trust_tier: int = 1  # 0 official/verified_case, 1 playbook/practitioner, 2 peer synthesis, 3 unverified
    evidence_type: str = "verified_case"
    scale_context: str = "solo_indie"  # solo_indie | aa | aaa | agnostic
    validation_status: str = "approved"  # approved | deprecated_warn | quarantined
    warnings: list[str] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    content_hash: str = ""
    raw_markdown: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class SectionRecord:
    section_id: str
    doc_id: str
    heading: str
    section_order: int
    section_kind: str  # problem | pattern | pitfalls | metrics_qa | overview | general
    content: str
    char_count: int


@dataclass
class ChunkRecord:
    chunk_id: str
    doc_id: str
    section_id: str
    tier: str
    domain: str
    engine_scope: str
    unity_version: str
    trust_tier: int
    validation_status: str
    heading: str
    symbols: list[str]
    content: str
    chunk_order: int
    source_url: str = ""
    warnings: list[str] = field(default_factory=list)


@dataclass
class PitfallRecord:
    pitfall_id: str
    doc_id: str
    domain: str
    unity_version: str
    symptom: str
    root_cause: str
    fix: str
    severity: str = "high"  # critical | high | medium
    source_url: str = ""


@dataclass
class GuardrailIssue:
    rule_id: str
    severity: str  # error | warning
    line_no: int
    snippet: str
    message: str
    replacement: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class PlaybookCard:
    doc_id: str
    title: str
    domain: str
    subtopics: list[str]
    engine_scope: str
    unity_version: str
    render_pipeline: str
    scale_context: str
    trust_tier: int
    evidence_ids: list[str]
    sources: list[str]
    starting_numbers: dict[str, Any]
    pitfalls: list[PitfallRecord]
    sections: dict[str, str]
    raw_markdown: str
    source_path: str = ""
    guardrail_issues: list[GuardrailIssue] = field(default_factory=list)
