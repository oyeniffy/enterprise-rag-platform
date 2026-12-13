# 5. Query sequence and latency budget

**Question answered:** Which services handle a request, where are permissions enforced, and how does the path stay within the interactive target?

**Legend:** Numbered steps are ordered calls. Dashed arrows are telemetry. The search filter is applied inside the index request before ranking/top-k. Budget labels are p95 engineering allocations, not additive SLO guarantees.

```mermaid
%%{init: {'fontFamily':'DM Sans, Segoe UI, Arial, sans-serif','theme':'base','themeVariables':{'fontFamily':'DM Sans, Segoe UI, Arial, sans-serif','fontSize':'14px','primaryColor':'#DBEAFE','primaryBorderColor':'#2563A8','primaryTextColor':'#0B2A4A','lineColor':'#3B6EA5','secondaryColor':'#E0E7FF','tertiaryColor':'#F4F8FD','clusterBkg':'#F4F8FD','clusterBorder':'#93B4DB','edgeLabelBackground':'#FFFFFF','textColor':'#0B2A4A','titleColor':'#0B2A4A','actorBkg':'#DBEAFE','actorBorder':'#1D4ED8','actorTextColor':'#0B2A4A','actorLineColor':'#93B4DB','signalColor':'#1E3A8A','signalTextColor':'#0B2A4A','labelBoxBkgColor':'#DBEAFE','labelBoxBorderColor':'#1D4ED8','labelTextColor':'#0B2A4A','loopTextColor':'#0B2A4A','noteBkgColor':'#FEF3C7','noteBorderColor':'#B45309','noteTextColor':'#451A03','activationBkgColor':'#BFDBFE','activationBorderColor':'#1D4ED8','sequenceNumberColor':'#FFFFFF'}}}%%
sequenceDiagram
  autonumber
  actor User
  participant API as FastAPI
  participant ID as Entra OIDC and policy
  participant Guard as Guardrails
  participant Model as Embedder and ChatModel
  participant Search as Azure AI Search
  participant DB as MetadataStore
  participant Rank as Reranker
  participant Trace as OpenTelemetry
  User->>API: Ask question (SSE)
  API->>ID: Validate token and resolve user/groups (100 ms)
  ID-->>API: Stable subject, tenant, principal set
  API->>Guard: Size/abuse/injection screening (75 ms)
  Guard-->>API: Allow or reject
  opt Measurable rewrite, if useful (≤150 ms)
    API->>Model: Rewrite from bounded history
    Model-->>API: Search query
  end
  API->>Model: Embed query (≤150 ms)
  Model-->>API: Query vector
  API->>Search: Hybrid query + tenant and principal preFilter (≤300 ms)
  Search-->>API: Up to 50 authorized candidates
  API->>DB: Recheck active version and ACL snapshot
  DB-->>API: Valid chunk/version set
  API->>Rank: Rerank and threshold top 20 (≤200 ms)
  Rank-->>API: Up to 8 evidence chunks
  API->>Guard: Assemble in rank order to ≤6,000 tokens, with citation IDs (≤75 ms)
  alt No authorized or relevant evidence
    API-->>User: Abstain, do not call answer model
  else Evidence passes threshold
    API->>Model: Pinned prompt, max 350 output tokens
    Model-->>API: Sentence/claim segments (TTFT ≤600 ms)
    API->>Guard: Validate citations and output schema
    Guard-->>API: Release approved low-risk segment
    API-->>User: Stream SSE segments
  end
  API-->>Trace: Stage spans, hit/refusal, tokens, cost, no raw content
  Note over API,User: First-token allocation ≤1.9 s with rewrite and network reserve
  Note over API,User: Full-answer allocation 5.6 s, end-to-end p95 target ≤6.0 s
```

The allocated pre-model stages total 1.05 s with query rewrite enabled. Adding a 600 ms model first-token budget and 250 ms network reserve yields a 1.9 s allocation. Full generation and verification receive 3.7 s. The end-to-end percentile is measured independently under load. The 600 ms first-token and 3.7 s generation allocations are assumptions about the configured deployment: the preflight benchmark measures them, and if sustained output speed is below about 95 tokens per second the output cap is lowered or the full-answer budget raised, with the evidence recorded.

## PNG preview

![PNG export — query sequence and latency budget](assets/05-query.png)
