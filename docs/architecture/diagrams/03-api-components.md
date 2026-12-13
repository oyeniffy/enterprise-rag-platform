# 3. API and core components (C4 level 3)

**Question answered:** How does an authenticated question pass through API policy, retrieval, evidence validation and answer delivery?

**Legend:** Components are logical modules in the API deployment. Solid arrows are synchronous calls; the dashed arrow is telemetry. Provider ports remain interfaces, not cloud SDK dependencies.

```mermaid
%%{init: {'fontFamily':'DM Sans, Segoe UI, Arial, sans-serif','theme':'base','themeVariables':{'fontFamily':'DM Sans, Segoe UI, Arial, sans-serif','fontSize':'14px','primaryColor':'#DBEAFE','primaryBorderColor':'#2563A8','primaryTextColor':'#0B2A4A','lineColor':'#3B6EA5','secondaryColor':'#E0E7FF','tertiaryColor':'#F4F8FD','clusterBkg':'#F4F8FD','clusterBorder':'#93B4DB','edgeLabelBackground':'#FFFFFF','textColor':'#0B2A4A','titleColor':'#0B2A4A'}}}%%
flowchart LR
  client[Web UI or API client]
  subgraph api[FastAPI service]
    ingress[HTTP and SSE routes]
    auth[OIDC token validator]
    policy[Tenant and ACL policy resolver]
    validate[Request validation and input screening]
    orchestrator[Query orchestrator]
    rewrite[Optional query rewrite]
    retrieve[Hybrid retrieval service]
    active[Active-version and ACL recheck]
    rerank[Bounded reranker]
    context[Context and citation assembler]
    generate[Generation service]
    verify[Citation and output verifier]
    telemetry[Trace and cost recorder]
  end
  search[(VectorIndex port)]
  metadata[(MetadataStore port)]
  model[(ChatModel and Embedder ports)]
  client --> ingress --> auth --> policy --> validate --> orchestrator
  orchestrator --> rewrite --> model
  orchestrator --> retrieve --> model
  retrieve --> search
  retrieve --> active --> metadata
  active --> rerank --> context --> generate
  generate --> model
  generate --> verify --> ingress --> client
  orchestrator -. spans and metrics .-> telemetry
  verify -. outcome and citations .-> telemetry

  classDef cActor fill:#DBEAFE,stroke:#1E40AF,color:#0B2A4A,stroke-width:1.5px
  classDef cApp fill:#BFDBFE,stroke:#1D4ED8,color:#0B2A4A,stroke-width:1.5px
  classDef cPort fill:#E0E7FF,stroke:#4F46E5,color:#1E1B4B,stroke-width:1.5px
  classDef cData fill:#CFFAFE,stroke:#0E7490,color:#083344,stroke-width:1.5px
  classDef cSec fill:#EDE9FE,stroke:#6D28D9,color:#2E1065,stroke-width:1.5px
  classDef cExt fill:#F1F5F9,stroke:#475569,color:#0F172A,stroke-width:1.5px
  classDef cRisk fill:#FEF3C7,stroke:#B45309,color:#451A03,stroke-width:2px
  classDef cGate fill:#FEF3C7,stroke:#B45309,color:#451A03,stroke-width:2px
  classDef cDeny fill:#FEE2E2,stroke:#B91C1C,color:#450A0A,stroke-width:1.5px
  classDef cOk fill:#DCFCE7,stroke:#15803D,color:#052E16,stroke-width:1.5px
  class client cActor
  class ingress,orchestrator,rewrite,retrieve,rerank,context,generate,telemetry cApp
  class auth,policy,validate,active,verify cSec
  class search,metadata,model cPort
  style api fill:#EFF6FF,stroke:#1D4ED8,stroke-dasharray:5 4
```


## PNG preview

![PNG export — API and core component diagram](assets/03-api-components.png)
