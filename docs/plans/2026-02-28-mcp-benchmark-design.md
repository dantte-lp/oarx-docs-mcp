# MCP Server Benchmark Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Benchmark oarx-docs MCP server measuring both search quality (IR metrics) and performance (latency/throughput) across all search configurations.

**Architecture:** Golden dataset with ~80 hand-crafted queries mapping to expected document IDs. Benchmark script calls retriever functions directly (not MCP protocol) to isolate search quality from transport overhead. Measures 6 configurations (3 search_mode × 2 rerank) + lookup_class. Outputs JSON results + markdown report.

**Tech Stack:** pytest fixtures for golden dataset, numpy for metrics, psutil for memory, existing ChromaDB + BM25 index.

---

### Task 1: Create golden dataset JSON

**Files:**
- Create: `benchmarks/golden_dataset.json`

**Step 1: Create golden dataset with ~80 queries across 5 categories**

The dataset is a JSON array of objects:
```json
[
  {
    "id": "exact-001",
    "category": "exact_class",
    "query": "AcDbLine",
    "tool": "search_docs",
    "expected_titles": ["AcDbLine"],
    "expected_ids_prefix": ["arxref:AcDbLine"],
    "guide_filter": null,
    "notes": "Basic class lookup - should be top result"
  },
  {
    "id": "exact-002",
    "category": "exact_class",
    "query": "AcDbCircle",
    "tool": "search_docs",
    "expected_titles": ["AcDbCircle"],
    "expected_ids_prefix": ["arxref:AcDbCircle"],
    "guide_filter": null,
    "notes": "Basic class lookup"
  }
]
```

Categories (target ~80 total):
- `exact_class` (~20): Known ObjectARX class names → expect exact title match
- `conceptual` (~20): Natural language questions → expect relevant guide chunks
- `autolisp` (~15): AutoLISP function/concept queries → expect AutoLISP guide results
- `dotnet` (~15): .NET managed API queries → expect arxmgd results
- `cross_guide` (~10): Queries that span multiple guides → expect results from 2+ guides

Each query has:
- `expected_titles`: list of title substrings that MUST appear in results (for relevance)
- `expected_ids_prefix`: list of doc_id prefixes (e.g. "arxref:AcDbLine") for ground truth matching
- `guide_filter`: optional, for testing filtered search
- `tool`: "search_docs" or "lookup_class"

To build this, query the actual ChromaDB to verify expected docs exist:
```python
# Helper to check what's in the index:
import chromadb
from oarx_docs_mcp.indexer import BGEM3EmbeddingFunction
client = chromadb.PersistentClient(path="data/chromadb")
col = client.get_collection("oarx_docs", embedding_function=BGEM3EmbeddingFunction())
# Check a title:
col.get(where={"title": {"$contains": "AcDbLine"}}, limit=5, include=["metadatas"])
```

**Step 2: Validate golden dataset — run quick script to confirm all expected_ids_prefix match real docs**

Run: `cd C:/Users/user/projects/oarx-docs-mcp && uv run python -c "import json; ...validate..."`

**Step 3: Commit**

```bash
git add benchmarks/golden_dataset.json
git commit -m "bench: add golden dataset for MCP search quality benchmark"
```

---

### Task 2: Write benchmark script — IR metrics calculation

**Files:**
- Create: `benchmarks/mcp_benchmark.py`

**Step 1: Write IR metric functions**

