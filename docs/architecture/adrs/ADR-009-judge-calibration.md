# ADR-009: LLM judge calibration and gate tolerance

**Status:** Proposed for v1  
**Decision date:** 2026-12-12  
**Owners:** Quality and security owners

## Context

Model-based judges can score relevance and faithfulness at scale, but may be biased, stochastic or correlated with the model being evaluated. A noisy gate can block sound changes or pass unsafe ones.

## Options

1. Use model-judge scores as the sole release measure. Rejected: no independent calibration and unsafe for hard security properties.
2. Use only human review. Strong qualitative signal, but slow and difficult to repeat on every change.
3. Combine deterministic tests, calibrated model judge and human-labelled agreement sample. Selected.

## Decision

Pin judge model/deployment, evaluator prompt and decoding settings. Calibrate on at least 300 human-labelled cases using categorical labels (supported, partially supported, unsupported); require Cohen's kappa ≥0.70 with a 95% lower bound ≥0.60 and publish agreement by slice. Use a judge from a different model family than the answer model, or report a swap-test measure of self-preference. Run three repeats for stochastic metrics and paired bootstrap confidence intervals with 10,000 resamples. Gate on configured point thresholds and no more than a two-percentage-point paired regression; report interval and per-slice floors. ACL leakage and critical safety failures have zero tolerance and use deterministic tests, never a judge alone. Judge outage fails the release gate.

## Consequences

A judge version change requires recalibration and an overlap run. Threshold changes require a quality-owner review and new baseline version; a simultaneous regression cannot justify weakening the gate. Exceptions are expiring, dual-approved records. The report distinguishes deterministic fact checks from model-scored estimates.

## Reconsider when

Human agreement falls below threshold, systematic judge bias appears, or a task-specific calibrated evaluator outperforms the current judge with better reproducibility.
