from __future__ import annotations

import json
import re
from typing import Any

from ..bilingual import expand_bilingual_query, is_fts_stopword
from ..config import Settings, load_settings
from ..embedder import OnnxReranker, get_embedder
from ..federated.unity_docs import UnityDocsClient
from ..storage.sqlite_store import SQLiteStore
from ..storage.vector_store import LanceVectorStore
from ..text_utils import tokenize

_PERSP_3D_TRIGGERS: frozenset[str] = frozenset(
    {"25d", "hd2d", "alabaster", "billboard", "universalrendererdata", "universalrenderer", "texel"}
)
_PERSP_3D_PHRASES: tuple[str, ...] = (
    "2.5d",
    "hd-2d",
    "urp 3d",
    "3d terrain",
    "3d mesh",
    "3d pixel",
    "3d skeleton",
    "địa hình 3d",
    "xương 3d",
)


_OUT_OF_SCOPE_TECH: frozenset[str] = frozenset(
    {
        "unreal", "ue4", "ue5", "nanite", "lumen", "blueprints",
        "godot", "gdscript", "tilemaplayer", "characterbody2d",
        "roblox", "luau", "gamemaker", "rpgmaker", "blender",
        "phaser", "cryengine", "pytorch", "cuda", "nextjs",
        "solidity", "ethereum", "erc20", "blockchain", "kubernetes",
    }
)


