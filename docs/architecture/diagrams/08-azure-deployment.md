# 8. Azure deployment topology and identity

**Question answered:** Which services are deployed into the organisation's Azure boundary, how are network zones separated, and which identity reaches each service?

**Legend:** Solid arrows are permitted data-plane flow. Dashed arrows are control-plane deployment/identity flow. The VNet boundary contains AKS and private endpoints; production endpoints are private except Service Bus Standard, which has no private endpoint and sits outside the VNet (accepted risk R1).

```mermaid
%%{init: {'fontFamily':'DM Sans, Segoe UI, Arial, sans-serif','theme':'base','themeVariables':{'fontFamily':'DM Sans, Segoe UI, Arial, sans-serif','fontSize':'14px','primaryColor':'#DBEAFE','primaryBorderColor':'#2563A8','primaryTextColor':'#0B2A4A','lineColor':'#3B6EA5','secondaryColor':'#E0E7FF','tertiaryColor':'#F4F8FD','clusterBkg':'#F4F8FD','clusterBorder':'#93B4DB','edgeLabelBackground':'#FFFFFF','textColor':'#0B2A4A','titleColor':'#0B2A4A'}}}%%
flowchart TB
  internet[Internet users]
  github[GitHub Actions\nOIDC federation]
  entra[Microsoft Entra ID\nOIDC and workload federation]
  subgraph azure[Organisation Azure subscription · one resource group per environment]
    subgraph vnet[Virtual network · private DNS · default-deny policy]
      gw[Application Gateway WAF v2]
      subgraph aks[Private AKS · Cilium · zone-spread pools]
        api[FastAPI pods\nAPI workload identity]
        worker[Ingestion workers\nworker workload identity]
        jobs[Evaluation Jobs\nevaluation identity]
      end
      pep[Private endpoints]
      pg[(PostgreSQL Flexible Server\nPITR and HA in prod)]
      search[(Azure AI Search\nprivate endpoint)]
      blob[(Blob Storage\nprivate endpoint)]
      kv[(Key Vault\nCSI + workload identity)]
      aoai[Azure OpenAI\nprivate endpoint where available]
      ac[Private Azure Container Registry]
    end
    bus[(Service Bus Standard\npublic endpoint · Entra auth only)]
    monitor[Azure Monitor\nManaged Prometheus / Grafana]
    tf[Terraform state\nprivate versioned Blob]
  end
  internet --> gw --> api
  api --> pg
  api --> search
  api --> aoai
  api --> kv
  worker --> bus
  worker --> pg
  worker --> search
  worker --> blob
  worker --> aoai
  jobs --> pg
  jobs --> blob
  jobs --> aoai
  api -. OTel .-> monitor
  worker -. OTel .-> monitor
  github -. OIDC short-lived token .-> entra
  github -. plan/apply and Helm promotion .-> azure
  entra -. user tokens and federated identities .-> aks
  aks -. pulls signed image .-> ac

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
  class internet cActor
  class github,entra,aoai,monitor cExt
  class gw cSec
  class api,worker,jobs cApp
  class pep cPort
  class pg,search,blob,kv,ac,tf cData
  class bus cRisk
  style azure fill:#F8FAFC,stroke:#94A3B8,stroke-dasharray:5 4
  style vnet fill:#EFF6FF,stroke:#2563A8,stroke-dasharray:5 4
  style aks fill:#E3EEFB,stroke:#1D4ED8
```


## PNG preview

![PNG export — Azure deployment topology](assets/08-azure-deployment.png)
