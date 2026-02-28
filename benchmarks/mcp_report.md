# MCP Benchmark Report

**Date:** 2026-03-01 02:54

**Cold start:** 0.0s

**Memory:** 93MB -> 3798MB (+3706MB)


## Search Quality (all queries)

| Config | P@1 | P@3 | P@5 | MRR | R@5 | R@10 | NDCG@10 |
|--------|-----|-----|-----|-----|-----|------|---------|
| dense_rerank=False | 0.771 | 0.595 | 0.540 | 0.814 | 0.677 | 0.780 | 0.786 |
| dense_rerank=True | 0.700 | 0.524 | 0.491 | 0.793 | 0.789 | 0.843 | 0.784 |
| sparse_rerank=False | 0.771 | 0.529 | 0.491 | 0.835 | 0.758 | 0.787 | 0.787 |
| sparse_rerank=True | 0.771 | 0.500 | 0.489 | 0.851 | 0.808 | 0.845 | 0.807 |
| hybrid_rerank=False | 0.871 | 0.605 | 0.577 | 0.900 | 0.796 | 0.841 | 0.856 |
| hybrid_rerank=True | 0.729 | 0.505 | 0.477 | 0.824 | 0.792 | 0.863 | 0.804 |

## Quality by Category (hybrid_rerank=False)

| Category | N | P@1 | MRR | NDCG@10 |
|----------|---|-----|-----|---------|
| exact_class | 20 | 1.000 | 1.000 | 0.848 |
| conceptual | 20 | 0.750 | 0.792 | 0.798 |
| autolisp | 15 | 0.800 | 0.869 | 0.879 |
| dotnet | 15 | 0.933 | 0.942 | 0.923 |

## Search Latency

| Config | p50 (ms) | p95 (ms) | p99 (ms) | mean (ms) |
|--------|----------|----------|----------|-----------|
| dense_rerank=False | 46.3 | 295.6 | 10586.1 | 293.6 |
| dense_rerank=True | 399.9 | 692.8 | 3757.6 | 448.7 |
| sparse_rerank=False | 230.4 | 430.1 | 1069.9 | 223.9 |
| sparse_rerank=True | 527.1 | 718.3 | 965.3 | 436.4 |
| hybrid_rerank=False | 311.2 | 580.7 | 645.0 | 306.8 |
| hybrid_rerank=True | 597.9 | 927.2 | 1146.4 | 518.4 |

## lookup_class

- **Accuracy:** 90.0%
- **Queries:** 10
- **Latency p50:** 26.6ms
- **Latency mean:** 30.1ms
