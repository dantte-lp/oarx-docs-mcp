# MCP Benchmark Report

**Date:** 2026-03-01 00:14

**Cold start:** 0.0s

**Memory:** 93MB -> 3819MB (+3726MB)


## Search Quality (all queries)

| Config | P@1 | P@3 | P@5 | MRR | R@5 | R@10 | NDCG@10 |
|--------|-----|-----|-----|-----|-----|------|---------|
| dense_rerank=False | 0.729 | 0.529 | 0.434 | 0.804 | 0.730 | 0.833 | 0.808 |
| dense_rerank=True | 0.686 | 0.529 | 0.420 | 0.796 | 0.793 | 0.879 | 0.790 |
| sparse_rerank=False | 0.671 | 0.495 | 0.443 | 0.791 | 0.784 | 0.835 | 0.804 |
| sparse_rerank=True | 0.714 | 0.605 | 0.534 | 0.826 | 0.839 | 0.873 | 0.829 |
| hybrid_rerank=False | 0.814 | 0.567 | 0.503 | 0.884 | 0.835 | 0.868 | 0.855 |
| hybrid_rerank=True | 0.657 | 0.562 | 0.480 | 0.792 | 0.800 | 0.877 | 0.794 |

## Quality by Category (hybrid_rerank=True)

| Category | N | P@1 | MRR | NDCG@10 |
|----------|---|-----|-----|---------|
| exact_class | 20 | 0.850 | 0.917 | 0.901 |
| conceptual | 20 | 0.600 | 0.718 | 0.732 |
| autolisp | 15 | 0.200 | 0.561 | 0.636 |
| dotnet | 15 | 0.933 | 0.956 | 0.891 |

## Search Latency

| Config | p50 (ms) | p95 (ms) | p99 (ms) | mean (ms) |
|--------|----------|----------|----------|-----------|
| dense_rerank=False | 65.3 | 391.0 | 11162.0 | 332.4 |
| dense_rerank=True | 479.7 | 718.9 | 3607.0 | 561.4 |
| sparse_rerank=False | 210.2 | 438.3 | 1168.9 | 221.0 |
| sparse_rerank=True | 536.7 | 746.9 | 779.5 | 528.9 |
| hybrid_rerank=False | 281.5 | 441.1 | 549.8 | 268.4 |
| hybrid_rerank=True | 598.9 | 767.7 | 888.1 | 610.5 |

## lookup_class

- **Accuracy:** 90.0%
- **Queries:** 10
- **Latency p50:** 25.5ms
- **Latency mean:** 32.8ms
