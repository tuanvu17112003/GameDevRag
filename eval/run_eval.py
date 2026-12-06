from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from gamedevrag.config import load_settings
from gamedevrag.retrieval.engine import RetrievalEngine


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

    cases = [
        json.loads(line)
        for line in (ROOT / "eval" / "benchmark.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

    settings = load_settings(ROOT)
    engine = RetrievalEngine(settings, read_only=True)
    try:
        stats = engine.audit("stats")
        print(f"Index stats: docs={stats['documents_total']}, chunks={stats['chunks_total']}, vectors={stats['vector_rows']}, pitfalls={stats['pitfalls_total']}")
        print(f"Tiers: {stats['documents_by_tier']} | Status: {stats['documents_by_status']}")

        groups: dict[str, dict[str, float]] = {}
        failures: list[str] = []

        for c in cases:
            mode = c["mode"]
            g = groups.setdefault(mode, {"n": 0, "h1": 0, "h3": 0, "h5": 0, "mrr": 0.0, "ms": 0.0})
            g["n"] += 1
            t0 = time.perf_counter()

            rank = 0
            if mode == "playbook":
                res = engine.search_playbooks(c["query"], limit=5)
                hits = res["results"]
                # Strict tier isolation check
                assert all(h["tier"] == "playbook" for h in hits), f"Tier leakage on {c['id']}"
                for idx, h in enumerate(hits, 1):
                    if h["doc_id"] == c["expect_doc"]:
                        rank = idx
                        break
            elif mode == "unity_api":
                hits = engine.lookup_unity_api(
                    c["query"],
                    version="6000.3",
                    kind=c.get("kind"),
                    product=c.get("product"),
                    limit=5,
                )
                needle = c["expect_url_contains"].lower()
                for idx, h in enumerate(hits, 1):
                    if needle in h["url"].lower():
                        rank = idx
                        break
            elif mode == "pitfall":
                hits = engine.search_pitfalls(c["query"], limit=5)
                needle = c["expect_contains"].lower()
                for idx, h in enumerate(hits, 1):
                    blob = f"{h['symptom']} {h['root_cause']} {h['fix']}".lower()
                    if needle in blob:
                        rank = idx
                        break
            elif mode == "evidence":
                res = engine.search_evidence(c["query"], limit=5)
                hits = res["results"]
                needle = c["expect_contains"].lower()
                for idx, h in enumerate(hits, 1):
                    blob = f"{h['title']} {h['snippet']} {h['source_url']}".lower()
                    if needle in blob:
                        rank = idx
                        break

            g["ms"] += (time.perf_counter() - t0) * 1000.0
            if rank == 1:
                g["h1"] += 1
            if 1 <= rank <= 3:
                g["h3"] += 1
            if 1 <= rank <= 5:
                g["h5"] += 1
            if rank > 0:
                g["mrr"] += 1.0 / rank
            else:
                failures.append(f"{c['id']} ({mode}): {c['query']}")

        print("\n=== Benchmark Results ===")
        for mode, g in groups.items():
            n = int(g["n"])
            print(
                f"  {mode:10s} | n={n:2d} | hit@1={int(g['h1'])}/{n} ({g['h1']/n:.0%}) "
                f"| hit@3={int(g['h3'])}/{n} ({g['h3']/n:.0%}) "
                f"| hit@5={int(g['h5'])}/{n} ({g['h5']/n:.0%}) "
                f"| MRR={g['mrr']/n:.3f} | avg={g['ms']/n:.1f}ms"
            )
        if failures:
            print("\nMisses:")
            for f in failures:
                print("  -", f)
        return 0
    finally:
        engine.close()


if __name__ == "__main__":
    raise SystemExit(main())
