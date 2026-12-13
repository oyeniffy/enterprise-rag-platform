# ADR-012: License and contribution model

**Status:** Proposed; confirm with project maintainers before first public release  
**Decision date:** 2026-12-12  
**Owners:** Repository maintainers

## Context

The platform is intended to be open source and deployable in a user's own subscription. Enterprise adopters need clear reuse terms, while maintainers need a reviewable contribution process and a way to audit third-party model/parser licenses.

## Options

1. A permissive OSI-approved license for code with a Developer Certificate of Origin (DCO). Low adoption friction; downstream changes need not be published.
2. A strong copyleft license with DCO. Requires sharing derivative work under license terms; may narrow enterprise adoption.
3. A source-available license or contributor license agreement (CLA). Provides different commercial control but weakens the open-source deployment promise or adds contributor friction.

## Decision

Recommend Apache-2.0 for application and infrastructure code, with a DCO sign-off (`Signed-off-by`) for contributions. Keep third-party model weights and datasets out of the repository unless their licenses explicitly permit redistribution. Maintain an SBOM and dependency/license inventory. Documentation may use a compatible Creative Commons license, declared separately in the repository. This ADR is proposed because final licensing is a maintainer/legal decision, not a technical deployment default.

## Consequences

The project must include license and notice files, a contribution guide, security-reporting instructions and a policy for generated artifacts. Contributors retain copyright while granting rights under the project license. Dependency upgrades require license and supply-chain checks. This choice does not grant rights to model-provider services or weights.

## Reconsider when

Project governance, a maintainer decision or legal review selects a different license. Before public release, record the final choice and ensure all bundled files and dependencies are compatible.
