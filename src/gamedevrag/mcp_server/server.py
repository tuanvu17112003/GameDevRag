from __future__ import annotations

import contextlib
import sys
import threading
from typing import Any

from fastmcp import FastMCP

from ..references import get_design_reference as _get_design_reference
from ..retrieval.engine import RetrievalEngine

_ENGINE: RetrievalEngine | None = None
_ENGINE_LOCK = threading.Lock()


def _get_engine() -> RetrievalEngine:
    global _ENGINE
    if _ENGINE is None:
        with _ENGINE_LOCK:
            if _ENGINE is None:
                # Redirect any lazy model/storage stdout noise away from stdio JSON-RPC pipe
                with contextlib.redirect_stdout(sys.stderr):
                    engine = RetrievalEngine(read_only=True)
                    _ = engine.embedder
                    _ = engine.vector_store
                    _ENGINE = engine
    return _ENGINE


def build_server() -> FastMCP:
    mcp = FastMCP(
        "gamedev-rag",
        instructions=(
            "Playbook-First 3-Tier RAG for Unity 6000.3 2D Top-Down game development. "
            "Workflow: (1) Call get_playbook first for architecture, Thin MonoBehaviour + "
            "ScriptableObject + Plain C# patterns, starting numbers, and pitfalls; "
            "(2) Call lookup_unity_api (default version='6000.3') for exact Unity C# API "
            "signatures and component properties; (3) Call get_pitfalls before finalizing code "
            "or fixing bugs; (4) Call search_evidence only when deep case studies, GDC talks, "
            "or math proofs are needed. Always respect deprecation warnings and cite sources."
        ),
    )

    @mcp.tool()
    def get_playbook(
        query: str,
        domain: str | None = None,
        unity_version: str | None = None,
        limit: int = 3,
    ) -> dict[str, Any]:
        """Search Tier-1 Feature Playbook Cards (patterns, pitfalls, starting numbers). Clean of legacy Unity APIs."""
        return _get_engine().search_playbooks(
            query, domain=domain, unity_version=unity_version, limit=limit
        )

    @mcp.tool()
    def lookup_unity_api(
        query: str,
        version: str = "6000.3",
        kind: str | None = None,
        product: str | None = None,
        limit: int = 5,
    ) -> list[dict[str, Any]]:
        """Lookup authoritative Unity C# Scripting API, Manual, or Package docs (default 6000.3)."""
        return _get_engine().lookup_unity_api(
            query, version=version, kind=kind, product=product, limit=limit
        )

    @mcp.tool()
    def read_unity_doc(url: str, start: int = 0, limit: int = 4) -> dict[str, Any]:
        """Read sequential chunks of a Unity doc page returned by lookup_unity_api."""
        return _get_engine().read_unity_doc(url, start=start, limit=limit)

    @mcp.tool()
    def get_pitfalls(
        symptom_or_topic: str,
        domain: str | None = None,
        limit: int = 8,
    ) -> list[dict[str, Any]]:
        """Query verified 2D Top-Down Unity & Game Design pitfalls and exact veteran fixes."""
        return _get_engine().search_pitfalls(symptom_or_topic, domain=domain, limit=limit)

    @mcp.tool()
    def search_evidence(
        query: str,
        domain: str | None = None,
        unity_version: str | None = None,
        limit: int = 5,
    ) -> dict[str, Any]:
        """Deep-dive into Tier-3 primary evidence (GDC transcripts, postmortems, Red Blob Games, Aseprite docs)."""
        return _get_engine().search_evidence(
            query, domain=domain, unity_version=unity_version, limit=limit
        )

    @mcp.tool()
    def read_document(
        doc_id: str,
        section_id: str | None = None,
        offset: int = 0,
        limit: int = 8000,
    ) -> dict[str, Any] | None:
        """Read a full Playbook Card or Evidence document/section by doc_id."""
        return _get_engine().read_document(doc_id, section_id=section_id, offset=offset, limit=limit)

    @mcp.tool()
    def get_design_reference(topic: str = "all") -> dict[str, Any]:
        """Get quick-reference 2D top-down & Adventure RPG metrics, hex color ramps, Unity 6000.3 Day-0/elevation layers, and pixel PNG paths (topics: all, palettes, metrics, adventure_combat_metrics, layers, elevation_layers, pixel_art_refs)."""
        return _get_design_reference(topic)

    @mcp.tool()
    def knowledge_audit(action: str = "stats", limit: int = 25) -> dict[str, Any]:
        """Inspect index counts, vector row parity, UnityDocs status, or validation review queue."""
        return _get_engine().audit(action=action, limit=limit)

    return mcp


def main() -> None:
    # Warm up engine before starting stdio server loop so concurrent first requests do not race
    _get_engine()
    build_server().run()


if __name__ == "__main__":
    main()
