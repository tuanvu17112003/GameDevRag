from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ..bilingual import is_fts_stopword
from ..models import ChunkRecord, DocumentRecord, GuardrailIssue, PitfallRecord, SectionRecord


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_fts_query(tokens: list[str], symbols: list[str] | None = None) -> str:
    cleaned = [
        t.strip()
        for t in tokens
        if t.strip() and len(t.strip()) >= 2 and not is_fts_stopword(t)
    ]
    sym_cleaned = [s.strip() for s in (symbols or []) if s.strip()]
    parts: list[str] = []
    for s in sym_cleaned[:6]:
        esc = s.replace('"', "")
        if esc:
            parts.append(f'symbols_text:"{esc}"')
            parts.append(f'"{esc}"')
    for tok in cleaned[:18]:
        esc = tok.replace('"', "")
        if esc:
            parts.append(f'"{esc}"')
    # Deduplicate preserving order
    unique = list(dict.fromkeys(parts))
    return " OR ".join(unique)


class SQLiteStore:
    """Local-first relational + FTS5 BM25 + Pitfalls + Graph storage."""

    def __init__(self, db_path: str | Path, *, read_only: bool = False):
        self.db_path = Path(db_path)
        self.read_only = read_only
        self._local = threading.local()
        self._conns: list[sqlite3.Connection] = []
        self._conns_lock = threading.Lock()
        if read_only and not self.db_path.exists():
            raise FileNotFoundError(f"SQLite index not found at {self.db_path}")
        if not read_only:
            self.db_path.parent.mkdir(parents=True, exist_ok=True)
            self.init_schema()

    @property
    def conn(self) -> sqlite3.Connection:
        c = getattr(self._local, "conn", None)
        if c is not None:
            return c
        if self.read_only:
            c = sqlite3.connect(
                f"{self.db_path.as_uri()}?mode=ro",
                uri=True,
                timeout=30,
                check_same_thread=False,
            )
        else:
            c = sqlite3.connect(self.db_path, timeout=60, check_same_thread=False)
            c.execute("PRAGMA journal_mode=WAL")
            c.execute("PRAGMA synchronous=NORMAL")
        c.execute("PRAGMA foreign_keys=ON")
        c.row_factory = sqlite3.Row
        self._local.conn = c
        with self._conns_lock:
            self._conns.append(c)
        return c

    def close(self) -> None:
        with self._conns_lock:
            for c in self._conns:
                try:
                    c.close()
                except sqlite3.Error:
                    pass
            self._conns.clear()
        self._local = threading.local()

    def __enter__(self) -> "SQLiteStore":
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def init_schema(self) -> None:
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS meta (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS documents (
                doc_id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                tier TEXT NOT NULL,
                domain TEXT NOT NULL,
                subtopics_json TEXT NOT NULL,
                engine_scope TEXT NOT NULL,
                unity_version TEXT NOT NULL,
                render_pipeline TEXT NOT NULL,
                source_type TEXT NOT NULL,
                source_url TEXT NOT NULL,
                author TEXT NOT NULL,
                published_at TEXT NOT NULL,
                trust_tier INTEGER NOT NULL,
                evidence_type TEXT NOT NULL,
                scale_context TEXT NOT NULL,
                validation_status TEXT NOT NULL,
                warnings_json TEXT NOT NULL,
                metadata_json TEXT NOT NULL,
                content_hash TEXT NOT NULL,
                raw_markdown TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_docs_tier_domain ON documents(tier, domain, unity_version);

            CREATE TABLE IF NOT EXISTS sections (
                section_id TEXT PRIMARY KEY,
                doc_id TEXT NOT NULL REFERENCES documents(doc_id) ON DELETE CASCADE,
                heading TEXT NOT NULL,
                section_order INTEGER NOT NULL,
                section_kind TEXT NOT NULL,
                content TEXT NOT NULL,
                char_count INTEGER NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_sections_doc ON sections(doc_id, section_order);

            CREATE TABLE IF NOT EXISTS chunks (
                chunk_id TEXT PRIMARY KEY,
                doc_id TEXT NOT NULL REFERENCES documents(doc_id) ON DELETE CASCADE,
                section_id TEXT NOT NULL REFERENCES sections(section_id) ON DELETE CASCADE,
                tier TEXT NOT NULL,
                domain TEXT NOT NULL,
                engine_scope TEXT NOT NULL,
                unity_version TEXT NOT NULL,
                trust_tier INTEGER NOT NULL,
                validation_status TEXT NOT NULL,
                heading TEXT NOT NULL,
                symbols_text TEXT NOT NULL,
                content TEXT NOT NULL,
                chunk_order INTEGER NOT NULL,
                source_url TEXT NOT NULL,
                warnings_json TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_chunks_filter ON chunks(tier, domain, unity_version, validation_status);

            CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(
                heading,
                symbols_text,
                content,
                chunk_id UNINDEXED,
                doc_id UNINDEXED,
                section_id UNINDEXED,
                tier UNINDEXED,
                domain UNINDEXED,
                unity_version UNINDEXED,
                tokenize='unicode61 remove_diacritics 2'
            );

            CREATE TABLE IF NOT EXISTS pitfalls (
                pitfall_id TEXT PRIMARY KEY,
                doc_id TEXT NOT NULL REFERENCES documents(doc_id) ON DELETE CASCADE,
                domain TEXT NOT NULL,
                unity_version TEXT NOT NULL,
                symptom TEXT NOT NULL,
                root_cause TEXT NOT NULL,
                fix TEXT NOT NULL,
                severity TEXT NOT NULL,
                source_url TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_pitfalls_domain ON pitfalls(domain, severity);

            CREATE VIRTUAL TABLE IF NOT EXISTS pitfalls_fts USING fts5(
                symptom,
                root_cause,
                fix,
                domain UNINDEXED,
                pitfall_id UNINDEXED,
                tokenize='unicode61 remove_diacritics 2'
            );

            CREATE TABLE IF NOT EXISTS graph_edges (
                src_id TEXT NOT NULL,
                relation TEXT NOT NULL,
                dst_id TEXT NOT NULL,
                metadata_json TEXT NOT NULL DEFAULT '{}',
                PRIMARY KEY (src_id, relation, dst_id)
            );

            CREATE TABLE IF NOT EXISTS validation_issues (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                doc_id TEXT NOT NULL REFERENCES documents(doc_id) ON DELETE CASCADE,
                rule_id TEXT NOT NULL,
                severity TEXT NOT NULL,
                line_no INTEGER NOT NULL,
                snippet TEXT NOT NULL,
                message TEXT NOT NULL,
                replacement TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS sources_registry (
                source_key TEXT PRIMARY KEY,
                source_type TEXT NOT NULL,
                url_or_path TEXT NOT NULL,
                etag TEXT NOT NULL DEFAULT '',
                last_modified TEXT NOT NULL DEFAULT '',
                content_hash TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'pending',
                last_ingested_at TEXT NOT NULL DEFAULT ''
            );
            """
        )
        self.conn.commit()

    def set_meta(self, key: str, value: str) -> None:
        with self.conn:
            self.conn.execute(
                "INSERT INTO meta(key, value) VALUES (?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (key, value),
            )

    def get_meta(self, key: str) -> str | None:
        row = self.conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
        return str(row["value"]) if row else None

    def upsert_document(
        self,
        doc: DocumentRecord,
        sections: list[SectionRecord],
        chunks: list[ChunkRecord],
        pitfalls: list[PitfallRecord] | None = None,
        edges: list[tuple[str, str, str, dict[str, Any]]] | None = None,
        issues: list[GuardrailIssue] | None = None,
    ) -> None:
        """Atomically insert or replace a document and all derived sections/chunks/FTS/pitfalls/edges."""
        now = _utc_now()
        with self.conn:
            # Delete FTS entries explicitly before cascading chunks/pitfalls
            self.conn.execute("DELETE FROM chunks_fts WHERE doc_id = ?", (doc.doc_id,))
            self.conn.execute(
                "DELETE FROM pitfalls_fts WHERE pitfall_id IN (SELECT pitfall_id FROM pitfalls WHERE doc_id = ?)",
                (doc.doc_id,),
            )
            self.conn.execute("DELETE FROM graph_edges WHERE src_id = ?", (doc.doc_id,))
            self.conn.execute("DELETE FROM documents WHERE doc_id = ?", (doc.doc_id,))

            self.conn.execute(
                """
                INSERT INTO documents (
                    doc_id, title, tier, domain, subtopics_json, engine_scope,
                    unity_version, render_pipeline, source_type, source_url, author,
                    published_at, trust_tier, evidence_type, scale_context,
                    validation_status, warnings_json, metadata_json, content_hash,
                    raw_markdown, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    doc.doc_id,
                    doc.title,
                    doc.tier,
                    doc.domain,
                    json.dumps(doc.subtopics, ensure_ascii=False),
                    doc.engine_scope,
                    doc.unity_version,
                    doc.render_pipeline,
                    doc.source_type,
                    doc.source_url,
                    doc.author,
                    doc.published_at,
                    doc.trust_tier,
                    doc.evidence_type,
                    doc.scale_context,
                    doc.validation_status,
                    json.dumps(doc.warnings, ensure_ascii=False),
                    json.dumps(doc.metadata, ensure_ascii=False),
                    doc.content_hash,
                    doc.raw_markdown,
                    now,
                ),
            )

            self.conn.executemany(
                """
                INSERT INTO sections (section_id, doc_id, heading, section_order, section_kind, content, char_count)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (s.section_id, s.doc_id, s.heading, s.section_order, s.section_kind, s.content, s.char_count)
                    for s in sections
                ],
            )

            chunk_rows = []
            fts_rows = []
            for c in chunks:
                symbols_str = " ".join(c.symbols)
                chunk_rows.append(
                    (
                        c.chunk_id,
                        c.doc_id,
                        c.section_id,
                        c.tier,
                        c.domain,
                        c.engine_scope,
                        c.unity_version,
                        c.trust_tier,
                        c.validation_status,
                        c.heading,
                        symbols_str,
                        c.content,
                        c.chunk_order,
                        c.source_url,
                        json.dumps(c.warnings, ensure_ascii=False),
                    )
                )
                fts_rows.append(
                    (
                        c.heading,
                        symbols_str,
                        c.content,
                        c.chunk_id,
                        c.doc_id,
                        c.section_id,
                        c.tier,
                        c.domain,
                        c.unity_version,
                    )
                )

            self.conn.executemany(
                """
                INSERT INTO chunks (
                    chunk_id, doc_id, section_id, tier, domain, engine_scope,
                    unity_version, trust_tier, validation_status, heading,
                    symbols_text, content, chunk_order, source_url, warnings_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                chunk_rows,
            )
            self.conn.executemany(
                """
                INSERT INTO chunks_fts (
                    heading, symbols_text, content, chunk_id, doc_id, section_id, tier, domain, unity_version
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                fts_rows,
            )

            if pitfalls:
                self.conn.executemany(
                    """
                    INSERT INTO pitfalls (
                        pitfall_id, doc_id, domain, unity_version, symptom, root_cause, fix, severity, source_url
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        (
                            p.pitfall_id,
                            p.doc_id,
                            p.domain,
                            p.unity_version,
                            p.symptom,
                            p.root_cause,
                            p.fix,
                            p.severity,
                            p.source_url,
                        )
                        for p in pitfalls
                    ],
                )
                self.conn.executemany(
                    """
                    INSERT INTO pitfalls_fts (symptom, root_cause, fix, domain, pitfall_id)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    [(p.symptom, p.root_cause, p.fix, p.domain, p.pitfall_id) for p in pitfalls],
                )

            if edges:
                self.conn.executemany(
                    """
                    INSERT OR REPLACE INTO graph_edges (src_id, relation, dst_id, metadata_json)
                    VALUES (?, ?, ?, ?)
                    """,
                    [(src, rel, dst, json.dumps(meta, ensure_ascii=False)) for src, rel, dst, meta in edges],
                )

            if issues:
                self.conn.executemany(
                    """
                    INSERT INTO validation_issues (
                        doc_id, rule_id, severity, line_no, snippet, message, replacement, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        (doc.doc_id, i.rule_id, i.severity, i.line_no, i.snippet, i.message, i.replacement, now)
                        for i in issues
                    ],
                )

    def register_source(
        self,
        source_key: str,
        source_type: str,
        url_or_path: str,
        *,
        etag: str = "",
        last_modified: str = "",
        content_hash: str = "",
        status: str = "ingested",
    ) -> None:
        with self.conn:
            self.conn.execute(
                """
                INSERT INTO sources_registry (
                    source_key, source_type, url_or_path, etag, last_modified, content_hash, status, last_ingested_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(source_key) DO UPDATE SET
                    source_type=excluded.source_type,
                    url_or_path=excluded.url_or_path,
                    etag=excluded.etag,
                    last_modified=excluded.last_modified,
                    content_hash=excluded.content_hash,
                    status=excluded.status,
                    last_ingested_at=excluded.last_ingested_at
                """,
                (source_key, source_type, url_or_path, etag, last_modified, content_hash, status, _utc_now()),
            )

    def get_source(self, source_key: str) -> dict[str, Any] | None:
        row = self.conn.execute("SELECT * FROM sources_registry WHERE source_key = ?", (source_key,)).fetchone()
        return dict(row) if row else None

    def search_fts(
        self,
        tokens: list[str],
        symbols: list[str] | None = None,
        *,
        tiers: list[str] | None = None,
        domain: str | None = None,
        unity_version: str | None = None,
        exclude_quarantined: bool = True,
        limit: int = 30,
    ) -> list[dict[str, Any]]:
        fts_expr = _safe_fts_query(tokens, symbols)
        if not fts_expr:
            return []

        sql = """
            SELECT c.chunk_id, c.doc_id, c.section_id, c.tier, c.domain, c.engine_scope,
                   c.unity_version, c.trust_tier, c.validation_status, c.heading,
                   c.symbols_text, c.content, c.chunk_order, c.source_url, c.warnings_json,
                   d.title AS doc_title, d.author, d.published_at, d.evidence_type,
                   d.scale_context, d.render_pipeline, d.metadata_json,
                   bm25(chunks_fts, 3.0, 8.0, 1.0) AS fts_rank
            FROM chunks_fts
            JOIN chunks c ON c.chunk_id = chunks_fts.chunk_id
            JOIN documents d ON d.doc_id = c.doc_id
            WHERE chunks_fts MATCH ?
        """
        params: list[Any] = [fts_expr]
        if tiers:
            placeholders = ",".join("?" for _ in tiers)
            sql += f" AND c.tier IN ({placeholders})"
            params.extend(tiers)
        if domain:
            sql += " AND c.domain = ?"
            params.append(domain)
        if unity_version:
            sql += " AND c.unity_version IN (?, 'agnostic')"
            params.append(unity_version)
        if exclude_quarantined:
            sql += " AND c.validation_status != 'quarantined'"
        sql += " ORDER BY fts_rank LIMIT ?"
        params.append(limit)

        return [dict(row) for row in self.conn.execute(sql, params)]

    def fetch_chunks_by_ids(self, chunk_ids: list[str]) -> dict[str, dict[str, Any]]:
        if not chunk_ids:
            return {}
        placeholders = ",".join("?" for _ in chunk_ids)
        rows = self.conn.execute(
            f"""
            SELECT c.chunk_id, c.doc_id, c.section_id, c.tier, c.domain, c.engine_scope,
                   c.unity_version, c.trust_tier, c.validation_status, c.heading,
                   c.symbols_text, c.content, c.chunk_order, c.source_url, c.warnings_json,
                   d.title AS doc_title, d.author, d.published_at, d.evidence_type,
                   d.scale_context, d.render_pipeline, d.metadata_json
            FROM chunks c
            JOIN documents d ON d.doc_id = c.doc_id
            WHERE c.chunk_id IN ({placeholders})
            """,
            chunk_ids,
        ).fetchall()
        return {row["chunk_id"]: dict(row) for row in rows}

    def fetch_sections_by_ids(self, section_ids: list[str]) -> dict[str, dict[str, Any]]:
        if not section_ids:
            return {}
        placeholders = ",".join("?" for _ in section_ids)
        rows = self.conn.execute(
            f"SELECT * FROM sections WHERE section_id IN ({placeholders})",
            section_ids,
        ).fetchall()
        return {row["section_id"]: dict(row) for row in rows}

    def search_pitfalls(
        self,
        tokens: list[str],
        *,
        raw_tokens: list[str] | None = None,
        raw_query: str = "",
        domain: str | None = None,
        limit: int = 8,
    ) -> list[dict[str, Any]]:
        fts_expr = _safe_fts_query(tokens)
        if not fts_expr:
            sql = """
                SELECT p.*, d.title AS doc_title
                FROM pitfalls p
                JOIN documents d ON d.doc_id = p.doc_id
                WHERE d.validation_status != 'quarantined'
            """
            params: list[Any] = []
            if domain:
                sql += " AND p.domain = ?"
                params.append(domain)
            sql += " ORDER BY CASE p.severity WHEN 'critical' THEN 0 WHEN 'high' THEN 1 ELSE 2 END, p.pitfall_id LIMIT ?"
            params.append(limit)
            return [dict(row) for row in self.conn.execute(sql, params)]

        cand_limit = max(limit * 4, 24)
        sql = """
            SELECT p.*, d.title AS doc_title, bm25(pitfalls_fts, 3.0, 1.5, 2.0) AS fts_rank
            FROM pitfalls_fts
            JOIN pitfalls p ON p.pitfall_id = pitfalls_fts.pitfall_id
            JOIN documents d ON d.doc_id = p.doc_id
            WHERE pitfalls_fts MATCH ? AND d.validation_status != 'quarantined'
        """
        params = [fts_expr]
        if domain:
            sql += " AND p.domain = ?"
            params.append(domain)
        sql += " ORDER BY fts_rank LIMIT ?"
        params.append(cand_limit)
        rows = [dict(row) for row in self.conn.execute(sql, params)]
        if not rows or not raw_tokens:
            return rows[:limit]

        # Prefer pitfalls that match more original query terms & exact multi-word phrase over secondary expansions
        raw_set = [t.lower() for t in dict.fromkeys(raw_tokens) if t]
        phrase = " ".join(raw_set[:2]) if len(raw_set) >= 2 else ""
        q_low = (raw_query or "").strip().lower()
        scored: list[tuple[float, dict[str, Any]]] = []
        for idx, r in enumerate(rows):
            blob = f"{r.get('symptom', '')} {r.get('root_cause', '')} {r.get('fix', '')}".lower()
            raw_hits = sum(1 for tok in raw_set if tok in blob)
            raw_cov = raw_hits / max(len(raw_set), 1)
            phrase_bonus = 0.6 if (phrase and (phrase in blob or (len(q_low) >= 6 and q_low in blob))) else 0.0
            pb_bonus = 0.25 if str(r.get("pitfall_id", "")).startswith("pb_") else 0.0
            # Negative fts_rank is stronger in SQLite FTS5 BM25
            bm25_norm = -float(r.get("fts_rank", 0.0))
            score = (raw_cov * 2.5) + phrase_bonus + pb_bonus + (bm25_norm * 0.05) - (idx * 0.001)
            scored.append((score, r))
        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [r for _s, r in scored[:limit]]

    def read_document(
        self,
        doc_id: str,
        *,
        section_id: str | None = None,
        offset: int = 0,
        limit: int = 8000,
    ) -> dict[str, Any] | None:
        doc_row = self.conn.execute("SELECT * FROM documents WHERE doc_id = ?", (doc_id,)).fetchone()
        if doc_row is None:
            return None
        doc = dict(doc_row)
        edges = [
            dict(r)
            for r in self.conn.execute(
                "SELECT relation, dst_id, metadata_json FROM graph_edges WHERE src_id = ?", (doc_id,)
            )
        ]
        pitfalls = [
            dict(r)
            for r in self.conn.execute("SELECT * FROM pitfalls WHERE doc_id = ? ORDER BY pitfall_id", (doc_id,))
        ]
        if section_id:
            sec = self.conn.execute(
                "SELECT * FROM sections WHERE section_id = ? AND doc_id = ?", (section_id, doc_id)
            ).fetchone()
            if sec is None:
                raise ValueError(f"Section '{section_id}' not found in document '{doc_id}'")
            text = sec["content"]
        else:
            text = doc["raw_markdown"]

        offset = max(0, int(offset))
        limit = max(1, min(int(limit), 50000))
        slice_text = text[offset : offset + limit]
        next_offset = offset + limit if offset + limit < len(text) else None
        return {
            "doc_id": doc["doc_id"],
            "title": doc["title"],
            "tier": doc["tier"],
            "domain": doc["domain"],
            "unity_version": doc["unity_version"],
            "validation_status": doc["validation_status"],
            "warnings": json.loads(doc["warnings_json"]),
            "metadata": json.loads(doc["metadata_json"]),
            "source_url": doc["source_url"],
            "content": slice_text,
            "total_chars": len(text),
            "next_offset": next_offset,
            "pitfalls": pitfalls,
            "edges": edges,
        }

    def count_review_queue(self) -> int:
        row = self.conn.execute(
            "SELECT count(*) AS cnt FROM documents WHERE validation_status != 'approved'"
        ).fetchone()
        return int(row["cnt"]) if row else 0

    def review_queue(self, limit: int = 25) -> list[dict[str, Any]]:
        safe_limit = max(1, min(int(limit), 200))
        rows = self.conn.execute(
            """
            SELECT d.doc_id, d.title, d.tier, d.domain, d.unity_version, d.validation_status,
                   d.warnings_json, d.source_url,
                   count(v.id) AS issue_count
            FROM documents d
            LEFT JOIN validation_issues v ON v.doc_id = d.doc_id
            WHERE d.validation_status != 'approved'
            GROUP BY d.doc_id
            ORDER BY CASE d.validation_status WHEN 'quarantined' THEN 0 ELSE 1 END, issue_count DESC
            LIMIT ?
            """,
            (safe_limit,),
        ).fetchall()
        out = []
        for r in rows:
            item = dict(r)
            item["warnings"] = json.loads(item.pop("warnings_json"))
            item["issues"] = [
                dict(ir)
                for ir in self.conn.execute(
                    "SELECT rule_id, severity, line_no, snippet, message, replacement FROM validation_issues WHERE doc_id = ?",
                    (item["doc_id"],),
                )
            ]
            out.append(item)
        return out

    def stats(self) -> dict[str, Any]:
        docs_by_tier = {
            r["tier"]: r["cnt"]
            for r in self.conn.execute("SELECT tier, count(*) AS cnt FROM documents GROUP BY tier")
        }
        docs_by_domain = {
            r["domain"]: r["cnt"]
            for r in self.conn.execute("SELECT domain, count(*) AS cnt FROM documents GROUP BY domain")
        }
        docs_by_status = {
            r["validation_status"]: r["cnt"]
            for r in self.conn.execute(
                "SELECT validation_status, count(*) AS cnt FROM documents GROUP BY validation_status"
            )
        }
        chunks_by_tier = {
            r["tier"]: r["cnt"]
            for r in self.conn.execute("SELECT tier, count(*) AS cnt FROM chunks GROUP BY tier")
        }
        pitfalls_count = self.conn.execute("SELECT count(*) FROM pitfalls").fetchone()[0]
        sources_count = self.conn.execute("SELECT count(*) FROM sources_registry").fetchone()[0]
        return {
            "documents_total": sum(docs_by_tier.values()),
            "documents_by_tier": docs_by_tier,
            "documents_by_domain": docs_by_domain,
            "documents_by_status": docs_by_status,
            "chunks_total": sum(chunks_by_tier.values()),
            "chunks_by_tier": chunks_by_tier,
            "pitfalls_total": pitfalls_count,
            "sources_registered": sources_count,
        }
