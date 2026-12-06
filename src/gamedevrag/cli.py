from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .config import load_settings
from .guardrails import GuardrailValidator
from .ingest.legacy_migrator import run_legacy_migration
from .ingest.manifest import ingest_manifest
from .playbook import compile_playbook_records, load_playbook_file
from .retrieval.engine import RetrievalEngine


def _configure_stdio() -> None:
    try:
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
        sys.stderr.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
    except (AttributeError, ValueError):
        pass


def cmd_validate_playbooks(args) -> int:
    settings = load_settings()
    target_dir = Path(args.dir) if args.dir else settings.playbooks_dir
    validator = GuardrailValidator(settings.root / "config" / "guardrails.yaml")
    files = sorted(target_dir.rglob("*.md"))
    if not files:
        print(f"No playbook markdown files found under {target_dir}")
        return 0

    had_error = False
    for path in files:
        card = load_playbook_file(path, validator=validator)
        errors = [i for i in card.guardrail_issues if i.severity == "error"]
        warns = [i for i in card.guardrail_issues if i.severity != "error"]
        status = "FAIL" if errors else ("WARN" if warns else "PASS")
        print(
            f"[{status}] {card.doc_id} ({path.name}) | pitfalls={len(card.pitfalls)} "
            f"| errors={len(errors)} warnings={len(warns)}"
        )
        for issue in card.guardrail_issues:
            print(
                f"   L{issue.line_no} [{issue.severity}:{issue.rule_id}] "
                f"{issue.message} -> {issue.replacement}"
            )
        if errors:
            had_error = True
    return 1 if had_error else 0


def cmd_ingest_playbooks(args) -> int:
    settings = load_settings()
    target_dir = Path(args.dir) if args.dir else settings.playbooks_dir
    files = sorted(target_dir.rglob("*.md"))
    if not files:
        print(f"No playbook markdown files found under {target_dir}")
        return 1

    validator = GuardrailValidator(settings.root / "config" / "guardrails.yaml")
    engine = RetrievalEngine(settings, embedder_name=args.embedder, read_only=False)
    try:
        total_chunks = 0
        total_pitfalls = 0
        for path in files:
            card = load_playbook_file(path, validator=validator)
            doc, sections, chunks, edges = compile_playbook_records(
                card, validator=validator, max_chunk_chars=settings.max_child_chars
            )
            vectors = engine.embedder.embed([c.content for c in chunks])
            engine.sqlite.upsert_document(
                doc, sections, chunks, card.pitfalls, edges, card.guardrail_issues
            )
            engine.vector_store.upsert_doc_chunks(doc.doc_id, chunks, vectors)
            engine.sqlite.register_source(
                f"playbook:{doc.doc_id}",
                "playbook",
                path.as_posix(),
                content_hash=doc.content_hash,
                status=doc.validation_status,
            )
            total_chunks += len(chunks)
            total_pitfalls += len(card.pitfalls)
            print(
                f"Ingested {doc.doc_id}: status={doc.validation_status}, "
                f"sections={len(sections)}, chunks={len(chunks)}, pitfalls={len(card.pitfalls)}"
            )
        engine.sqlite.set_meta("embedder", engine.embedder.name)
        print(f"Done: {len(files)} playbooks, {total_chunks} chunks, {total_pitfalls} pitfalls.")
    finally:
        engine.close()
    return 0


