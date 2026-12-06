from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from gamedevrag.config import load_settings
from gamedevrag.embedder import OnnxReranker
from gamedevrag.retrieval.engine import RetrievalEngine


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

    settings = load_settings(ROOT)
    model_dir = settings.models_dir / settings.reranker
    if not (model_dir / "onnx" / "model_int8.onnx").exists():
        print(f"Reranker model missing under {model_dir}")
        return 1

    cases = [
        json.loads(line)
        for line in (ROOT / "eval" / "benchmark.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    pb_cases = [c for c in cases if c["mode"] == "playbook"]

    engine = RetrievalEngine(settings, read_only=True)
    reranker = OnnxReranker(model_dir)
    try:
        base_h1 = base_h3 = rr_h1 = rr_h3 = 0
        base_ms = rr_ms = 0.0
        diffs: list[str] = []

        for c in pb_cases:
            t0 = time.perf_counter()
            res = engine.search_playbooks(c["query"], limit=10)
            base_ms += (time.perf_counter() - t0) * 1000.0
            hits = res["results"]
            docs = [h["doc_id"] for h in hits]
            if docs[:1] == [c["expect_doc"]]:
                base_h1 += 1
            if c["expect_doc"] in docs[:3]:
                base_h3 += 1

            t1 = time.perf_counter()
            scores = reranker.score_pairs(res["expanded_query"], [h["snippet"] for h in hits])
            reranked = [h for _s, h in sorted(zip(scores, hits), key=lambda p: p[0], reverse=True)]
            rr_ms += (time.perf_counter() - t1) * 1000.0
            rr_docs = [h["doc_id"] for h in reranked]
            if rr_docs[:1] == [c["expect_doc"]]:
                rr_h1 += 1
            if c["expect_doc"] in rr_docs[:3]:
                rr_h3 += 1
            if docs and rr_docs and docs[0] != rr_docs[0]:
                diffs.append(f"{c['id']}: {docs[0]} -> {rr_docs[0]} (expect={c['expect_doc']})")

        n = len(pb_cases)
        print(f"Playbook A/B (n={n}):")
        print(f"  Baseline RRF:          hit@1={base_h1}/{n} ({base_h1/n:.0%}), hit@3={base_h3}/{n} ({base_h3/n:.0%}), avg={base_ms/n:.1f}ms")
        print(f"  + bge-reranker-base:   hit@1={rr_h1}/{n} ({rr_h1/n:.0%}), hit@3={rr_h3}/{n} ({rr_h3/n:.0%}), rerank_extra={rr_ms/n:.1f}ms")
        for d in diffs:
            print("  changed:", d)
    finally:
        engine.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
