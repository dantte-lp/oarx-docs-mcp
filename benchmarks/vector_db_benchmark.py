"""Vector DB benchmark: ChromaDB vs LanceDB vs Milvus vs Weaviate.

Usage:
    uv run --extra benchmark python benchmarks/vector_db_benchmark.py [--dbs chromadb,lancedb,milvus,weaviate] [--sample 10000]

Loads embeddings from existing ChromaDB, then benchmarks each DB:
1. Index N documents with 1024-dim vectors
2. Run 100 queries, measure latency percentiles
3. Report memory and disk usage

Milvus and Weaviate run via Podman containers (auto-started/stopped).
"""

from __future__ import annotations

import argparse
import json
import shutil
import statistics
import subprocess
import time
from pathlib import Path
from typing import Any

import chromadb
import numpy as np

PODMAN = "C:/Users/user/AppData/Local/Programs/podman/podman.exe"


BENCHMARK_DIR = Path("benchmarks/data")
RESULTS_FILE = Path("benchmarks/results.json")


def load_sample_data(
    chromadb_dir: str,
    sample_size: int,
) -> tuple[list[str], list[list[float]], list[str]]:
    """Load document IDs, embeddings, and texts from existing ChromaDB."""
    from oarx_docs_mcp.indexer import BGEM3EmbeddingFunction

    client = chromadb.PersistentClient(path=chromadb_dir)
    ef = BGEM3EmbeddingFunction()
    col = client.get_collection("oarx_docs", embedding_function=ef)  # type: ignore[arg-type]

    total = col.count()
    limit = min(sample_size, total) if sample_size > 0 else total
    print(f"Loading {limit}/{total} documents from ChromaDB...")

    data = col.get(limit=limit, include=["documents", "embeddings"])
    ids: list[str] = list(data["ids"])
    docs: list[str] = list(data["documents"]) if data["documents"] is not None else []
    embeddings: list[list[float]] = [e.tolist() if hasattr(e, "tolist") else list(e) for e in data["embeddings"]] if data["embeddings"] is not None else []

    return ids, embeddings, docs


def generate_queries(embeddings: list[list[float]], n: int = 100) -> list[list[float]]:
    """Pick N random embeddings as query vectors."""
    rng = np.random.default_rng(42)
    indices = rng.choice(len(embeddings), size=min(n, len(embeddings)), replace=False)
    return [embeddings[i] for i in indices]


