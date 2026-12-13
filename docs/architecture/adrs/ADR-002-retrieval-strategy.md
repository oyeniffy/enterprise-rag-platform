# ADR-002: Hybrid retrieval and reranking

**Status:** Proposed for v1  
**Decision date:** 2026-12-12  
**Owners:** Search and quality maintainers

## Context

Enterprise documents contain exact terms, identifiers, acronyms and natural-language passages. Vector-only search can miss exact labels; lexical-only search misses semantic paraphrases. Reranking can improve a bounded candidate set but adds latency and cost.

## Options

1. **Vector-only top-k.** Lowest orchestration complexity; weak exact-term recall risk.
2. **Hybrid BM25 + vector, rank fusion, then bounded reranker.** More components and tuning; supports lexical and semantic matches.
3. **Hybrid search without reranking.** Lower latency; candidate ordering may be less precise.

## Decision

Use hybrid BM25 and vector search, fuse the two ranked lists with reciprocal-rank fusion, then rerank up to 20 candidates and return at most 8 evidence chunks above a calibrated threshold. Apply tenant and principal filters inside the search request before rank fusion/top-k. Pin query-time analyzer, fusion constants, candidate limits and reranker model version.

## Consequences

The query path has separate lexical, vector and reranking spans. The 300 ms search and 200 ms reranking budgets are acceptance targets. If the reranker misses its deadline, use the already filtered hybrid order only when its confidence policy permits; otherwise abstain. Retrieval evaluation reports Recall@10, nDCG@10 and context precision by document type and ACL slice. Vector-only is retained as a measured fallback experiment, not a production silent fallback.

## Reconsider when

Evaluation shows reranking fails to improve quality enough to justify cost/latency, or a selected search tier provides a measured semantic-ranking feature that meets the same groundedness and budget targets.
