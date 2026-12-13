# ADR-011: Local and Azure adapter strategy

**Status:** Proposed for v1  
**Decision date:** 2026-12-12  
**Owners:** Core and platform maintainers

## Context

Local development must work with one command and CI must be deterministic and free. Cloud services still have provider-specific filtering, network, quota and model behavior that local emulators cannot prove.

## Options

1. Import Azure SDKs directly into core code. Lowest initial adapter work; highest lock-in and difficult unit tests.
2. Use domain-owned ports with Azure and local implementations plus deterministic mocks. Selected.
3. Use only mocks. Fast and deterministic but weak end-to-end local utility.

## Decision

Define narrow ports for chat, embeddings, index, blob, metadata, queue, secrets, token validation and parsing. Core logic imports only these ports. Local profile uses PostgreSQL/pgvector, a Postgres-backed queue, local files/Azurite, static development tokens and Ollama or deterministic mocks. Azure adapters implement the same contracts and use managed identity. Contract tests run for each available adapter. Azure-only network, filter, identity and service quota behavior is verified in a sandbox integration workflow.

## Consequences

Parity means the same application use cases and invariants, not identical ranking scores, latency, delivery semantics or outage behavior. Adapter fingerprints are captured in every evaluation. Switching embedding models requires a new index. Mock-based evaluations prove pipeline wiring, not answer quality of a production model.

## Reconsider when

A local emulator or new provider offers materially closer service semantics without making setup or CI unreliable.
