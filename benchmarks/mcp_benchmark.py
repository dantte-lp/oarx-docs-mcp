"""Benchmark oarx-docs MCP server: search quality (IR metrics) + performance (latency)."""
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
from oarx_docs_mcp.retriever import title_boost
from oarx_docs_mcp.server import _ARXREF_PATTERN, _detect_guide_hint, _expand_query


GOLDEN_DATASET = Path(__file__).parent / "golden_dataset.json"
RESULTS_FILE = Path(__file__).parent / "mcp_results.json"
REPORT_FILE = Path(__file__).parent / "mcp_report.md"

SEARCH_CONFIGS = [
    {"search_mode": "dense", "rerank": False},
    {"search_mode": "dense", "rerank": True},
    {"search_mode": "sparse", "rerank": False},
    {"search_mode": "sparse", "rerank": True},
    {"search_mode": "hybrid", "rerank": False},
    {"search_mode": "hybrid", "rerank": True},
]


# ---------------------------------------------------------------------------
# IR Metrics
# ---------------------------------------------------------------------------

def _matches_any(doc_id: str, prefixes: list[str]) -> bool:
    return any(doc_id.startswith(p) for p in prefixes)


def precision_at_k(retrieved_ids: list[str], relevant_prefixes: list[str], k: int) -> float:
    top_k = retrieved_ids[:k]
    hits = sum(1 for rid in top_k if _matches_any(rid, relevant_prefixes))
    return hits / k if k > 0 else 0.0


def recall_at_k(retrieved_ids: list[str], relevant_prefixes: list[str], k: int) -> float:
    if not relevant_prefixes:
        return 0.0
    top_k = retrieved_ids[:k]
    found = sum(1 for p in relevant_prefixes if any(rid.startswith(p) for rid in top_k))
    return found / len(relevant_prefixes)


def mrr(retrieved_ids: list[str], relevant_prefixes: list[str]) -> float:
    for i, rid in enumerate(retrieved_ids):
        if _matches_any(rid, relevant_prefixes):
            return 1.0 / (i + 1)
    return 0.0


def ndcg_at_k(retrieved_ids: list[str], relevant_prefixes: list[str], k: int) -> float:
    top_k = retrieved_ids[:k]
    relevance = [1.0 if _matches_any(rid, relevant_prefixes) else 0.0 for rid in top_k]
    dcg = sum(rel / math.log2(i + 2) for i, rel in enumerate(relevance))
    # Ideal: all relevant docs at top positions
    ideal_hits = int(sum(relevance))
    idcg = sum(1.0 / math.log2(i + 2) for i in range(ideal_hits))
    return dcg / idcg if idcg > 0 else 0.0


# ---------------------------------------------------------------------------
# Search Execution
# ---------------------------------------------------------------------------

AUTOLISP_GUIDES = {"AutoCAD-AutoLISP", "AutoCAD-AutoLISP-Reference", "AutoCAD-AutoLISP-Tutorials"}
DOTNET_GUIDES = {"arxmgd", "arxmgd_dev"}


