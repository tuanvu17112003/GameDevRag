from __future__ import annotations

from pathlib import Path

import yaml

from ..chunking import build_document_records
from ..config import Settings, load_settings, load_taxonomy
from ..guardrails import GuardrailValidator
from ..retrieval.engine import RetrievalEngine
from .collectors import fetch_url_markdown, fetch_youtube_transcript


def ingest_manifest(
    manifest_path: str | Path,
    *,
    settings: Settings | None = None,
    embedder_name: str | None = None,
    force: bool = False,
) -> dict[str, int]:
    """Ingest declarative YAML source manifests (YouTube, web/docs, PDF, local files) incrementally."""
    cfg = settings or load_settings()
    path = Path(manifest_path)
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    entries = list(data.get("sources", []))

    validator = GuardrailValidator(cfg.root / "config" / "guardrails.yaml")
    taxonomy = load_taxonomy(cfg.root)
    engine = RetrievalEngine(cfg, embedder_name=embedder_name, read_only=False)
    stats = {"ingested": 0, "skipped": 0, "failed": 0, "chunks": 0}

    try:
        for item in entries:
            doc_id = str(item["doc_id"])
            source_type = str(item.get("source_type", "article"))
            url = str(item.get("url", ""))
            local_path = item.get("path")
            reg_key = f"manifest:{doc_id}"
            if not force and engine.sqlite.get_source(reg_key) is not None:
                stats["skipped"] += 1
                continue

            try:
                if local_path:
                    p = Path(local_path)
                    if not p.is_absolute():
                        p = cfg.root / p
                    text = p.read_text(encoding="utf-8", errors="ignore")
                elif source_type in ("youtube", "video", "talk"):
                    text = fetch_youtube_transcript(
                        url,
                        cache_dir=cfg.vault_dir / "transcripts",
                        whisper_fallback=bool(item.get("whisper_fallback", True)),
                    )
                else:
                    text = fetch_url_markdown(url, cache_dir=cfg.vault_dir / "web", slug=doc_id)

                doc, secs, chks, issues = build_document_records(
                    doc_id=doc_id,
                    title=str(item.get("title", doc_id)),
                    markdown_text=text,
                    tier=str(item.get("tier", "evidence")),
                    domain=item.get("domain"),
                    engine_scope=str(item.get("engine_scope", "unity")),
                    unity_version=str(item.get("unity_version", cfg.default_unity_version)),
                    source_type=source_type,
                    source_url=url or str(local_path or ""),
                    author=str(item.get("author", "")),
                    published_at=str(item.get("published_at", "")),
                    trust_tier=int(item.get("trust_tier", 1)),
                    evidence_type=str(item.get("evidence_type", "experience")),
                    scale_context=str(item.get("scale_context", "agnostic")),
                    max_chunk_chars=cfg.max_child_chars,
                    validator=validator,
                    taxonomy=taxonomy,
                )
                vecs = engine.embedder.embed([c.content for c in chks])
                engine.sqlite.upsert_document(doc, secs, chks, [], [], issues)
                engine.vector_store.upsert_doc_chunks(doc.doc_id, chks, vecs)
                engine.sqlite.register_source(
                    reg_key, source_type, url or str(local_path or ""), content_hash=doc.content_hash, status=doc.validation_status
                )
                stats["ingested"] += 1
                stats["chunks"] += len(chks)
            except Exception as exc:
                print(f"[WARN] Failed {doc_id} ({url}): {exc}")
                stats["failed"] += 1
        engine.sqlite.set_meta("embedder", engine.embedder.name)
    finally:
        engine.close()

    return stats
