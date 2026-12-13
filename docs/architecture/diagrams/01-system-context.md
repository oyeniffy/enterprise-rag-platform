# 1. System context (C4 level 1)

**Question answered:** Who uses the platform, what external systems does it trust, and where does the organisation's deployment sit?

**Legend:** A box is a person, the system under design, or an external system. Arrows show information flow. The dashed boundary is the deployer's Azure subscription.

```mermaid
%%{init: {'fontFamily':'DM Sans, Segoe UI, Arial, sans-serif','theme':'base','themeVariables':{'fontFamily':'DM Sans, Segoe UI, Arial, sans-serif','fontSize':'14px','primaryColor':'#DBEAFE','primaryBorderColor':'#2563A8','primaryTextColor':'#0B2A4A','lineColor':'#3B6EA5','secondaryColor':'#E0E7FF','tertiaryColor':'#F4F8FD','clusterBkg':'#F4F8FD','clusterBorder':'#93B4DB','edgeLabelBackground':'#FFFFFF','textColor':'#0B2A4A','titleColor':'#0B2A4A'}}}%%
flowchart LR
  enduser[End user]
  owner[Knowledge owner]
  quality[Quality owner]
  operator[Platform operator]
  contributor[Contributor]
  entra[Microsoft Entra ID\nOIDC and group claims]
  source[Organisation source systems\nBlob storage or direct upload]
  model[Azure OpenAI\nchat and embeddings]
  gh[GitHub repository\nCI and signed releases]
  subgraph deployment[Organisation-owned Azure subscription]
    platform[Enterprise RAG platform\nprivate corpus, citations, access control, assurance]
  end
  enduser -->|question; streamed cited answer| platform
  owner -->|upload, replace, revoke| platform
  quality -->|datasets, review, release policy| platform
  operator -->|deploy, monitor, recover, tear down| platform
  contributor -->|local run and reviewed changes| gh
  platform <-->|OIDC token and stable identity claims| entra
  source -->|source file and ACL metadata| platform
  platform -->|authorized prompt and embedding request| model
  gh -->|OIDC deployment; signed image and evaluation evidence| platform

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
  class enduser,owner,quality,operator,contributor cActor
  class entra,source,model,gh cExt
  class platform cApp
  style deployment fill:#EFF6FF,stroke:#1D4ED8,stroke-dasharray:5 4
```


## PNG preview

![PNG export — System context diagram](assets/01-system-context.png)
