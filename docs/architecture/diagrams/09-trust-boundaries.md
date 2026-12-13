# 9. Trust boundaries and data flow

**Question answered:** Where can identity, document content or deployment authority cross a trust boundary, and which controls apply at each crossing?

**Legend:** Dashed boundaries mark trust transitions and are tinted by trust level: red is untrusted, amber is the public edge and the messaging endpoint, blue is the application subnet, teal is the data plane, violet is the release control plane, and slate is the model provider. Solid arrows are data flow; dotted arrows are identity/control flow. Document passages are untrusted even after indexing. Boundary D2 is the accepted exception to the private data plane: Service Bus Standard has no private endpoint, so the queue is reached on its public endpoint with Entra-only authentication and carries identifiers only (risk R1).

```mermaid
%%{init: {'fontFamily':'DM Sans, Segoe UI, Arial, sans-serif','theme':'base','themeVariables':{'fontFamily':'DM Sans, Segoe UI, Arial, sans-serif','fontSize':'14px','primaryColor':'#DBEAFE','primaryBorderColor':'#2563A8','primaryTextColor':'#0B2A4A','lineColor':'#3B6EA5','secondaryColor':'#E0E7FF','tertiaryColor':'#F4F8FD','clusterBkg':'#F4F8FD','clusterBorder':'#93B4DB','edgeLabelBackground':'#FFFFFF','textColor':'#0B2A4A','titleColor':'#0B2A4A'}}}%%
flowchart LR
  subgraph untrusted[Trust boundary A · user devices and public internet]
    user[User browser or API client\nquestion and bearer token]
    fork[Contributor fork\nuntrusted code]
  end
  subgraph perimeter[Trust boundary B · public edge]
    waf[WAF and TLS gateway\nrate limit]
  end
  subgraph app[Trust boundary C · private application subnet]
    api[FastAPI\nOIDC validation · tenant policy]
    guard[Guardrails\ncontent remains untrusted]
    worker[Ingestion workers\nparser sandbox and limits]
  end
  subgraph data[Trust boundary D · private data plane]
    search[(Search index\nACL + tenant pre-filter)]
    pg[(Metadata and ACL authority)]
    blob[(Immutable source objects)]
  end
  subgraph messaging[Trust boundary D2 · Azure messaging public endpoint]
    queue[(Service Bus Standard\nEntra auth only · identifiers only)]
  end
  subgraph provider[Trust boundary E · model provider]
    model[Chat and embedding deployment\nonly authorized bounded context]
  end
  subgraph control[Trust boundary F · trusted release control plane]
    trusted[Protected GitHub workflow\nOIDC after review]
    azure[Azure control plane\nTerraform and Helm]
  end
  user -->|TLS request| waf -->|service identity and network policy| api
  api -->|tenant + principal pre-filter| search
  api -->|active-version/ACL recheck| pg
  search -->|candidate passage IDs/text| api
  api --> guard -->|authorized evidence only| model
  user <-->|sentence-buffered cited answer| api
  blob -->|untrusted source bytes| worker
  worker -->|staged text/vector| search
  worker -->|state and provenance| pg
  worker -->|version-scoped message| queue
  fork -. no secrets / no OIDC .-> trusted
  trusted -. OIDC federation .-> azure
  azure -. least-privilege workload identities .-> app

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
  class user cActor
  class fork cDeny
  class waf,guard,trusted cSec
  class api,worker cApp
  class search,pg,blob cData
  class queue cRisk
  class model,azure cExt
  style untrusted fill:#FEF2F2,stroke:#B91C1C,stroke-dasharray:5 4
  style perimeter fill:#FFFBEB,stroke:#B45309,stroke-dasharray:5 4
  style app fill:#EFF6FF,stroke:#1D4ED8,stroke-dasharray:5 4
  style data fill:#ECFEFF,stroke:#0E7490,stroke-dasharray:5 4
  style messaging fill:#FFFBEB,stroke:#B45309,stroke-dasharray:5 4
  style provider fill:#F8FAFC,stroke:#475569,stroke-dasharray:5 4
  style control fill:#F5F3FF,stroke:#6D28D9,stroke-dasharray:5 4
```


## PNG preview

![PNG export — Trust boundaries and data flows](assets/09-trust-boundaries.png)