```python
"""Benchmark oarx-docs MCP server: search quality + performance."""
from __future__ import annotations

import argparse
import json
import math
import statistics
import time
from pathlib import Path
from typing import Any

import chromadb

from oarx_docs_mcp.config import Settings
from oarx_docs_mcp.indexer import BGEM3EmbeddingFunction
from oarx_docs_mcp.retriever import (
    bm25_search,
    dense_search,
    load_bm25,
    reciprocal_rank_fusion,
    rerank as rerank_docs,
)


GOLDEN_DATASET = Path(__file__).parent / "golden_dataset.json"
RESULTS_FILE = Path(__file__).parent / "mcp_results.json"
REPORT_FILE = Path(__file__).parent / "mcp_report.md"


# --- IR Metrics ---

def precision_at_k(retrieved_ids: list[str], relevant_prefixes: list[str], k: int) -> float:
    """Fraction of top-k results that match any relevant prefix."""
    top_k = retrieved_ids[:k]
    hits = sum(1 for rid in top_k if _matches_any(rid, relevant_prefixes))
    return hits / k if k > 0 else 0.0


def recall_at_k(retrieved_ids: list[str], relevant_prefixes: list[str], k: int) -> float:
    """Fraction of relevant docs found in top-k."""
    if not relevant_prefixes:
        return 0.0
    top_k = retrieved_ids[:k]
    found = sum(1 for prefix in relevant_prefixes if any(rid.startswith(prefix) for rid in top_k))
    return found / len(relevant_prefixes)


def mrr(retrieved_ids: list[str], relevant_prefixes: list[str]) -> float:
    """Mean Reciprocal Rank — 1/position of first relevant result."""
    for i, rid in enumerate(retrieved_ids):
        if _matches_any(rid, relevant_prefixes):
            return 1.0 / (i + 1)
    return 0.0


def ndcg_at_k(retrieved_ids: list[str], relevant_prefixes: list[str], k: int) -> float:
    """Normalized Discounted Cumulative Gain at k."""
    top_k = retrieved_ids[:k]
    dcg = sum(
        (1.0 if _matches_any(rid, relevant_prefixes) else 0.0) / math.log2(i + 2)
        for i, rid in enumerate(top_k)
    )
    # Ideal: all relevant docs at top
    ideal_hits = min(len(relevant_prefixes), k)
    idcg = sum(1.0 / math.log2(i + 2) for i in range(ideal_hits))
    return dcg / idcg if idcg > 0 else 0.0


def _matches_any(doc_id: str, prefixes: list[str]) -> bool:
    return any(doc_id.startswith(p) for p in prefixes)
```

**Step 2: Verify metrics with a quick unit test**

Run: `cd C:/Users/user/projects/oarx-docs-mcp && uv run python -c "
from benchmarks.mcp_benchmark import precision_at_k, recall_at_k, mrr, ndcg_at_k
ids = ['arxref:AcDbLine:0', 'arxref:AcDbCircle:0', 'arxdev:entities:3']
rel = ['arxref:AcDbLine']
assert precision_at_k(ids, rel, 1) == 1.0
assert precision_at_k(ids, rel, 3) == 1/3
assert recall_at_k(ids, rel, 1) == 1.0
assert mrr(ids, rel) == 1.0
print('OK')
"`

---

### Task 3: Write benchmark script — search execution engine

**Files:**
- Modify: `benchmarks/mcp_benchmark.py`

**Step 1: Add search runner that calls retriever functions directly**

