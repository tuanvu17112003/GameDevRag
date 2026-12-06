from __future__ import annotations

import json
import shutil
import sqlite3
from pathlib import Path
from typing import Any

from ..chunking import build_document_records, infer_domain
from ..config import Settings, load_settings, load_taxonomy
from ..guardrails import GuardrailValidator
from ..retrieval.engine import RetrievalEngine
from ..text_utils import content_sha256, parse_frontmatter
from .repo_filters import (
    extract_pitfall_rows_from_curated_md,
    infer_legacy_unity_version,
    iter_clean_repo_files,
    parse_youtube_json_file,
    safe_doc_id,
)

# Priority manual sections from UnityDocs 6000.3 useful semantically for 2D Top-Down
_UNITY63_MANUAL_URL_PREFIXES = (
    "/6000.3/Documentation/Manual/unity2d/",
    "/6000.3/Documentation/Manual/2D",
    "/6000.3/Documentation/Manual/Tilemap",
    "/6000.3/Documentation/Manual/class-Rigidbody2D",
    "/6000.3/Documentation/Manual/class-Collider2D",
    "/6000.3/Documentation/Manual/class-CompositeCollider2D",
    "/6000.3/Documentation/Manual/class-Animator",
    "/6000.3/Documentation/Manual/class-Canvas",
    "/6000.3/Documentation/Manual/class-Audio",
    "/6000.3/Documentation/Manual/Profiler",
    "/6000.3/Documentation/Manual/ScriptableObject",
    "/6000.3/Documentation/Manual/urp/",
)


def _ingest_one(
    engine: RetrievalEngine,
    *,
    doc_id: str,
    title: str,
    text: str,
    tier: str,
    domain: str | None,
    engine_scope: str,
    unity_version: str,
    source_type: str,
    source_url: str,
    author: str,
    published_at: str,
    trust_tier: int,
    evidence_type: str,
    scale_context: str,
    validator: GuardrailValidator,
    taxonomy: list[dict[str, Any]],
    pitfalls=None,
    seen_hashes: set[str],
    batch_items: list[tuple],
) -> bool:
    clean = text.strip()
    if len(clean) < 80:
        return False
    chash = content_sha256(clean)
    if chash in seen_hashes:
        return False
    seen_hashes.add(chash)

    doc, secs, chks, issues = build_document_records(
        doc_id=doc_id,
        title=title,
        markdown_text=clean,
        tier=tier,
        domain=domain,
        engine_scope=engine_scope,
        unity_version=unity_version,
        source_type=source_type,
        source_url=source_url,
        author=author,
        published_at=published_at,
        trust_tier=trust_tier,
        evidence_type=evidence_type,
        scale_context=scale_context,
        max_chunk_chars=1800 if tier == "evidence" else engine.settings.max_child_chars,
        validator=validator,
        taxonomy=taxonomy,
    )
    if not chks:
        return False
    batch_items.append((doc, secs, chks, pitfalls or [], issues))
    return True


def _flush_batch(engine: RetrievalEngine, batch_items: list[tuple]) -> tuple[int, int]:
    if not batch_items:
        return 0, 0
    all_chunks = [c for _doc, _secs, chks, _pfs, _iss in batch_items for c in chks]
    vectors = engine.embedder.embed([c.content for c in all_chunks])
    doc_ids = [doc.doc_id for doc, _secs, _chks, _pfs, _iss in batch_items]
    for doc, secs, chks, pfs, issues in batch_items:
        engine.sqlite.upsert_document(doc, secs, chks, pfs, [], issues)
        engine.sqlite.register_source(
            f"{doc.tier}:{doc.doc_id}",
            doc.source_type,
            doc.source_url or doc.doc_id,
            content_hash=doc.content_hash,
            status=doc.validation_status,
        )
    engine.vector_store.upsert_batch_chunks(doc_ids, all_chunks, vectors)
    doc_count = len(batch_items)
    chunk_count = len(all_chunks)
    batch_items.clear()
    return doc_count, chunk_count


