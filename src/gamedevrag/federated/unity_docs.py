from __future__ import annotations

import re
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Any

from ..bilingual import FTS_STOPWORDS, expand_bilingual_query
from ..text_utils import tokenize

_KINDS = ("manual", "api", "package", "portal")
_EDITOR_VER_RE = re.compile(r"(?:[5-9]|20\d{2}|[67]000)\.\d+(?:\.\d+(?:[abfp]\d+)?)?")
_UNITY_DOC_NOISE_TERMS = FTS_STOPWORDS | frozenset({"unity", "unity6", "setup", "engine", "system", "code", "how"})


def _is_editor_version(version: str) -> bool:
    return bool(_EDITOR_VER_RE.fullmatch(version.strip()))


def _normalize_editor_version(version: str) -> str:
    m = re.match(r"^(\d+\.\d+)", version.strip())
    return m.group(1) if m else version.strip()


class UnityDocsClient:
    """Read-only federated connector to H:/TestAI/UnityDocs/data/unity.sqlite3."""

    def __init__(self, db_path: str | Path, default_version: str = "6000.3"):
        self.db_path = Path(db_path)
        self.default_version = default_version

    def is_available(self) -> bool:
        return self.db_path.is_file()

    def _connect(self) -> sqlite3.Connection:
        if not self.db_path.is_file():
            raise FileNotFoundError(
                f"UnityDocs SQLite not found at {self.db_path}. "
                "Set GAMEDEV_UNITY_DOCS_DB or config/settings.yaml paths.unity_docs_db."
            )
        conn = sqlite3.connect(f"{self.db_path.as_uri()}?mode=ro", uri=True, timeout=30)
        conn.row_factory = sqlite3.Row
        return conn

    def lookup_api(
        self,
        query: str,
        *,
        version: str | None = None,
        kind: str | None = None,
        product: str | None = None,
        limit: int = 5,
    ) -> list[dict[str, Any]]:
        if not isinstance(query, str) or not query.strip():
            raise ValueError("query must be a non-empty string")
        limit = max(1, min(int(limit), 12))
        if kind is not None and kind not in _KINDS:
            raise ValueError(f"kind must be one of {_KINDS}")

        target_ver = (version or self.default_version).strip()
        # Keep raw user query tokens for UnityDocs (do NOT inject broad bilingual expansion into FTS AND)
        raw_tokens = [
            t
            for t in dict.fromkeys(tokenize(query[:300]))
            if len(t) >= 2 and t not in _UNITY_DOC_NOISE_TERMS
        ][:16]
        if not raw_tokens:
            expanded, exp_tokens, _symbols, _intent = expand_bilingual_query(query[:300])
            raw_tokens = [t for t in exp_tokens if len(t) >= 2 and t not in _UNITY_DOC_NOISE_TERMS][:16]
        else:
            expanded = query[:300]
        if not raw_tokens:
            return []

        phrases = [f'"{t}"' for t in raw_tokens]
        dotted = re.findall(r"\b[A-Za-z_]\w*(?:[.-][A-Za-z_]\w*)+", expanded)
        exact_symbols = " OR ".join('"' + w + '"' for w in dotted[:4])
        symbol_parts = re.sub(r"\([^)]*\)$", "", query.strip()).split(".")[-2:]
        exact = ".".join(symbol_parts).casefold()
        parent = f"%.{symbol_parts[0].casefold()}" if len(symbol_parts) == 2 else ""

        clauses: list[str] = []
        params: list[Any] = []

        if kind in ("api", "manual"):
            clauses.append("p.kind = ? AND p.version = ?")
            params.extend([kind, _normalize_editor_version(target_ver)])
        elif kind == "package":
            clauses.append("p.kind = 'package'")
            if not _is_editor_version(target_ver):
                clauses.append("p.version = ?")
                params.append(target_ver)
        elif kind == "portal":
            clauses.append("p.kind = 'portal'")
        else:
            clauses.append("(p.kind NOT IN ('api', 'manual') OR p.version = ?)")
            params.append(_normalize_editor_version(target_ver))

        if product:
            clauses.append("p.product = ? COLLATE NOCASE")
            params.append(product)

        where_sql = " AND ".join(clauses)
        primary = " AND ".join(phrases)
        matches = [f"({primary}) OR symbol:({exact_symbols})" if exact_symbols else primary]
        if len(phrases) > 1:
            # Cap OR fallback to at most 4 terms and pre-limit inside FTS before joining/sorting 1.44M chunks
            matches.append(" OR ".join(phrases[:4]))

        results: dict[str, dict[str, Any]] = {}
        sql = f"""
        SELECT p.url, p.title, p.kind, p.version, p.product,
               c.pos AS chunk_pos, c.symbol AS symbol, c.body AS text
        FROM chunks AS c
        JOIN pages AS p ON p.url = c.url
        WHERE chunks MATCH ? AND {where_sql}
        ORDER BY
            CASE WHEN lower(c.symbol) = ? OR lower(p.title) = ? THEN 0
                 WHEN lower(c.symbol) LIKE ? THEN 1 ELSE 2 END,
            CASE WHEN lower(c.symbol) = ? OR lower(p.title) = ? THEN c.pos ELSE 0 END,
            bm25(chunks, 9.0, 16.0, 1.0),
            c.pos, p.url
        LIMIT ?
        """
        with closing(self._connect()) as db:
            for match_expr in matches:
                rows = db.execute(
                    sql,
                    (match_expr, *params, exact, exact, parent, exact, exact, limit * 10),
                )
                for row in rows:
                    results.setdefault(row["url"], dict(row))
                    if len(results) >= limit:
                        return list(results.values())
        return list(results.values())

    def read_doc(self, url: str, *, start: int = 0, limit: int = 4) -> dict[str, Any]:
        start = max(0, int(start))
        limit = max(1, min(int(limit), 8))
        with closing(self._connect()) as db:
            page = db.execute("SELECT * FROM pages WHERE url = ?", (url,)).fetchone()
            if page is None:
                raise ValueError(f"URL not found in UnityDocs: {url}")
            rows = db.execute(
                """
                SELECT pos AS chunk_pos, body AS text
                FROM chunks
                WHERE rowid >= ? AND rowid < ?
                ORDER BY rowid
                LIMIT ?
                """,
                (page["first_chunk"] + start, page["first_chunk"] + page["chunk_count"], limit + 1),
            ).fetchall()
            return {
                "url": page["url"],
                "title": page["title"],
                "kind": page["kind"],
                "version": page["version"],
                "product": page["product"],
                "chunks": [dict(r) for r in rows[:limit]],
                "next_start": rows[-1]["chunk_pos"] if len(rows) > limit else None,
            }

    def coverage(self, *, product: str | None = None, version: str | None = None) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if product:
            clauses.append("product = ? COLLATE NOCASE")
            params.append(product)
        if version:
            clauses.append("version = ?")
            params.append(version)
        where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        with closing(self._connect()) as db:
            return [
                dict(r)
                for r in db.execute(
                    f"""
                    SELECT kind, version, count(*) AS pages, count(DISTINCT product) AS products
                    FROM pages {where_sql}
                    GROUP BY kind, version
                    ORDER BY kind, version
                    """,
                    params,
                )
            ]