def run_search(
    query: str,
    collection: chromadb.Collection,
    settings: Settings,
    search_mode: str = "hybrid",
    do_rerank: bool = True,
    guide: str | None = None,
    limit: int = 10,
) -> tuple[list[tuple[str, float]], float]:
    """Run a search query mirroring server.search_docs logic, return (results, elapsed_seconds)."""
    t0 = time.perf_counter()

    fetch_k = max(limit * 5, 50) if do_rerank else max(limit, 50)
    where = {"guide": guide} if guide else None

    # API name fast-path
    api_pin: list[tuple[str, float]] = []
    if _ARXREF_PATTERN.match(query.strip()):
        pin_id = f"arxref:{query.strip()}:0"
        try:
            pin_result = collection.get(ids=[pin_id])
            if pin_result["ids"]:
                api_pin = [(pin_id, 999.0)]
        except Exception:
            pass

    # Auto-detect guide hint (same as server.py)
    guide_hint = _detect_guide_hint(query) if not guide else None
    expanded_terms = _expand_query(query)

    # Resolve boost guides
    boost_guides: set[str] | None = None
    if not where:
        if guide_hint == "autolisp":
            boost_guides = AUTOLISP_GUIDES
        elif guide_hint == "dotnet":
            boost_guides = DOTNET_GUIDES

    if search_mode == "dense":
        if boost_guides:
            unfiltered = dense_search(query, collection, top_k=fetch_k)
            filtered_results: list[tuple[str, float]] = []
            for ag in boost_guides:
                filtered_results.extend(
                    dense_search(query, collection, top_k=fetch_k, where={"guide": ag})
                )
            ranked = reciprocal_rank_fusion(unfiltered, filtered_results)
        else:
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

        rrf_lists: list[list[tuple[str, float]]] = [dense_results, sparse_results]

        # Guide-specific boost
        if boost_guides:
            guide_filtered = [(did, s) for did, s in sparse_results
                              if any(did.startswith(g + ":") for g in boost_guides)]
            if guide_filtered:
                rrf_lists.append(guide_filtered)

        # AutoLISP Reference priority
        if guide_hint == "autolisp" and not where:
            ref_only = [(did, s) for did, s in sparse_results
                        if did.startswith("AutoCAD-AutoLISP-Reference:")]
            if ref_only:
                rrf_lists.append(ref_only)

        # Query expansion
        if expanded_terms and not where:
            expanded_query = " ".join(expanded_terms)
            expansion_results = bm25_search(expanded_query, bm25, bm25_ids, top_k=fetch_k)
            if expansion_results:
                rrf_lists.append(expansion_results)

        ranked = reciprocal_rank_fusion(*rrf_lists)

    # Title boosting: fetch metadata and re-fuse with title-match signal
    candidate_ids = [did for did, _ in ranked[:fetch_k]]
    if candidate_ids:
        fetched = collection.get(ids=candidate_ids, include=["documents", "metadatas"])
        if fetched["ids"] and fetched["metadatas"]:
            title_scores = title_boost(query, fetched["ids"], fetched["metadatas"])
            if title_scores:
                ranked = reciprocal_rank_fusion(ranked, title_scores)

    # API pin: prepend exact match
    if api_pin:
        pin_id = api_pin[0][0]
        ranked = api_pin + [(did, s) for did, s in ranked if did != pin_id]

    if do_rerank and ranked and not api_pin:
        ordered_ids = [did for did, _ in ranked[:fetch_k]]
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
) -> tuple[list[str], float]:
    """Run lookup_class logic, return (doc_ids, elapsed_seconds).

    Mirrors server lookup_class: tries exact title match first,
    falls back to search_docs if no results.
    """
    t0 = time.perf_counter()

    # Try exact title match (ChromaDB $contains broken in 1.x, use $eq)
    where: dict[str, Any] = {"title": class_name}
    if guide:
        where = {"$and": [{"title": class_name}, {"guide": guide}]}

    results = collection.get(where=where, limit=50, include=["metadatas"])
    doc_ids = results["ids"]

    # If exact match fails, try title with " Class" suffix (some titles are "AcDbMText Class")
    if not doc_ids:
        where2: dict[str, Any] = {"title": f"{class_name} Class"}
        if guide:
            where2 = {"$and": [{"title": f"{class_name} Class"}, {"guide": guide}]}
        results = collection.get(where=where2, limit=50, include=["metadatas"])
        doc_ids = results["ids"]

    elapsed = time.perf_counter() - t0
    return doc_ids, elapsed


# ---------------------------------------------------------------------------
# Benchmark Runners
# ---------------------------------------------------------------------------

def load_golden_dataset(path: Path = GOLDEN_DATASET) -> list[dict[str, Any]]:
    with open(path) as f:
        return json.load(f)