def cmd_migrate_legacy(args) -> int:
    settings = load_settings()
    res = run_legacy_migration(
        settings,
        embedder_name=args.embedder,
        base_dir=Path(args.base_dir),
        include_unity63_manual_subset=not args.no_unity63_subset,
        max_unity63_pages=args.max_unity63_pages,
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


def cmd_ingest_manifest(args) -> int:
    settings = load_settings()
    res = ingest_manifest(
        args.manifest, settings=settings, embedder_name=args.embedder, force=args.force
    )
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


def cmd_search(args) -> int:
    settings = load_settings()
    engine = RetrievalEngine(settings, embedder_name=args.embedder, read_only=True)
    try:
        if args.tier == "evidence":
            res = engine.search_evidence(args.query, domain=args.domain, limit=args.limit)
        else:
            res = engine.search_playbooks(args.query, domain=args.domain, limit=args.limit)
        print(json.dumps(res, ensure_ascii=False, indent=2))
    finally:
        engine.close()
    return 0


def cmd_pitfalls(args) -> int:
    settings = load_settings()
    engine = RetrievalEngine(settings, embedder_name="hash", read_only=True)
    try:
        res = engine.search_pitfalls(args.query, domain=args.domain, limit=args.limit)
        print(json.dumps(res, ensure_ascii=False, indent=2))
    finally:
        engine.close()
    return 0


def cmd_lookup_api(args) -> int:
    settings = load_settings()
    engine = RetrievalEngine(settings, embedder_name="hash", read_only=True)
    try:
        hits = engine.lookup_unity_api(
            args.query, version=args.version, kind=args.kind, product=args.product, limit=args.limit
        )
        print(json.dumps(hits, ensure_ascii=False, indent=2))
    finally:
        engine.close()
    return 0


def cmd_stats(args) -> int:
    settings = load_settings()
    engine = RetrievalEngine(settings, embedder_name="hash", read_only=True)
    try:
        print(json.dumps(engine.audit("stats"), ensure_ascii=False, indent=2))
    finally:
        engine.close()
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="gamedev-rag", description="GameDevRag CLI (Playbook-First 3-Tier RAG)")
    p.add_argument("--embedder", default=None, help="Override embedder (hash | bge-m3-onnx)")
    sub = p.add_subparsers(dest="command", required=True)

    p_val = sub.add_parser("validate-playbooks", help="Run Unity 6000.3 guardrails on playbooks/")
    p_val.add_argument("--dir", default=None)
    p_val.set_defaults(func=cmd_validate_playbooks)

    p_ing = sub.add_parser("ingest-playbooks", help="Index Feature Playbook Cards into SQLite + LanceDB")
    p_ing.add_argument("--dir", default=None)
    p_ing.set_defaults(func=cmd_ingest_playbooks)

    p_mig = sub.add_parser("migrate-legacy", help="Migrate curated docs & raw evidence from H:/TestAI/*")
    p_mig.add_argument("--base-dir", default="H:/TestAI")
    p_mig.add_argument("--no-unity63-subset", action="store_true")
    p_mig.add_argument("--max-unity63-pages", type=int, default=120)
    p_mig.set_defaults(func=cmd_migrate_legacy)

    p_man = sub.add_parser("ingest-manifest", help="Ingest a declarative YAML manifest")
    p_man.add_argument("manifest")
    p_man.add_argument("--force", action="store_true")
    p_man.set_defaults(func=cmd_ingest_manifest)

    p_sea = sub.add_parser("search", help="Search Playbooks or Evidence Vault")
    p_sea.add_argument("query")
    p_sea.add_argument("--tier", choices=["playbook", "evidence"], default="playbook")
    p_sea.add_argument("--domain", default=None)
    p_sea.add_argument("--limit", type=int, default=3)
    p_sea.set_defaults(func=cmd_search)

    p_pf = sub.add_parser("pitfalls", help="Query structured pitfalls catalog")
    p_pf.add_argument("query")
    p_pf.add_argument("--domain", default=None)
    p_pf.add_argument("--limit", type=int, default=8)
    p_pf.set_defaults(func=cmd_pitfalls)

    p_api = sub.add_parser("lookup-api", help="Federated lookup into UnityDocs SQLite")
    p_api.add_argument("query")
    p_api.add_argument("--version", default="6000.3")
    p_api.add_argument("--kind", default=None)
    p_api.add_argument("--product", default=None)
    p_api.add_argument("--limit", type=int, default=5)
    p_api.set_defaults(func=cmd_lookup_api)

    p_st = sub.add_parser("stats", help="Show index and UnityDocs status")
    p_st.set_defaults(func=cmd_stats)
    return p


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