def run_legacy_migration(
    settings: Settings | None = None,
    *,
    embedder_name: str | None = None,
    base_dir: Path = Path("H:/TestAI"),
    include_unity63_manual_subset: bool = True,
    max_unity63_pages: int = 120,
) -> dict[str, int]:
    """Migrate curated docs, raw transcripts, web guides, clean C# refs, PNG refs, and Unity 6.3 subset."""
    cfg = settings or load_settings()
    validator = GuardrailValidator(cfg.root / "config" / "guardrails.yaml")
    taxonomy = load_taxonomy(cfg.root)
    engine = RetrievalEngine(cfg, embedder_name=embedder_name, read_only=False)

    seen_hashes: set[str] = set()
    batch: list[tuple] = []
    totals = {"docs": 0, "chunks": 0, "pitfalls": 0, "pngs_copied": 0}

    def maybe_flush(force: bool = False) -> None:
        if force or sum(len(x[2]) for x in batch) >= 256:
            d, c = _flush_batch(engine, batch)
            totals["docs"] += d
            totals["chunks"] += c
            if d:
                print(f"  progress: docs={totals['docs']} chunks={totals['chunks']}", flush=True)

    try:
        # 1. Copy 6 visual Pixel Art reference PNGs from PixelDrawDocs
        src_refs = base_dir / "PixelDrawDocs" / "assets" / "references"
        dst_refs = cfg.root / "assets" / "references"
        if src_refs.is_dir():
            dst_refs.mkdir(parents=True, exist_ok=True)
            for png in sorted(src_refs.glob("*.png")):
                shutil.copy2(png, dst_refs / png.name)
                totals["pngs_copied"] += 1

        # 2. Curated/Synthesis docs across GameBuildRAG, UnityLessonDocs, GameDocs, PixelDrawDocs
        curated_sources = [
            (base_dir / "GameBuildRAG" / "docs" / "synthesis", "cur_gbr", "unity", "6000.0", "GameBuildRAG Synthesis", "verified_case"),
            (base_dir / "UnityLessonDocs" / "docs", "cur_ul", "unity", "2022.3", "UnityLessonDocs", "experience"),
            (base_dir / "GameDocs" / "docs", "cur_gd", "agnostic", "agnostic", "GameDocs", "theory"),
            (base_dir / "PixelDrawDocs" / "docs", "cur_pd", "aseprite", "agnostic", "PixelDrawDocs", "experience"),
        ]
        for folder, prefix, scope, ver, author, ev_type in curated_sources:
            if not folder.is_dir():
                continue
            for md_path in sorted(folder.glob("*.md")):
                raw = md_path.read_text(encoding="utf-8", errors="ignore")
                meta, body = parse_frontmatter(raw)
                title = str(meta.get("title") or md_path.stem.replace("_", " ").title())
                doc_id = safe_doc_id(prefix, md_path.stem)
                dom = infer_domain(f"{title}\n{body[:3000]}", taxonomy=taxonomy)
                pfs = extract_pitfall_rows_from_curated_md(
                    doc_id, dom, ver, md_path.as_posix(), raw
                )
                totals["pitfalls"] += len(pfs)
                _ingest_one(
                    engine,
                    doc_id=doc_id,
                    title=title,
                    text=body,
                    tier="curated",
                    domain=dom,
                    engine_scope=scope,
                    unity_version=ver,
                    source_type="synthesis" if prefix == "cur_gbr" else "article",
                    source_url=md_path.as_posix(),
                    author=author,
                    published_at="2026-12-06",
                    trust_tier=2,
                    evidence_type=ev_type,
                    scale_context="solo_indie",
                    validator=validator,
                    taxonomy=taxonomy,
                    pitfalls=pfs,
                    seen_hashes=seen_hashes,
                    batch_items=batch,
                )
                maybe_flush()

        # 3. GameBuildRAG raw files (509 files + 25 Whisper transcripts)
        gbr_raw = base_dir / "GameBuildRAG" / "data" / "raw"
        if gbr_raw.is_dir():
            for fpath in sorted(gbr_raw.rglob("*")):
                if not fpath.is_file() or fpath.suffix.lower() not in {".md", ".txt"}:
                    continue
                txt = fpath.read_text(encoding="utf-8", errors="ignore")
                is_transcript = "transcripts" in fpath.parts
                is_unity = any(k in fpath.stem.lower() for k in ("unity", "u2d", "p1_", "p2_", "p3_", "p5_"))
                ver = infer_legacy_unity_version(fpath.stem, txt, default=("6000.0" if is_unity else "agnostic"))
                _ingest_one(
                    engine,
                    doc_id=safe_doc_id("ev_gbr", fpath.stem),
                    title=fpath.stem.replace("_", " ").title(),
                    text=txt,
                    tier="evidence",
                    domain=None,
                    engine_scope="unity" if is_unity else "agnostic",
                    unity_version=ver,
                    source_type="talk" if is_transcript else "article",
                    source_url=fpath.as_posix(),
                    author="",
                    published_at="",
                    trust_tier=1,
                    evidence_type="experience" if is_transcript else "verified_case",
                    scale_context="agnostic",
                    validator=validator,
                    taxonomy=taxonomy,
                    seen_hashes=seen_hashes,
                    batch_items=batch,
                )
                maybe_flush()

        # 4. YouTube JSON transcripts & Web guides from UnityLessonDocs, GameDocs, PixelDrawDocs
        raw_repos = [
            (base_dir / "UnityLessonDocs" / "raw_sources", "ul", "unity", "2022.3"),
            (base_dir / "GameDocs" / "raw_sources", "gd", "agnostic", "agnostic"),
            (base_dir / "PixelDrawDocs" / "raw_sources", "pd", "aseprite", "agnostic"),
        ]
        for raw_dir, tag, scope, default_ver in raw_repos:
            yt_dir = raw_dir / "youtube" / "videos"
            if yt_dir.is_dir():
                for jf in sorted(yt_dir.glob("*.json")):
                    try:
                        title, url, uploader, pub, body = parse_youtube_json_file(jf)
                    except (json.JSONDecodeError, OSError):
                        continue
                    ver = infer_legacy_unity_version(jf.stem, body, default=default_ver)
                    _ingest_one(
                        engine,
                        doc_id=safe_doc_id(f"ev_{tag}_yt", jf.stem),
                        title=title,
                        text=body,
                        tier="evidence",
                        domain=None,
                        engine_scope=scope,
                        unity_version=ver,
                        source_type="video",
                        source_url=url or jf.as_posix(),
                        author=uploader,
                        published_at=pub,
                        trust_tier=2,
                        evidence_type="experience",
                        scale_context="solo_indie",
                        validator=validator,
                        taxonomy=taxonomy,
                        seen_hashes=seen_hashes,
                        batch_items=batch,
                    )
                    maybe_flush()

            web_dir = raw_dir / "web"
            if web_dir.is_dir():
                for wf in sorted(web_dir.iterdir()):
                    if not wf.is_file() or wf.suffix.lower() not in {".md", ".txt", ".html", ".json"}:
                        continue
                    raw_txt = wf.read_text(encoding="utf-8", errors="ignore")
                    title = wf.stem.replace("_", " ").title()
                    src_url = wf.as_posix()
                    if wf.suffix.lower() == ".json":
                        try:
                            j = json.loads(raw_txt)
                            title = str(j.get("title") or title)
                            src_url = str(j.get("url") or src_url)
                            raw_txt = str(j.get("text") or j.get("content") or raw_txt)
                        except json.JSONDecodeError:
                            pass
                    ver = infer_legacy_unity_version(wf.stem, raw_txt, default=default_ver)
                    _ingest_one(
                        engine,
                        doc_id=safe_doc_id(f"ev_{tag}_web", wf.stem),
                        title=title,
                        text=raw_txt,
                        tier="evidence",
                        domain=None,
                        engine_scope=scope,
                        unity_version=ver,
                        source_type="article",
                        source_url=src_url,
                        author="",
                        published_at="",
                        trust_tier=1 if tag == "gd" else 2,
                        evidence_type="theory" if tag == "gd" else "experience",
                        scale_context="agnostic",
                        validator=validator,
                        taxonomy=taxonomy,
                        seen_hashes=seen_hashes,
                        batch_items=batch,
                    )
                    maybe_flush()

        # 5. Clean GitHub code/docs (filtering out Library/Temp/.git completely!)
        gh_targets = [
            (base_dir / "UnityLessonDocs" / "raw_sources" / "github" / "SunnyValley_ContextSteering", "ev_gh_sv_steer", "unity", "2022.3", "ai_navigation"),
            (base_dir / "UnityLessonDocs" / "raw_sources" / "github" / "SunnyValley_ProceduralDungeon", "ev_gh_sv_dung", "unity", "2022.3", "level_world_design"),
            (base_dir / "UnityLessonDocs" / "raw_sources" / "github" / "SunnyValley_Tank2D", "ev_gh_sv_tank", "unity", "2022.3", "combat_feel"),
            (base_dir / "UnityLessonDocs" / "raw_sources" / "github" / "NavMeshPlus", "ev_gh_navmeshplus", "unity", "2022.3", "ai_navigation"),
            (base_dir / "PixelDrawDocs" / "raw_sources" / "github" / "aseprite_docs", "ev_gh_aseprite", "aseprite", "agnostic", "pixel_art_pipeline"),
            (base_dir / "GameDocs" / "raw_sources" / "github" / "game_programming_patterns", "ev_gh_gpp", "agnostic", "agnostic", "foundation"),
        ]
        for repo_path, prefix, scope, ver, dom in gh_targets:
            for fpath in iter_clean_repo_files(repo_path):
                code = fpath.read_text(encoding="utf-8", errors="ignore")
                rel = fpath.relative_to(repo_path).as_posix()
                ext = fpath.suffix.lower().lstrip(".")
                body = code if ext == "md" else f"## {rel}\n\n```{ext}\n{code}\n```"
                _ingest_one(
                    engine,
                    doc_id=safe_doc_id(prefix, rel.replace("/", "_")),
                    title=f"{repo_path.name}: {rel}",
                    text=body,
                    tier="evidence",
                    domain=dom,
                    engine_scope=scope,
                    unity_version=ver,
                    source_type="code_ref" if ext != "md" else "docs",
                    source_url=fpath.as_posix(),
                    author=repo_path.name,
                    published_at="",
                    trust_tier=2 if scope == "unity" else 1,
                    evidence_type="verified_case",
                    scale_context="solo_indie",
                    validator=validator,
                    taxonomy=taxonomy,
                    seen_hashes=seen_hashes,
                    batch_items=batch,
                )
                maybe_flush()

        # 6. Selective Unity 6000.3 2D/Core Manual pages from UnityDocs SQLite
        if include_unity63_manual_subset and cfg.unity_docs_db.is_file():
            udb = sqlite3.connect(f"{cfg.unity_docs_db.as_uri()}?mode=ro", uri=True, timeout=30)
            udb.row_factory = sqlite3.Row
            try:
                like_clauses = " OR ".join("p.url LIKE ?" for _ in _UNITY63_MANUAL_URL_PREFIXES)
                like_params = [f"%{p}%" for p in _UNITY63_MANUAL_URL_PREFIXES]
                pages = udb.execute(
                    f"""
                    SELECT p.url, p.title, p.first_chunk, p.chunk_count
                    FROM pages p
                    WHERE p.kind = 'manual' AND p.version = '6000.3' AND ({like_clauses})
                    LIMIT ?
                    """,
                    (*like_params, max_unity63_pages),
                ).fetchall()
                for page in pages:
                    rows = udb.execute(
                        "SELECT body FROM chunks WHERE rowid >= ? AND rowid < ? ORDER BY rowid",
                        (page["first_chunk"], page["first_chunk"] + page["chunk_count"]),
                    ).fetchall()
                    full_text = "\n\n".join(r["body"] for r in rows if r["body"])
                    url_leaf = page["url"].rstrip("/").split("/")[-1].removesuffix(".html")
                    _ingest_one(
                        engine,
                        doc_id=safe_doc_id("ev_u63", f"{page['title'] or 'page'}_{url_leaf}"),
                        title=f"Unity 6.3 Manual: {page['title']}",
                        text=full_text,
                        tier="evidence",
                        domain=None,
                        engine_scope="unity",
                        unity_version="6000.3",
                        source_type="docs",
                        source_url=page["url"],
                        author="Unity Technologies",
                        published_at="2026",
                        trust_tier=0,
                        evidence_type="official_doc",
                        scale_context="agnostic",
                        validator=validator,
                        taxonomy=taxonomy,
                        seen_hashes=seen_hashes,
                        batch_items=batch,
                    )
                    maybe_flush()
            finally:
                udb.close()

        maybe_flush(force=True)
        engine.sqlite.set_meta("embedder", engine.embedder.name)
    finally:
        engine.close()

    return totals
