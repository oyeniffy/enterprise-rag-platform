# ADR-008: Evaluation framework strategy

**Status:** Proposed for v1  
**Decision date:** 2026-12-12  
**Owners:** Quality and platform maintainers

## Context

Evaluation must be a first-class service with versioned datasets, per-case results, safety checks, reproducible metrics and release authority. An off-the-shelf package may accelerate RAG scoring but cannot own the platform's ACL and release semantics.

## Options

1. Build every metric and runner in-house. Maximum control, high maintenance and slower metric development.
2. Adopt one framework as the system of record. Fast start, but schema, upgrades and vendor/framework assumptions become core dependencies.
3. Build a thin versioned runner/data model and wrap maintained metric libraries behind evaluator interfaces. Selected.

## Decision

Own the dataset/run/result schema, deterministic checks, immutable manifests, gate policy and report format. Wrap selected metric libraries for retrieval/generation scoring behind `Evaluator` interfaces. Pin package versions and license notices. Store each raw score and judge metadata rather than persisting only a pass/fail. An evaluator outage or missing metric fails the gate.

## Consequences

The project owns integration and compatibility tests. Metric-library outputs may shift between versions, so upgrades create a new evaluator fingerprint and comparison run. Deterministic ACL, citation and schema assertions remain independent of any library or model judge. The architecture can change libraries without rewriting release records.

## Reconsider when

A maintained framework provides immutable versioning, ACL leakage evaluation, reproducible reports and fail-closed gates that pass the same contract suite with lower ongoing maintenance.
