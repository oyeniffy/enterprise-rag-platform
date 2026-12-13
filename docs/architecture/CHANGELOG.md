# Changelog

## 1.1 (12 December 2026): design review fixes

Changes made after the first design review. Each item names the section it changed.

| # | Change | Where |
|---|---|---|
| 1 | Service Bus Standard has no private endpoint, so the queue is documented as the one public-endpoint data-plane service. Shared-key authentication is disabled, messages carry identifiers only, and the risk is recorded as R1 with a hardening path. Diagram 9 now shows the queue in its own boundary D2. | System design (security, deployment, accepted risks), ADR-004, ADR-010, diagrams 8 and 9 |
| 2 | ADR-002 stage budgets aligned with the system design: search 300 ms, reranking 200 ms. | ADR-002 |
| 3 | Azure budgets cannot alert daily. Replaced with a monthly budget, forecast and anomaly alerts and a daily cost check script. | System design (requirements, cost, observability) |
| 4 | Data model gaps closed: `document_acl`, `identity_binding`, `chunk.tenant_id`, the `superseded` version state, and evaluator fingerprint, replicates and seed on `eval_run`. Added the rule for who may assign ACLs. | System design (data, ingestion), diagrams 4 and 7 |
| 5 | Latency targets now depend on a measured model speed. The preflight benchmarks the chat deployment and records the result. | System design (requirements, provisioning), diagram 5 |
| 6 | Online assurance defaults to content-free signals. Content-based scoring and the groundedness alert are opt-in. | System design (online assurance) |
| 7 | Context assembly rule: add chunks in rank order until the 6,000-token budget is reached. | System design (query pipeline), diagram 5 |
| 8 | Judge independence and calibration: different model family or a swap test, 300 labelled cases, kappa lower bound 0.60. | System design (evaluation), ADR-009 |
| 9 | Diagram 6: promotion appends a promotion record and no longer loops back into the immutable report. | Diagram 6 |
| 10 | Cost per answer defined for a reference request of 6,000 prompt tokens and 350 output tokens. | System design (requirements, evaluation) |
| 11 | Diagram 2 split into a query/evaluation view and an ingestion view, with a corrected legend. | Diagram 2 |
| 12 | Azure OpenAI content filtering, abuse monitoring and optional Prompt Shields addressed; private endpoint availability recorded as R2. | System design (LLM threat controls, accepted risks) |
| 13 | Diagram styling: one blue palette with a colour key, defined inside each Mermaid block so GitHub renders the same colours as the PNG exports. | All diagrams, diagram README |

## 1.0 (12 December 2026)

First complete design: system design, ten diagrams and twelve ADRs.