```python
# --- Search Engine ---

def run_search(
    query: str,
    collection: chromadb.Collection,
    settings: Settings,
    search_mode: str = "hybrid",
    do_rerank: bool = True,
    guide: str | None = None,
    limit: int = 10,
) -> tuple[list[tuple[str, float]], float]:
    """Run a search query, return (results, elapsed_seconds).

    Results are list of (doc_id, score) tuples.
    """
    t0 = time.perf_counter()

    fetch_k = max(limit * 5, 50) if do_rerank else max(limit, 50)
    where = {"guide": guide} if guide else None

    if search_mode == "dense":
        ranked = dense_search(query, collection, top_k=fetch_k, where=where)
    elif search_mode == "sparse":
        bm25, bm25_ids = load_bm25(settings.bm25_path)
        ranked = bm25_search(query, bm25, bm25_ids, top_k=fetch_k)
        if guide:
            ranked = [(did, s) for did, s in ranked if did.startswith(guide + ":")]
    else:  # hybrid
        dense_results = dense_search(query, collection, top_k=fetch_k, where=where)
        bm25, bm25_ids = load_bm25(settings.bm25_path)
        sparse_results = bm25_search(query, bm25, bm25_ids, top_k=fetch_k)
        if guide:
            sparse_results = [(did, s) for did, s in sparse_results if did.startswith(guide + ":")]
        ranked = reciprocal_rank_fusion(dense_results, sparse_results)

    if do_rerank:
        ordered_ids = [did for did, _ in ranked[:fetch_k]]
        if ordered_ids:
            results = collection.get(ids=ordered_ids, include=["documents"])
            docs = results["documents"] or []
            id_to_doc = dict(zip(results["ids"], docs))
            ordered_docs = [id_to_doc.get(did, "") for did in ordered_ids]
            ranked = rerank_docs(query, ordered_ids, ordered_docs, top_k=limit)

    ranked = ranked[:limit]
    elapsed = time.perf_counter() - t0
    return ranked, elapsed


def run_lookup(
    class_name: str,
    collection: chromadb.Collection,
    guide: str | None = None,
    limit: int = 50,
) -> tuple[list[str], float]:
    """Run lookup_class logic, return (doc_ids, elapsed_seconds)."""
    t0 = time.perf_counter()

    where: dict[str, Any] = {"title": {"$contains": class_name}}
    if guide:
        where = {"$and": [where, {"guide": guide}]}

    results = collection.get(where=where, limit=limit, include=["metadatas"])
    doc_ids = results["ids"]

    elapsed = time.perf_counter() - t0
    return doc_ids, elapsed
```

---

### Task 4: Write benchmark script — main benchmark loop + reporting

**Files:**
- Modify: `benchmarks/mcp_benchmark.py`

**Step 1: Add main benchmark runner**

```python
# --- Benchmark Runner ---

SEARCH_CONFIGS = [
    {"search_mode": "dense", "rerank": False},
    {"search_mode": "dense", "rerank": True},
    {"search_mode": "sparse", "rerank": False},
    {"search_mode": "sparse", "rerank": True},
    {"search_mode": "hybrid", "rerank": False},
    {"search_mode": "hybrid", "rerank": True},
]


def load_golden_dataset(path: Path = GOLDEN_DATASET) -> list[dict[str, Any]]:
    with open(path) as f:
        return json.load(f)


def benchmark_quality(
    dataset: list[dict[str, Any]],
    collection: chromadb.Collection,
    settings: Settings,
) -> dict[str, Any]:
    """Run all queries × all configs, compute IR metrics."""
    results: dict[str, Any] = {}

    for config in SEARCH_CONFIGS:
        config_name = f"{config['search_mode']}_rerank={config['rerank']}"
        print(f"\n=== {config_name} ===")

        search_queries = [q for q in dataset if q["tool"] == "search_docs"]

        all_p1, all_p3, all_p5, all_p10 = [], [], [], []
        all_r1, all_r5, all_r10 = [], [], []
        all_mrr, all_ndcg = [], []
        latencies: list[float] = []

        for q in search_queries:
            ranked, elapsed = run_search(
                q["query"], collection, settings,
                search_mode=config["search_mode"],
                do_rerank=config["rerank"],
                guide=q.get("guide_filter"),
            )
            latencies.append(elapsed * 1000)  # ms

            ids = [did for did, _ in ranked]
            rel = q["expected_ids_prefix"]

            all_p1.append(precision_at_k(ids, rel, 1))
            all_p3.append(precision_at_k(ids, rel, 3))
            all_p5.append(precision_at_k(ids, rel, 5))
            all_p10.append(precision_at_k(ids, rel, 10))
            all_r1.append(recall_at_k(ids, rel, 1))
            all_r5.append(recall_at_k(ids, rel, 5))
            all_r10.append(recall_at_k(ids, rel, 10))
            all_mrr.append(mrr(ids, rel))
            all_ndcg.append(ndcg_at_k(ids, rel, 10))

        results[config_name] = {
            "config": config,
            "n_queries": len(search_queries),
            "quality": {
                "P@1": round(statistics.mean(all_p1), 4),
                "P@3": round(statistics.mean(all_p3), 4),
                "P@5": round(statistics.mean(all_p5), 4),
                "P@10": round(statistics.mean(all_p10), 4),
                "R@1": round(statistics.mean(all_r1), 4),
                "R@5": round(statistics.mean(all_r5), 4),
                "R@10": round(statistics.mean(all_r10), 4),
                "MRR": round(statistics.mean(all_mrr), 4),
                "NDCG@10": round(statistics.mean(all_ndcg), 4),
            },
            "latency": {
                "p50_ms": round(statistics.median(latencies), 2),
                "p95_ms": round(sorted(latencies)[int(len(latencies) * 0.95)], 2) if latencies else 0,
                "p99_ms": round(sorted(latencies)[int(len(latencies) * 0.99)], 2) if latencies else 0,
                "mean_ms": round(statistics.mean(latencies), 2),
            },
        }

        qm = results[config_name]["quality"]
        print(f"  P@1={qm['P@1']:.3f}  MRR={qm['MRR']:.3f}  NDCG@10={qm['NDCG@10']:.3f}  "
              f"p50={results[config_name]['latency']['p50_ms']:.1f}ms")

    return results


def benchmark_lookup(
    dataset: list[dict[str, Any]],
    collection: chromadb.Collection,
) -> dict[str, Any]:
    """Benchmark lookup_class accuracy and latency."""
    lookup_queries = [q for q in dataset if q["tool"] == "lookup_class"]
    if not lookup_queries:
        return {}

    print(f"\n=== lookup_class ({len(lookup_queries)} queries) ===")
    hits, latencies = 0, []

    for q in lookup_queries:
        ids, elapsed = run_lookup(q["query"], collection, q.get("guide_filter"))
        latencies.append(elapsed * 1000)
        if any(_matches_any(did, q["expected_ids_prefix"]) for did in ids):
            hits += 1

    result = {
        "n_queries": len(lookup_queries),
        "accuracy": round(hits / len(lookup_queries), 4),
        "latency": {
            "p50_ms": round(statistics.median(latencies), 2),
            "mean_ms": round(statistics.mean(latencies), 2),
        },
    }
    print(f"  accuracy={result['accuracy']:.3f}  p50={result['latency']['p50_ms']:.1f}ms")
    return result
```

