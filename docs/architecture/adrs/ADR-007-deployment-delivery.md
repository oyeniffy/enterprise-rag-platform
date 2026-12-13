# ADR-007: Application delivery model

**Status:** Proposed for v1  
**Decision date:** 2026-12-12  
**Owners:** Platform maintainers

## Context

The project should deploy with a few commands into a user's Azure subscription. v1 needs reproducibility, release gates and a clear teardown path, but should avoid introducing a second control plane that an adopter must learn and operate.

## Options

1. Flux CD. Pull-based reconciliation and a mature GitOps model; adds an in-cluster controller and bootstrap lifecycle.
2. Argo CD. Strong UI and application model; adds another service and permissions surface.
3. Direct Helm from protected GitHub Actions. Simple flow and fewer components; drift is detected at deployment, not continuously reconciled.

## Decision

Use Terraform for infrastructure and one Helm chart for the application. Protected GitHub Actions runs `helm upgrade --install` using an immutable image digest only after evaluation passes. Production changes are not made with manual `kubectl`; the workflow records its actor, commit, chart and manifest. A documented CLI path supports local/dev installs.

## Consequences

Drift detection is a scheduled comparison and release-time check, not continuous reconciliation. Operators have fewer components to troubleshoot. Rollback uses the previous chart values and image digest. Terraform owns cloud resources; Helm owns Kubernetes resources, with no overlapping resource ownership. Introducing GitOps later must preserve the same pre-promotion evaluation gate.

## Reconsider when

Multiple clusters, frequent drift or a requirement for continuous pull-based reconciliation makes a GitOps controller worth its operational and security cost.
