# ADR-004: Ingestion queue and worker scaling

**Status:** Proposed for v1  
**Decision date:** 2026-12-12  
**Owners:** Platform and ingestion maintainers

## Context

Ingestion must survive pod restarts, tolerate duplicate delivery, isolate poison documents and scale independently from the API. Development must not require a cloud broker.

## Options

1. In-memory queue. Lowest setup cost; messages are lost on process failure.
2. PostgreSQL-backed queue for all profiles. Simple local parity, but production worker load competes with metadata transactions.
3. Azure Service Bus Standard in Azure and PostgreSQL-backed queue locally. Durable cloud delivery with a low-friction local profile.

## Decision

Select option 3. Use a version-scoped message containing identifiers, stage and idempotency key, never source content. Delivery is at least once. A handler performs idempotent upserts, uses bounded concurrency and records stage state in PostgreSQL. Retry transient errors with full-jitter exponential backoff, honoring `Retry-After`; after 8 attempts, dead-letter and alert. KEDA scales workers from queue depth and oldest-message age, with min/max replicas and model/database quota caps. Create the namespace with local (shared-key) authentication disabled so that only Entra ID workload identities can send and receive.

## Consequences

The two queue adapters do not provide identical operational guarantees, so both run port contract tests for duplicate delivery, visibility timeout and retry/dead-letter behavior. The PostgreSQL local queue is adequate for development, not evidence of Service Bus throughput. Backlog and oldest age are first-class metrics. The coordinator uses a database lease and can be restarted without losing work. The Standard tier has no private-endpoint or virtual-network-rule support, so queue traffic uses the namespace's public endpoint, protected by Entra authentication and TLS. Messages carry identifiers and idempotency keys, never content. This is accepted risk R1 in the system design.

## Reconsider when

Measured throughput or reliability requires Service Bus Premium, partitioned queues or a different broker, or local contributors need a lightweight emulator with closer delivery semantics, or a deployer's policy requires private connectivity to every data-plane service. In that case use Service Bus Premium with a private endpoint, or a Storage Queue adapter behind a private endpoint; either must pass the same `JobQueue` contract tests.
