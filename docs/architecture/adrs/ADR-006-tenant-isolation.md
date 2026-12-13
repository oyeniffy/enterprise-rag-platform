# ADR-006: Tenant boundary in v1

**Status:** Proposed for v1  
**Decision date:** 2026-12-12  
**Owners:** Security and platform maintainers

## Context

Each deployment serves one organisation, with an optional tenant boundary inside it. The platform must prevent cross-tenant search and avoid unnecessary service duplication for an initial open-source deployment.

## Options

1. A separate deployment, database, storage account and index for each tenant. Strong operational and cryptographic isolation; higher cost and admin effort.
2. A shared index and storage with mandatory tenant filters and tenant-scoped relational access. Lower cost; more reliance on application policy and tested isolation.
3. Separate index per tenant within one deployment. Better search isolation but increases index and migration management.

## Decision

Use one index and one data plane per organisation deployment. If internal tenants are enabled, every document, chunk, job, evaluation case and query carries a server-derived `tenant_id`. Database repositories enforce tenant scoping; search queries require both tenant and principal filters. Index/filter construction fails closed. Regulated tenants requiring separate keys, backups or administrator boundaries receive separate deployments, not a v1 shared-index promise.

## Consequences

The shared mode does not provide physical per-tenant isolation or independent noisy-neighbor controls. Cross-tenant access tests are release-blocking. Backup/restore is deployment-wide. A tenant ID is never accepted from an untrusted request without mapping it from authenticated identity. Capacity is managed for the organisation-wide corpus.

## Reconsider when

A customer requirement or threat model requires separate encryption keys, operators, recovery boundaries or service-level isolation. The migration path is provision a separate environment and re-ingest from source-of-truth objects.
