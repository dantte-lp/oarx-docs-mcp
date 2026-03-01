# MCP Benchmark Report

**Date:** 2026-03-01 05:41

**Cold start:** 0.0s

**Memory:** 93MB -> 3868MB (+3775MB)


## Search Quality (all queries)

| Config | P@1 | P@3 | P@5 | MRR | R@5 | R@10 | NDCG@10 |
|--------|-----|-----|-----|-----|-----|------|---------|
| dense_rerank=False | 0.814 | 0.629 | 0.569 | 0.852 | 0.687 | 0.789 | 0.818 |
| dense_rerank=True | 0.700 | 0.529 | 0.500 | 0.800 | 0.787 | 0.841 | 0.797 |
| sparse_rerank=False | 0.814 | 0.567 | 0.523 | 0.883 | 0.779 | 0.807 | 0.831 |
| sparse_rerank=True | 0.771 | 0.509 | 0.497 | 0.854 | 0.799 | 0.842 | 0.813 |
| hybrid_rerank=False | 0.943 | 0.667 | 0.620 | 0.959 | 0.819 | 0.860 | 0.904 |
| hybrid_rerank=True | 0.729 | 0.509 | 0.486 | 0.829 | 0.787 | 0.856 | 0.814 |

## Quality by Category (hybrid_rerank=False)

| Category | N | P@1 | MRR | NDCG@10 |
|----------|---|-----|-----|---------|
| exact_class | 20 | 1.000 | 1.000 | 0.848 |
| conceptual | 20 | 1.000 | 1.000 | 0.964 |
| autolisp | 15 | 0.800 | 0.869 | 0.879 |
| dotnet | 15 | 0.933 | 0.942 | 0.923 |

## Search Latency

| Config | p50 (ms) | p95 (ms) | p99 (ms) | mean (ms) |
|--------|----------|----------|----------|-----------|
| dense_rerank=False | 50.6 | 365.4 | 10273.2 | 305.8 |
| dense_rerank=True | 393.8 | 693.1 | 3246.4 | 430.0 |
| sparse_rerank=False | 228.8 | 405.6 | 1000.6 | 220.5 |
| sparse_rerank=True | 515.9 | 715.7 | 1028.0 | 425.9 |
| hybrid_rerank=False | 363.6 | 576.8 | 674.2 | 332.3 |
| hybrid_rerank=True | 603.7 | 900.5 | 1166.8 | 531.7 |

## lookup_class

- **Accuracy:** 90.0%
- **Queries:** 10
- **Latency p50:** 29.4ms
- **Latency mean:** 31.9ms