def measure_latency(fn: Any, queries: list[list[float]], top_k: int = 10) -> dict[str, float]:
    """Measure query latency percentiles."""
    latencies: list[float] = []
    for q in queries:
        start = time.perf_counter()
        fn(q, top_k)
        latencies.append((time.perf_counter() - start) * 1000)  # ms

    latencies.sort()
    n = len(latencies)
    return {
        "p50_ms": round(latencies[n // 2], 2),
        "p95_ms": round(latencies[int(n * 0.95)], 2),
        "p99_ms": round(latencies[int(n * 0.99)], 2),
        "mean_ms": round(statistics.mean(latencies), 2),
        "qps": round(1000 / statistics.mean(latencies), 1),
    }


def dir_size_mb(path: Path) -> float:
    total = sum(f.stat().st_size for f in path.rglob("*") if f.is_file())
    return round(total / 1024 / 1024, 1)


# --- ChromaDB ---


def bench_chromadb(
    ids: list[str],
    embeddings: list[list[float]],
    docs: list[str],
    queries: list[list[float]],
) -> dict[str, Any]:
    db_dir = BENCHMARK_DIR / "bench_chromadb"
    if db_dir.exists():
        shutil.rmtree(db_dir)
    db_dir.mkdir(parents=True)

    client = chromadb.PersistentClient(path=str(db_dir))
    col = client.create_collection("bench", metadata={"hnsw:space": "cosine"})

    # Index
    start = time.perf_counter()
    batch = 500
    for i in range(0, len(ids), batch):
        col.add(
            ids=ids[i : i + batch],
            embeddings=embeddings[i : i + batch],
            documents=docs[i : i + batch],
        )
    index_time = time.perf_counter() - start

    # Query
    def query_fn(q: list[float], top_k: int) -> list[str]:
        result = col.query(query_embeddings=[q], n_results=top_k)
        return result["ids"][0]

    latency = measure_latency(query_fn, queries)

    return {
        "db": "ChromaDB",
        "index_time_s": round(index_time, 2),
        "disk_mb": dir_size_mb(db_dir),
        **latency,
    }


# --- LanceDB ---


def bench_lancedb(
    ids: list[str],
    embeddings: list[list[float]],
    docs: list[str],
    queries: list[list[float]],
) -> dict[str, Any]:
    import lancedb

    db_dir = BENCHMARK_DIR / "bench_lancedb"
    if db_dir.exists():
        shutil.rmtree(db_dir)

    db = lancedb.connect(str(db_dir))

    # Index
    start = time.perf_counter()
    data = [{"id": id_, "text": doc, "vector": emb} for id_, doc, emb in zip(ids, docs, embeddings)]
    table = db.create_table("bench", data)
    table.create_index(metric="cosine", num_partitions=4, num_sub_vectors=32)
    index_time = time.perf_counter() - start

    # Query
    def query_fn(q: list[float], top_k: int) -> list[str]:
        result = table.search(q).metric("cosine").limit(top_k).to_list()
        return [r["id"] for r in result]

    latency = measure_latency(query_fn, queries)

    return {
        "db": "LanceDB",
        "index_time_s": round(index_time, 2),
        "disk_mb": dir_size_mb(db_dir),
        **latency,
    }


# --- Milvus (Podman) ---

MILVUS_CONTAINER = "bench-milvus"
MILVUS_PORT = 19530


def _start_milvus() -> None:
    """Start Milvus Standalone via Podman."""
    # Stop if already running
    subprocess.run([PODMAN, "rm", "-f", MILVUS_CONTAINER], capture_output=True)
    subprocess.run(
        [
            PODMAN, "run", "-d",
            "--name", MILVUS_CONTAINER,
            "-p", f"{MILVUS_PORT}:19530",
            "-p", "9091:9091",
            "-e", "ETCD_USE_EMBED=true",
            "-e", "COMMON_STORAGETYPE=local",
            "milvusdb/milvus:v2.5.27",
            "milvus", "run", "standalone",
        ],
        check=True,
        capture_output=True,
    )
    # Wait for Milvus to be ready
    from pymilvus import MilvusClient
    for _ in range(30):
        try:
            c = MilvusClient(uri=f"http://localhost:{MILVUS_PORT}")
            c.list_collections()
            return
        except Exception:
            time.sleep(2)
    raise TimeoutError("Milvus did not start within 60s")


def _stop_milvus() -> None:
    subprocess.run([PODMAN, "rm", "-f", MILVUS_CONTAINER], capture_output=True)


def bench_milvus(
    ids: list[str],
    embeddings: list[list[float]],
    docs: list[str],
    queries: list[list[float]],
) -> dict[str, Any]:
    from pymilvus import MilvusClient

    print("  Starting Milvus container...")
    _start_milvus()

    try:
        client = MilvusClient(uri=f"http://localhost:{MILVUS_PORT}")

        # Drop if exists
        if client.has_collection("bench"):
            client.drop_collection("bench")

        # Index
        start = time.perf_counter()
        client.create_collection(
            collection_name="bench",
            dimension=len(embeddings[0]),
            metric_type="COSINE",
        )
        batch = 500
        for i in range(0, len(ids), batch):
            data = [
                {"id": j, "vector": embeddings[j], "text": docs[j]}
                for j in range(i, min(i + batch, len(ids)))
            ]
            client.insert(collection_name="bench", data=data)
        # Flush to ensure data is indexed
        client.flush(collection_name="bench")
        index_time = time.perf_counter() - start

        # Query
        def query_fn(q: list[float], top_k: int) -> list[str]:
            result = client.search(
                collection_name="bench",
                data=[q],
                limit=top_k,
                output_fields=["text"],
            )
            return [str(r["id"]) for r in result[0]]

        latency = measure_latency(query_fn, queries)

        return {
            "db": "Milvus (Podman)",
            "index_time_s": round(index_time, 2),
            "disk_mb": 0.0,  # container storage, not easily measurable
            **latency,
        }
    finally:
        print("  Stopping Milvus container...")
        _stop_milvus()


# --- Weaviate (Podman) ---

WEAVIATE_CONTAINER = "bench-weaviate"
WEAVIATE_PORT = 8080
WEAVIATE_GRPC_PORT = 50051


def _start_weaviate() -> None:
    """Start Weaviate via Podman."""
    subprocess.run([PODMAN, "rm", "-f", WEAVIATE_CONTAINER], capture_output=True)
    subprocess.run(
        [
            PODMAN, "run", "-d",
            "--name", WEAVIATE_CONTAINER,
            "-p", f"{WEAVIATE_PORT}:8080",
            "-p", f"{WEAVIATE_GRPC_PORT}:50051",
            "-e", "AUTHENTICATION_ANONYMOUS_ACCESS_ENABLED=true",
            "-e", "PERSISTENCE_DATA_PATH=/var/lib/weaviate",
            "-e", "DEFAULT_VECTORIZER_MODULE=none",
            "-e", "CLUSTER_HOSTNAME=node1",
            "semitechnologies/weaviate:1.36.2",
        ],
        check=True,
        capture_output=True,
    )
    # Wait for Weaviate to be ready
    import weaviate
    for _ in range(30):
        try:
            c = weaviate.connect_to_local(port=WEAVIATE_PORT, grpc_port=WEAVIATE_GRPC_PORT)
            c.is_ready()
            c.close()
            return
        except Exception:
            time.sleep(2)
    raise TimeoutError("Weaviate did not start within 60s")


def _stop_weaviate() -> None:
    subprocess.run([PODMAN, "rm", "-f", WEAVIATE_CONTAINER], capture_output=True)


def bench_weaviate(
    ids: list[str],
    embeddings: list[list[float]],
    docs: list[str],
    queries: list[list[float]],
) -> dict[str, Any]:
    import weaviate
    from weaviate.classes.config import Configure, DataType, Property, VectorDistances
    from weaviate.classes.query import MetadataQuery

    print("  Starting Weaviate container...")
    _start_weaviate()

    try:
        client = weaviate.connect_to_local(port=WEAVIATE_PORT, grpc_port=WEAVIATE_GRPC_PORT)

        # Delete collection if exists
        if client.collections.exists("Bench"):
            client.collections.delete("Bench")

        # Index
        start = time.perf_counter()
        col = client.collections.create(
            name="Bench",
            vectorizer_config=Configure.Vectorizer.none(),
            vector_index_config=Configure.VectorIndex.hnsw(
                distance_metric=VectorDistances.COSINE,
            ),
            properties=[
                Property(name="doc_id", data_type=DataType.TEXT),
                Property(name="text", data_type=DataType.TEXT),
            ],
        )
        with col.batch.fixed_size(batch_size=500) as batch_ctx:
            for id_, doc, emb in zip(ids, docs, embeddings):
                batch_ctx.add_object(properties={"doc_id": id_, "text": doc}, vector=emb)
        index_time = time.perf_counter() - start

        # Query
        def query_fn(q: list[float], top_k: int) -> list[str]:
            result = col.query.near_vector(
                near_vector=q,
                limit=top_k,
                return_metadata=MetadataQuery(distance=True),
            )
            return [o.properties["doc_id"] for o in result.objects]

        latency = measure_latency(query_fn, queries)

        return {
            "db": "Weaviate (Podman)",
            "index_time_s": round(index_time, 2),
            "disk_mb": 0.0,
            **latency,
        }
    finally:
        client.close()
        print("  Stopping Weaviate container...")
        _stop_weaviate()


# --- Main ---

BENCHMARKS = {
    "chromadb": bench_chromadb,
    "lancedb": bench_lancedb,
    "milvus": bench_milvus,
    "weaviate": bench_weaviate,
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Vector DB benchmark")
    parser.add_argument("--dbs", default="chromadb,lancedb,milvus,weaviate", help="Comma-separated DB names")
    parser.add_argument("--sample", type=int, default=10000, help="Number of documents (0=all)")
    parser.add_argument("--queries", type=int, default=100, help="Number of queries")
    parser.add_argument(
        "--chromadb-dir",
        default="C:/Users/user/projects/oarx-docs-mcp/data/chromadb",
    )
    args = parser.parse_args()

    BENCHMARK_DIR.mkdir(parents=True, exist_ok=True)

    ids, embeddings, docs = load_sample_data(args.chromadb_dir, args.sample)
    queries = generate_queries(embeddings, args.queries)
    print(f"Loaded {len(ids)} docs, {len(queries)} queries, dim={len(embeddings[0])}")

    selected_dbs = [d.strip() for d in args.dbs.split(",")]
    results: list[dict[str, Any]] = []

    for db_name in selected_dbs:
        if db_name not in BENCHMARKS:
            print(f"Unknown DB: {db_name}, skipping")
            continue
        print(f"\n{'=' * 60}")
        print(f"Benchmarking {db_name}...")
        print(f"{'=' * 60}")
        try:
            result = BENCHMARKS[db_name](ids, embeddings, docs, queries)
            results.append(result)
            print(f"  Index: {result['index_time_s']}s | Disk: {result['disk_mb']}MB")
            print(f"  QPS: {result['qps']} | p50: {result['p50_ms']}ms | p95: {result['p95_ms']}ms | p99: {result['p99_ms']}ms")
        except Exception as e:
            print(f"  ERROR: {e}")
            results.append({"db": db_name, "error": str(e)})

    # Summary table
    print(f"\n{'=' * 80}")
    print(f"{'DB':<20} {'Index(s)':<10} {'Disk(MB)':<10} {'QPS':<8} {'p50(ms)':<10} {'p95(ms)':<10} {'p99(ms)':<10}")
    print(f"{'-' * 80}")
    for r in results:
        if "error" in r:
            print(f"{r['db']:<20} ERROR: {r['error']}")
        else:
            print(
                f"{r['db']:<20} {r['index_time_s']:<10} {r['disk_mb']:<10} "
                f"{r['qps']:<8} {r['p50_ms']:<10} {r['p95_ms']:<10} {r['p99_ms']:<10}"
            )

    # Save results
    RESULTS_FILE.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"\nResults saved to {RESULTS_FILE}")


if __name__ == "__main__":
    main()
