# ADR-010: Network policy and ingress

**Status:** Proposed for v1  
**Decision date:** 2026-12-12  
**Owners:** Security and platform maintainers

## Context

Production needs default-deny east-west traffic, controlled internet ingress, TLS termination and a lower-friction local profile. The network design must support AKS, private endpoints and auditable egress.

## Options

1. Kubernetes NetworkPolicy with Azure CNI/Cilium dataplane and managed Application Gateway WAF. Selected.
2. NSG-only controls. Simpler but coarse for pod-to-pod policy.
3. A self-managed NGINX ingress controller. Familiar, but adds patching and lifecycle work; it is not the chosen Azure edge boundary.
4. Service mesh plus gateway. Rich mTLS/telemetry but extra complexity for v1.

## Decision

Use AKS Cilium network policy with default deny and explicit DNS, service, telemetry and egress allowances. Production external traffic enters Azure Application Gateway WAF v2 and reaches the API through a private service path. TLS is enforced at the edge and between sensitive production services. Development uses a restricted public endpoint only where needed; local uses the chart's lightweight development ingress. Private endpoints and private DNS are enabled for data services in production wherever the service tier supports them. Service Bus Standard is the documented exception (ADR-004, accepted risk R1).

## Consequences

The team must test policy updates and maintain an egress allowlist. Gateway and private endpoint costs are included in production estimates. Local does not prove Azure network policy correctness; IaC validation and an Azure sandbox smoke test are required. No API pod receives a public IP.

## Reconsider when

A managed Gateway API option materially reduces cost or policy maintenance while meeting WAF, private routing, TLS and observability requirements.
