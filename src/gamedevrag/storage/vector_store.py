from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import lancedb
import pyarrow as pa

from ..models import ChunkRecord

_SAFE_FILTER_RE = re.compile(r"^[A-Za-z0-9_.\-]+$")


def _safe_val(value: str) -> str:
    if not _SAFE_FILTER_RE.fullmatch(value):
        raise ValueError(f"Unsafe filter value: {value!r}")
    return value


class LanceVectorStore:
    """Embedded disk-backed LanceDB store for dense semantic retrieval."""

    TABLE_NAME = "chunks_vec"

    def __init__(self, db_dir: str | Path, dim: int = 1024):
        self.db_dir = Path(db_dir)
        self.dim = dim
        self.db_dir.mkdir(parents=True, exist_ok=True)
        self.db = lancedb.connect(self.db_dir)
        self.schema = pa.schema(
            [
                pa.field("chunk_id", pa.string()),
                pa.field("doc_id", pa.string()),
                pa.field("section_id", pa.string()),
                pa.field("tier", pa.string()),
                pa.field("domain", pa.string()),
                pa.field("engine_scope", pa.string()),
                pa.field("unity_version", pa.string()),
                pa.field("trust_tier", pa.int32()),
                pa.field("validation_status", pa.string()),
                pa.field("vector", pa.list_(pa.float32(), self.dim)),
            ]
        )

    def _has_table(self) -> bool:
        try:
            names = self.db.list_tables()
            if hasattr(names, "tables"):
                names = names.tables
            return self.TABLE_NAME in set(names)
        except Exception:
            return self.TABLE_NAME in set(self.db.table_names())

    def _get_or_create_table(self):
        if self._has_table():
            return self.db.open_table(self.TABLE_NAME)
        return self.db.create_table(self.TABLE_NAME, schema=self.schema, mode="overwrite")

    def upsert_doc_chunks(self, doc_id: str, chunks: list[ChunkRecord], vectors: list[list[float]]) -> int:
        return self.upsert_batch_chunks([doc_id], chunks, vectors)

    def upsert_batch_chunks(
        self, doc_ids: list[str], chunks: list[ChunkRecord], vectors: list[list[float]]
    ) -> int:
        if len(chunks) != len(vectors):
            raise ValueError("chunks and vectors length mismatch")
        tbl = self._get_or_create_table()
        if doc_ids:
            quoted = ", ".join(f"'{_safe_val(d)}'" for d in doc_ids)
            try:
                tbl.delete(f"doc_id IN ({quoted})")
            except Exception:
                pass

        if not chunks:
            return 0

        # Deduplicate within the same batch (last occurrence wins)
        deduped: dict[str, tuple[ChunkRecord, list[float]]] = {}
        for c, vec in zip(chunks, vectors):
            deduped[c.chunk_id] = (c, vec)

        rows = [
            {
                "chunk_id": c.chunk_id,
                "doc_id": c.doc_id,
                "section_id": c.section_id,
                "tier": c.tier,
                "domain": c.domain,
                "engine_scope": c.engine_scope,
                "unity_version": c.unity_version,
                "trust_tier": int(c.trust_tier),
                "validation_status": c.validation_status,
                "vector": [float(v) for v in vec],
            }
            for c, vec in deduped.values()
        ]
        tbl.add(rows)
        return len(rows)

    def count_rows(self) -> int:
        if not self._has_table():
            return 0
        return self.db.open_table(self.TABLE_NAME).count_rows()

    def search(
        self,
        query_vector: list[float],
        *,
        tiers: list[str] | None = None,
        domain: str | None = None,
        unity_version: str | None = None,
        exclude_quarantined: bool = True,
        limit: int = 30,
    ) -> list[dict[str, Any]]:
        if not self._has_table():
            return []
        tbl = self.db.open_table(self.TABLE_NAME)
        if tbl.count_rows() == 0:
            return []

        clauses: list[str] = []
        if tiers:
            quoted = ", ".join(f"'{_safe_val(t)}'" for t in tiers)
            clauses.append(f"tier IN ({quoted})")
        if domain:
            clauses.append(f"domain = '{_safe_val(domain)}'")
        if unity_version:
            clauses.append(f"unity_version IN ('{_safe_val(unity_version)}', 'agnostic')")
        if exclude_quarantined:
            clauses.append("validation_status != 'quarantined'")

        q = tbl.search(query_vector).metric("cosine")
        if clauses:
            q = q.where(" AND ".join(clauses), prefilter=True)
        hits = q.limit(limit).to_list()
        return [
            {
                "chunk_id": h["chunk_id"],
                "doc_id": h["doc_id"],
                "section_id": h["section_id"],
                "similarity": round(max(0.0, 1.0 - float(h.get("_distance", 1.0))), 6),
            }
            for h in hits
        ]
