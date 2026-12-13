# Architecture decision records

Each ADR records context, options, the selected path, consequences and a condition for review. ADRs marked accepted are proposals for the v1 reference design; they are not implementation evidence.

| ADR | Decision |
|---|---|
| [ADR-001](ADR-001-production-index.md) | Azure AI Search in production; pgvector locally |
| [ADR-002](ADR-002-retrieval-strategy.md) | Hybrid BM25 + vector, rank fusion and bounded reranking |
| [ADR-003](ADR-003-chunking.md) | Structure-aware chunking with versioned defaults |
| [ADR-004](ADR-004-queue-and-scaling.md) | Azure Service Bus Standard, local Postgres queue and KEDA |
| [ADR-005](ADR-005-access-filtering.md) | Tenant/ACL filter inside search plus authoritative recheck |
| [ADR-006](ADR-006-tenant-isolation.md) | One tenant-filtered index per organisation deployment |
| [ADR-007](ADR-007-deployment-delivery.md) | Terraform plus direct Helm promotion for v1 |
| [ADR-008](ADR-008-evaluation-framework.md) | Own evaluation records and gates; wrap metric libraries |
| [ADR-009](ADR-009-judge-calibration.md) | Calibrated judge, deterministic checks and explicit tolerance |
| [ADR-010](ADR-010-network-and-ingress.md) | Cilium default-deny policy and Application Gateway WAF |
| [ADR-011](ADR-011-adapter-strategy.md) | Domain ports, local/Azure adapters and contract tests |
| [ADR-012](ADR-012-license-and-contribution.md) | Proposed Apache-2.0 plus DCO; final maintainer confirmation |
