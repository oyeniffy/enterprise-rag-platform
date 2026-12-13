# ADR-005: Apply access control inside retrieval

**Status:** Proposed for v1  
**Decision date:** 2026-12-12  
**Owners:** Security and search maintainers

## Context

Unauthorized text must never reach a reranker, model, cache, trace or client. Post-filtering a global top-k can both leak content to downstream components and hide authorized results below the cutoff. Index ACL metadata can also lag source permission changes.

## Options

1. Retrieve global top-k and filter in application code. Rejected: data has already crossed the retrieval boundary and ranking quality suffers.
2. Apply tenant/principal filters in the search request, then recheck authoritative ACL/version state before use. Selected.
3. Separate physical index for every user. Stronger isolation but impractical scale and operations.

## Decision

Every `VectorIndex.search` call requires a server-derived tenant ID and stable user/group principal IDs. The Azure adapter translates these into a mandatory filter and explicitly sets `vectorFilterMode=preFilter`; it does not rely on service defaults. Empty or malformed identity context denies access. Returned hits are rechecked against PostgreSQL ACL and active-version state before reranking or prompt assembly. ACL revocation target is five minutes; direct revocation immediately disables the active pointer.

## Consequences

Filter construction and adapter contract tests are security-critical. No client-supplied ACL or tenant values are accepted. Candidate counts and filter failures are measured without recording principal lists in ordinary logs. The database recheck protects against stale index projections; it does not replace the index filter. A semantic cache is excluded until its key and invalidation model can prove identical authorization.

## Reconsider when

Only if a provider can prove equivalent pre-ranking isolation and the security test suite demonstrates no content exposure. Post-filter-only designs remain out of scope.
