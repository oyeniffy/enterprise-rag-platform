# ADR-001: Production retrieval index

**Status:** Proposed for v1  
**Decision date:** 2026-12-12  
**Owners:** Platform and search maintainers

## Context

The platform must search one organisation's corpus at up to roughly one million chunks. Retrieval needs keyword and vector search, pre-ranking ACL filters, operational metrics and predictable rebuilds. Local setup must remain inexpensive and must not require Azure.

## Options

1. **Azure AI Search in production; pgvector locally.** Managed hybrid retrieval and separate local adapter.
2. **PostgreSQL + pgvector everywhere.** One data engine, but hybrid search/reranking and scale depend on extensions and application-managed tuning.
3. **A self-managed vector database.** Provider choice is less tied to Azure, but adds cluster, backup and upgrade operations.

## Decision

Use Azure AI Search as the v1 production `VectorIndex` adapter. Use PostgreSQL with pgvector for local development, mock tests and small evaluations. Keep the port domain-owned and require tenant/principal filters as explicit query inputs. Pin index schema, vector dimension, metric, analyzer, embedding fingerprint and API version in a manifest.

## Consequences

Production behavior is Azure-specific and local retrieval scores are not assumed equivalent. Contract tests prove filtering, pagination, upsert, delete and failure semantics; golden-set evaluation proves relevance for each profile. Search is a derived projection and can be rebuilt from Blob objects and metadata. Model changes use a new index version and controlled cutover.

## Reconsider when

An alternative index demonstrates equivalent ACL pre-filtering, hybrid retrieval, supported scale, rebuild time and total cost in the same evaluation suite. A provider that only supports post-filtering is not acceptable for this decision.
