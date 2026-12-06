from __future__ import annotations

import asyncio
from pathlib import Path

import pytest
from fastmcp import Client

from gamedevrag.federated.unity_docs import UnityDocsClient
from gamedevrag.mcp_server.server import build_server

UNITY_DB = Path("H:/TestAI/UnityDocs/data/unity.sqlite3")


@pytest.mark.skipif(not UNITY_DB.is_file(), reason="External UnityDocs SQLite not present")
def test_federated_unity_6000_3_api_and_package_lookup():
    client = UnityDocsClient(UNITY_DB, default_version="6000.3")
    assert client.is_available()

    hits = client.lookup_api("Rigidbody2D.linearVelocity", version="6000.3", limit=3)
    assert hits, "Expected Unity 6000.3 Rigidbody2D.linearVelocity docs"
    assert hits[0]["version"] == "6000.3"
    assert "linearvelocity" in hits[0]["url"].lower()

    # Package lookup should still succeed when caller keeps default Editor version 6000.3
    pkg_hits = client.lookup_api("InputAction rebinding", version="6000.3", kind="package", product="com.unity.inputsystem", limit=3)
    assert pkg_hits
    assert pkg_hits[0]["product"] == "com.unity.inputsystem"

    page = client.read_doc(hits[0]["url"], start=0, limit=2)
    assert page["chunks"]


def test_mcp_server_registers_expected_tools_and_calls_end_to_end():
    async def _run():
        mcp = build_server()
        async with Client(mcp) as client:
            tools = await client.list_tools()
            names = [t.name for t in tools]
            assert names == [
                "get_playbook",
                "lookup_unity_api",
                "read_unity_doc",
                "get_pitfalls",
                "search_evidence",
                "read_document",
                "get_design_reference",
                "knowledge_audit",
            ]
            # Only exercise live DB calls when the local index exists
            if Path("H:/TestAI/GameDevRag/data/gamedev.sqlite3").is_file():
                audit = await client.call_tool("knowledge_audit", {"action": "stats"})
                assert audit.data["documents_by_tier"]["playbook"] >= 2
                pfs = await client.call_tool("get_pitfalls", {"symptom_or_topic": "diagonal movement", "limit": 3})
                assert len(pfs.data) >= 1

    asyncio.run(_run())