class RetrievalEngine:
    """Playbook-First 3-Tier Hybrid Retrieval Engine."""

    def __init__(
        self,
        settings: Settings | None = None,
        *,
        embedder_name: str | None = None,
        read_only: bool = False,
    ):
        self.settings = settings or load_settings()
        self.sqlite = SQLiteStore(self.settings.sqlite_db, read_only=read_only)
        self._embedder_name = embedder_name or self.settings.embedder
        self._embedder = None
        self._reranker = None
        self._vector_store: LanceVectorStore | None = None
        self.unity_docs = UnityDocsClient(
            self.settings.unity_docs_db, default_version=self.settings.default_unity_version
        )

    def close(self) -> None:
        self.sqlite.close()

    @property
    def embedder(self):
        if self._embedder is None:
            self._embedder = get_embedder(self._embedder_name, self.settings.models_dir)
        return self._embedder

    @property
    def vector_store(self) -> LanceVectorStore:
        if self._vector_store is None:
            dim = getattr(self.embedder, "dim", 1024)
            self._vector_store = LanceVectorStore(self.settings.lancedb_dir, dim=dim)
        return self._vector_store

    @property
    def reranker(self) -> OnnxReranker | None:
        if self._reranker is None and self.settings.enable_conditional_rerank:
            model_dir = self.settings.models_dir / self.settings.reranker
            if (model_dir / "onnx" / "model_int8.onnx").exists():
                self._reranker = OnnxReranker(model_dir)
        return self._reranker

    def _hybrid_search_chunks(
        self,
        query: str,
        *,
        tiers: list[str],
        domain: str | None = None,
        unity_version: str | None = None,
        limit: int = 5,
        expand_parent: bool = True,
    ) -> dict[str, Any]:
        if not (query or "").strip():
            raise ValueError("query must not be empty")
        limit = max(1, min(int(limit), 50))
        expanded, tokens, symbols, intent = expand_bilingual_query(query)
        if not tokens and not symbols:
            return {
                "query": query,
                "expanded_query": expanded,
                "intent": intent,
                "exact_symbols": [],
                "low_confidence": True,
                "confidence_warning": "Query contains no searchable terms.",
                "results": [],
            }
        cand_limit = max(80, limit * 10)

        fts_hits = self.sqlite.search_fts(
            tokens,
            symbols,
            tiers=tiers,
            domain=domain,
            unity_version=unity_version,
            exclude_quarantined=True,
            limit=cand_limit,
        )
        fts_ranks = {row["chunk_id"]: idx for idx, row in enumerate(fts_hits, start=1)}
        chunk_map = {row["chunk_id"]: row for row in fts_hits}

        q_vec = self.embedder.embed([expanded])[0]
        vec_hits = self.vector_store.search(
            q_vec,
            tiers=tiers,
            domain=domain,
            unity_version=unity_version,
            exclude_quarantined=True,
            limit=cand_limit,
        )
        vec_ranks = {row["chunk_id"]: idx for idx, row in enumerate(vec_hits, start=1)}
        vec_sims = {row["chunk_id"]: row["similarity"] for row in vec_hits}

        missing = [cid for cid in vec_ranks if cid not in chunk_map]
        if missing:
            chunk_map.update(self.sqlite.fetch_chunks_by_ids(missing))

        rrf_k = self.settings.rrf_k
        symbol_set_lower = {s.lower() for s in symbols}
        q_low = query.lower()
        q_norm_tokens_pre = set(re.findall(r"[a-z0-9]+", q_low))
        wants_3d_25d = bool(_PERSP_3D_TRIGGERS & q_norm_tokens_pre) or any(
            p in q_low for p in _PERSP_3D_PHRASES
        )
        scored: list[tuple[float, dict[str, Any]]] = []
        for cid, info in chunk_map.items():
            rrf = 0.0
            if cid in fts_ranks:
                rrf += 1.0 / (rrf_k + fts_ranks[cid])
            if cid in vec_ranks:
                rrf += 1.0 / (rrf_k + vec_ranks[cid])

            # Trust tier & validation weighting
            tier_bonus = {0: 0.004, 1: 0.002, 2: 0.0, 3: -0.003}.get(info.get("trust_tier", 2), 0.0)
            warn_penalty = -0.003 if info.get("validation_status") == "deprecated_warn" else 0.0
            chunk_syms = {s.lower() for s in (info.get("symbols_text") or "").split()}
            sym_bonus = 0.006 if (symbol_set_lower and (symbol_set_lower & chunk_syms)) else 0.0
            # Keep 2.5D/URP_3D playbooks isolated from default 2D Top-Down queries unless explicitly requested
            is_urp_3d = str(info.get("render_pipeline", "")).upper() == "URP_3D"
            if is_urp_3d:
                persp_adjust = 0.008 if wants_3d_25d else -0.015
            else:
                persp_adjust = 0.0
            final_score = rrf + tier_bonus + warn_penalty + sym_bonus + persp_adjust
            info["score"] = round(final_score, 6)
            info["vector_similarity"] = round(vec_sims.get(cid, 0.0), 6)
            scored.append((final_score, info))

        scored.sort(key=lambda item: item[0], reverse=True)
        candidates = [info for _s, info in scored[: max(limit * 3, 12)]]

        # Conditional reranking: only for conceptual/symptom queries (never exact C# API queries)
        if intent == "symptom_design" and self.reranker is not None and len(candidates) > 1:
            rr_scores = self.reranker.score_pairs(expanded, [c["content"] for c in candidates])
            candidates = [
                c
                for _rs, c in sorted(
                    zip(rr_scores, candidates), key=lambda pair: pair[0], reverse=True
                )
            ]

        top_hits = candidates[:limit]
        section_map = (
            self.sqlite.fetch_sections_by_ids(list({h["section_id"] for h in top_hits}))
            if expand_parent
            else {}
        )

        formatted: list[dict[str, Any]] = []
        for hit in top_hits:
            meta = json.loads(hit.get("metadata_json") or "{}")
            warnings = json.loads(hit.get("warnings_json") or "[]")
            sec = section_map.get(hit["section_id"])
            formatted.append(
                {
                    "chunk_id": hit["chunk_id"],
                    "doc_id": hit["doc_id"],
                    "title": hit["doc_title"],
                    "tier": hit["tier"],
                    "domain": hit["domain"],
                    "unity_version": hit["unity_version"],
                    "validation_status": hit["validation_status"],
                    "warnings": warnings,
                    "heading": hit["heading"],
                    "score": hit["score"],
                    "vector_similarity": hit.get("vector_similarity", 0.0),
                    "snippet": hit["content"],
                    "parent_section": sec["content"] if sec else None,
                    "starting_numbers": meta.get("starting_numbers"),
                    "evidence_ids": meta.get("evidence_ids"),
                    "source_url": hit.get("source_url", ""),
                    "author": hit.get("author", ""),
                    "published_at": hit.get("published_at", ""),
                    "evidence_type": hit.get("evidence_type", ""),
                    "scale_context": hit.get("scale_context", ""),
                }
            )

        max_vec_sim = max((h.get("vector_similarity", 0.0) for h in top_hits), default=0.0)
        q_norm_tokens = q_norm_tokens_pre
        foreign_tech = sorted(q_norm_tokens & _OUT_OF_SCOPE_TECH) if "unity" not in q_norm_tokens else []
        top_has_exact_sym = bool(
            symbol_set_lower
            and max_vec_sim >= 0.35
            and any(symbol_set_lower & {s.lower() for s in (h.get("symbols_text") or "").split()} for h in top_hits)
        )
        low_confidence = (
            (not formatted)
            or bool(foreign_tech)
            or (not top_has_exact_sym and max_vec_sim < 0.50)
        )
        if foreign_tech:
            conf_warn = (
                f"Low confidence: query targets out-of-scope technology ({', '.join(foreign_tech)}); "
                "results reflect the Unity 6000.3 2D Top-Down knowledge base."
            )
        elif low_confidence:
            conf_warn = (
                "Low confidence: weak semantic and lexical match; "
                "query may be outside the Unity 6000.3 2D Top-Down knowledge base."
            )
        else:
            conf_warn = None

        return {
            "query": query,
            "expanded_query": expanded,
            "intent": intent,
            "exact_symbols": symbols,
            "low_confidence": low_confidence,
            "confidence_warning": conf_warn,
            "results": formatted,
        }

    def search_playbooks(
        self,
        query: str,
        *,
        domain: str | None = None,
        unity_version: str | None = None,
        limit: int = 4,
    ) -> dict[str, Any]:
        return self._hybrid_search_chunks(
            query,
            tiers=["playbook"],
            domain=domain,
            unity_version=unity_version,
            limit=limit,
            expand_parent=True,
        )

    def search_evidence(
        self,
        query: str,
        *,
        domain: str | None = None,
        unity_version: str | None = None,
        limit: int = 5,
    ) -> dict[str, Any]:
        return self._hybrid_search_chunks(
            query,
            tiers=["evidence", "curated"],
            domain=domain,
            unity_version=unity_version,
            limit=limit,
            expand_parent=False,
        )

    def search_pitfalls(
        self,
        query: str,
        *,
        domain: str | None = None,
        limit: int = 8,
    ) -> list[dict[str, Any]]:
        if not (query or "").strip():
            raise ValueError("query must not be empty")
        _expanded, tokens, _symbols, _intent = expand_bilingual_query(query)
        raw_tokens = [t for t in dict.fromkeys(tokenize(query)) if len(t) >= 2 and not is_fts_stopword(t)]
        if not tokens:
            return []
        return self.sqlite.search_pitfalls(
            tokens, raw_tokens=raw_tokens, raw_query=query, domain=domain, limit=limit
        )

    def lookup_unity_api(
        self,
        query: str,
        *,
        version: str | None = None,
        kind: str | None = None,
        product: str | None = None,
        limit: int = 5,
    ) -> list[dict[str, Any]]:
        if not (query or "").strip():
            raise ValueError("query must not be empty")
        return self.unity_docs.lookup_api(
            query,
            version=version or self.settings.default_unity_version,
            kind=kind,
            product=product,
            limit=limit,
        )

    def read_unity_doc(self, url: str, *, start: int = 0, limit: int = 4) -> dict[str, Any]:
        return self.unity_docs.read_doc(url, start=start, limit=limit)

    def read_document(
        self,
        doc_id: str,
        *,
        section_id: str | None = None,
        offset: int = 0,
        limit: int = 8000,
    ) -> dict[str, Any] | None:
        return self.sqlite.read_document(doc_id, section_id=section_id, offset=offset, limit=limit)

    def audit(self, action: str = "stats", limit: int = 25) -> dict[str, Any]:
        if action == "review_queue":
            clamped = max(1, min(int(limit), 200))
            items = self.sqlite.review_queue(limit=clamped)
            total_flagged = self.sqlite.count_review_queue()
            return {
                "total_flagged": total_flagged,
                "returned": len(items),
                "truncated": total_flagged > len(items),
                "review_queue": items,
            }
        stats = self.sqlite.stats()
        stats["vector_rows"] = self.vector_store.count_rows()
        stats["unity_docs_connected"] = self.unity_docs.is_available()
        stats["default_unity_version"] = self.settings.default_unity_version
        return stats