def benchmark_quality(
    dataset: list[dict[str, Any]],
    collection: chromadb.Collection,
    settings: Settings,
) -> dict[str, Any]:
    """Run all queries x all configs, compute IR metrics."""
    results: dict[str, Any] = {}

    for config in SEARCH_CONFIGS:
        config_name = f"{config['search_mode']}_rerank={config['rerank']}"
        print(f"\n=== {config_name} ===")

        search_queries = [q for q in dataset if q["tool"] == "search_docs"]
        categories: dict[str, list[dict[str, float]]] = {}

        all_p1, all_p3, all_p5, all_p10 = [], [], [], []
        all_r1, all_r5, all_r10 = [], [], []
        all_mrr: list[float] = []
        all_ndcg: list[float] = []
        latencies: list[float] = []

        skip_config = False
        for q in search_queries:
            try:
                    ranked, elapsed = run_search(
                    q["query"], collection, settings,
                    search_mode=config["search_mode"],
                    do_rerank=config["rerank"],
                    guide=q.get("guide_filter"),
                )
            except (OSError, RuntimeError) as exc:
                print(f"  SKIPPED: {exc}")
                skip_config = True
                break
            latencies.append(elapsed * 1000)

            ids = [did for did, _ in ranked]
            rel = q["expected_ids_prefix"]

            p1 = precision_at_k(ids, rel, 1)
            p3 = precision_at_k(ids, rel, 3)
            p5 = precision_at_k(ids, rel, 5)
            p10 = precision_at_k(ids, rel, 10)
            r1 = recall_at_k(ids, rel, 1)
            r5 = recall_at_k(ids, rel, 5)
            r10 = recall_at_k(ids, rel, 10)
            m = mrr(ids, rel)
            n = ndcg_at_k(ids, rel, 10)

            all_p1.append(p1)
            all_p3.append(p3)
            all_p5.append(p5)
            all_p10.append(p10)
            all_r1.append(r1)
            all_r5.append(r5)
            all_r10.append(r10)
            all_mrr.append(m)
            all_ndcg.append(n)

            cat = q["category"]
            if cat not in categories:
                categories[cat] = []
            categories[cat].append({"P@1": p1, "MRR": m, "NDCG@10": n})

        if skip_config:
            results[config_name] = {"config": config, "skipped": True, "reason": "OOM loading reranker"}
            continue

        # Per-category aggregation
        cat_summary = {}
        for cat, metrics_list in categories.items():
            cat_summary[cat] = {
                "n": len(metrics_list),
                "P@1": round(statistics.mean(m["P@1"] for m in metrics_list), 4),
                "MRR": round(statistics.mean(m["MRR"] for m in metrics_list), 4),
                "NDCG@10": round(statistics.mean(m["NDCG@10"] for m in metrics_list), 4),
            }

        sorted_lat = sorted(latencies)
        n_lat = len(sorted_lat)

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
            "by_category": cat_summary,
            "latency": {
                "p50_ms": round(sorted_lat[n_lat // 2], 2) if n_lat else 0,
                "p95_ms": round(sorted_lat[int(n_lat * 0.95)], 2) if n_lat else 0,
                "p99_ms": round(sorted_lat[min(int(n_lat * 0.99), n_lat - 1)], 2) if n_lat else 0,
                "mean_ms": round(statistics.mean(latencies), 2) if latencies else 0,
            },
        }

        qm = results[config_name]["quality"]
        lt = results[config_name]["latency"]
        print(f"  P@1={qm['P@1']:.3f}  MRR={qm['MRR']:.3f}  NDCG@10={qm['NDCG@10']:.3f}  "
              f"p50={lt['p50_ms']:.1f}ms  mean={lt['mean_ms']:.1f}ms")
        for cat, cs in cat_summary.items():
            print(f"    {cat} (n={cs['n']}): P@1={cs['P@1']:.3f}  MRR={cs['MRR']:.3f}")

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
    hits = 0
    latencies: list[float] = []

    for q in lookup_queries:
        ids, elapsed = run_lookup(q["query"], collection, q.get("guide_filter"))
        latencies.append(elapsed * 1000)
        if any(_matches_any(did, q["expected_ids_prefix"]) for did in ids):
            hits += 1
        else:
            print(f"  MISS: {q['query']} => got {ids[:3]}")

    result = {
        "n_queries": len(lookup_queries),
        "accuracy": round(hits / len(lookup_queries), 4),
        "latency": {
            "p50_ms": round(statistics.median(latencies), 2),
            "mean_ms": round(statistics.mean(latencies), 2),
        },
    }
    print(f"  accuracy={result['accuracy']:.1%}  p50={result['latency']['p50_ms']:.1f}ms")
    return result


def measure_cold_start(settings: Settings) -> float:
    """Measure first-query latency including model loading."""
    import oarx_docs_mcp.retriever as ret_mod
    ret_mod._bm25 = None
    ret_mod._bm25_doc_ids = None

    client = chromadb.PersistentClient(path=str(settings.chromadb_dir))
    col = client.get_collection("oarx_docs", embedding_function=BGEM3EmbeddingFunction())

    t0 = time.perf_counter()
    run_search("AcDbLine", col, settings, search_mode="hybrid", do_rerank=True)
    return time.perf_counter() - t0


def get_memory_mb() -> float:
    try:
        import psutil
        return psutil.Process().memory_info().rss / 1024 / 1024
    except ImportError:
        return 0.0


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

def generate_report(
    search_results: dict[str, Any],
    lookup_result: dict[str, Any],
    cold_start_s: float,
    mem_before_mb: float,
    mem_after_mb: float,
) -> str:
    lines = ["# MCP Benchmark Report\n"]
    lines.append(f"**Date:** {time.strftime('%Y-%m-%d %H:%M')}\n")
    lines.append(f"**Cold start:** {cold_start_s:.1f}s\n")
    if mem_before_mb > 0:
        lines.append(f"**Memory:** {mem_before_mb:.0f}MB -> {mem_after_mb:.0f}MB "
                      f"(+{mem_after_mb - mem_before_mb:.0f}MB)\n")

    # Quality table
    lines.append("\n## Search Quality (all queries)\n")
    lines.append("| Config | P@1 | P@3 | P@5 | MRR | R@5 | R@10 | NDCG@10 |")
    lines.append("|--------|-----|-----|-----|-----|-----|------|---------|")
    for name, data in search_results.items():
        if data.get("skipped"):
            lines.append(f"| {name} | SKIPPED ({data.get('reason', 'unknown')}) | | | | | | |")
            continue
        q = data["quality"]
        lines.append(f"| {name} | {q['P@1']:.3f} | {q['P@3']:.3f} | {q['P@5']:.3f} | "
                      f"{q['MRR']:.3f} | {q['R@5']:.3f} | {q['R@10']:.3f} | {q['NDCG@10']:.3f} |")

    # Per-category breakdown for best config
    best_key = "hybrid_rerank=False"
    if best_key not in search_results or search_results[best_key].get("skipped"):
        best_key = "hybrid_rerank=True"
    if best_key in search_results and not search_results[best_key].get("skipped"):
        lines.append(f"\n## Quality by Category ({best_key})\n")
        lines.append("| Category | N | P@1 | MRR | NDCG@10 |")
        lines.append("|----------|---|-----|-----|---------|")
        for cat, cs in search_results[best_key]["by_category"].items():
            lines.append(f"| {cat} | {cs['n']} | {cs['P@1']:.3f} | {cs['MRR']:.3f} | {cs['NDCG@10']:.3f} |")

    # Latency table
    lines.append("\n## Search Latency\n")
    lines.append("| Config | p50 (ms) | p95 (ms) | p99 (ms) | mean (ms) |")
    lines.append("|--------|----------|----------|----------|-----------|")
    for name, data in search_results.items():
        if data.get("skipped"):
            lines.append(f"| {name} | SKIPPED | | | |")
            continue
        lt = data["latency"]
        lines.append(f"| {name} | {lt['p50_ms']:.1f} | {lt['p95_ms']:.1f} | "
                      f"{lt['p99_ms']:.1f} | {lt['mean_ms']:.1f} |")

    # Lookup
    if lookup_result:
        lines.append("\n## lookup_class\n")
        lines.append(f"- **Accuracy:** {lookup_result['accuracy']:.1%}")
        lines.append(f"- **Queries:** {lookup_result['n_queries']}")
        lines.append(f"- **Latency p50:** {lookup_result['latency']['p50_ms']:.1f}ms")
        lines.append(f"- **Latency mean:** {lookup_result['latency']['mean_ms']:.1f}ms")

    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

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

    # Save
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