**Step 2: Add cold start measurement + memory tracking**

```python
def measure_cold_start(settings: Settings) -> float:
    """Measure first-query latency including model loading."""
    import importlib
    # Force reimport to clear cached models
    import oarx_docs_mcp.retriever as ret_mod
    ret_mod._bm25 = None
    ret_mod._bm25_doc_ids = None

    client = chromadb.PersistentClient(path=str(settings.chromadb_dir))
    col = client.get_collection("oarx_docs", embedding_function=BGEM3EmbeddingFunction())

    t0 = time.perf_counter()
    run_search("AcDbLine", col, settings, search_mode="hybrid", do_rerank=True)
    return time.perf_counter() - t0


def get_memory_mb() -> float:
    """Get current process RSS in MB."""
    try:
        import psutil
        return psutil.Process().memory_info().rss / 1024 / 1024
    except ImportError:
        return 0.0
```

**Step 3: Add markdown report generator + CLI**

```python
def generate_report(
    search_results: dict[str, Any],
    lookup_result: dict[str, Any],
    cold_start_s: float,
    mem_before_mb: float,
    mem_after_mb: float,
) -> str:
    """Generate markdown benchmark report."""
    lines = ["# MCP Benchmark Report\n"]
    lines.append(f"**Date:** {time.strftime('%Y-%m-%d %H:%M')}\n")
    lines.append(f"**Cold start:** {cold_start_s:.1f}s\n")
    lines.append(f"**Memory:** {mem_before_mb:.0f}MB → {mem_after_mb:.0f}MB "
                 f"(+{mem_after_mb - mem_before_mb:.0f}MB)\n")

    # Quality table
    lines.append("\n## Search Quality\n")
    lines.append("| Config | P@1 | P@3 | P@5 | MRR | R@5 | R@10 | NDCG@10 |")
    lines.append("|--------|-----|-----|-----|-----|-----|------|---------|")
    for name, data in search_results.items():
        q = data["quality"]
        lines.append(f"| {name} | {q['P@1']:.3f} | {q['P@3']:.3f} | {q['P@5']:.3f} | "
                     f"{q['MRR']:.3f} | {q['R@5']:.3f} | {q['R@10']:.3f} | {q['NDCG@10']:.3f} |")

    # Latency table
    lines.append("\n## Search Latency\n")
    lines.append("| Config | p50 (ms) | p95 (ms) | p99 (ms) | mean (ms) |")
    lines.append("|--------|----------|----------|----------|-----------|")
    for name, data in search_results.items():
        lt = data["latency"]
        lines.append(f"| {name} | {lt['p50_ms']:.1f} | {lt['p95_ms']:.1f} | "
                     f"{lt['p99_ms']:.1f} | {lt['mean_ms']:.1f} |")

    # Lookup
    if lookup_result:
        lines.append("\n## lookup_class\n")
        lines.append(f"- **Accuracy:** {lookup_result['accuracy']:.1%}")
        lines.append(f"- **Latency p50:** {lookup_result['latency']['p50_ms']:.1f}ms")

    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark oarx-docs MCP server")
    parser.add_argument("--data-dir", default="C:/Users/user/projects/oarx-docs-mcp/data")
    parser.add_argument("--golden", default=str(GOLDEN_DATASET))
    parser.add_argument("--skip-cold-start", action="store_true")
    args = parser.parse_args()

    import os
    os.environ["OARX_DATA_DIR"] = args.data_dir
    settings = Settings()

    mem_before = get_memory_mb()

    # Cold start
    cold_start_s = 0.0
    if not args.skip_cold_start:
        print("Measuring cold start...")
        cold_start_s = measure_cold_start(settings)
        print(f"Cold start: {cold_start_s:.1f}s")

    # Init
    client = chromadb.PersistentClient(path=str(settings.chromadb_dir))
    collection = client.get_collection("oarx_docs", embedding_function=BGEM3EmbeddingFunction())
    dataset = load_golden_dataset(Path(args.golden))

    print(f"Loaded {len(dataset)} golden queries")

    # Run benchmarks
    search_results = benchmark_quality(dataset, collection, settings)
    lookup_result = benchmark_lookup(dataset, collection)

    mem_after = get_memory_mb()

    # Save results
    all_results = {
        "search": search_results,
        "lookup": lookup_result,
        "cold_start_s": round(cold_start_s, 2),
        "memory_before_mb": round(mem_before, 1),
        "memory_after_mb": round(mem_after, 1),
    }

    RESULTS_FILE.write_text(json.dumps(all_results, indent=2))
    print(f"\nResults saved to {RESULTS_FILE}")

    report = generate_report(search_results, lookup_result, cold_start_s, mem_before, mem_after)
    REPORT_FILE.write_text(report)
    print(f"Report saved to {REPORT_FILE}")
    print("\n" + report)


if __name__ == "__main__":
    main()
```

**Step 4: Commit**

```bash
git add benchmarks/mcp_benchmark.py
git commit -m "bench: add MCP search quality + performance benchmark"
```

---

### Task 5: Run benchmark and validate results

**Step 1: Run the benchmark**

```bash
cd C:/Users/user/projects/oarx-docs-mcp
uv run python benchmarks/mcp_benchmark.py
```

Expected: ~80 queries × 6 configs = ~480 search runs. With reranking ~2-5s each, without ~50ms each. Total ~15-20 minutes.

**Step 2: Review report, fix any issues**

Check `benchmarks/mcp_report.md` for reasonable metrics:
- P@1 for exact_class queries should be >0.8
- MRR should be >0.7 for hybrid+rerank
- Latency without rerank should be <100ms

**Step 3: Commit results**

```bash
git add benchmarks/mcp_results.json benchmarks/mcp_report.md
git commit -m "bench: add MCP benchmark results"
```
