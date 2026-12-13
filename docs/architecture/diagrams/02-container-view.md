# 2. Container view (C4 level 2)

**Question answered:** What runs in the deployment, where does data live, and which provider ports separate core logic from Azure?

**Legend:** Layers are numbered in dependency order: each layer calls only layers with a higher number. A box is a deployable process, a provider port or an Azure service. An arrow means the component calls the port it points to, and each port maps to the Azure service below it. Application core code does not import Azure SDKs. All deployable services run on AKS (see [diagram 8](08-azure-deployment.md)). The view is split in two so the arrows stay readable: the query and evaluation path first, then the ingestion path.

## Query and evaluation path

```mermaid
%%{init: {'fontFamily':'DM Sans, Segoe UI, Arial, sans-serif','theme':'base','themeVariables':{'fontFamily':'DM Sans, Segoe UI, Arial, sans-serif','fontSize':'14px','primaryColor':'#DBEAFE','primaryBorderColor':'#2563A8','primaryTextColor':'#0B2A4A','lineColor':'#3B6EA5','secondaryColor':'#E0E7FF','tertiaryColor':'#F4F8FD','clusterBkg':'#F4F8FD','clusterBorder':'#93B4DB','edgeLabelBackground':'#FFFFFF','textColor':'#0B2A4A','titleColor':'#0B2A4A'}}}%%
flowchart TB
  subgraph experience[1 · Experience]
    ui[Minimal web UI]
    cli[CLI and API clients]
  end
  subgraph orchestration[2 · API and orchestration]
    api[FastAPI service\nOIDC · policy · query orchestration · SSE]
  end
  subgraph core[3 · Core services]
    query[Retrieval and generation]
    guard[Guardrails]
    eval[Evaluation runner and reporter]
  end
  subgraph ports[4 · Provider ports]
    identity[TokenValidator and SecretProvider]
    index[VectorIndex]
    meta[MetadataStore]
    model[ChatModel and Embedder]
    blob[BlobStore]
  end
  subgraph platform[5 · Azure services]
    entra[Entra ID]
    search[Azure AI Search]
    pg[PostgreSQL Flexible Server]
    aoai[Azure OpenAI]
    storage[Blob Storage]
  end
  ui --> api
  cli --> api
  api --> identity
  api --> query
  query --> guard
  query --> index
  query --> meta
  query --> model
  eval --> meta
  eval --> model
  eval --> blob
  identity --> entra
  index --> search
  meta --> pg
  model --> aoai
  blob --> storage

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
  class ui,cli cActor
  class api,query,guard,eval cApp
  class identity,index,meta,model,blob cPort
  class entra,aoai cExt
  class search,pg,storage cData
```

## Ingestion path

```mermaid
%%{init: {'fontFamily':'DM Sans, Segoe UI, Arial, sans-serif','theme':'base','themeVariables':{'fontFamily':'DM Sans, Segoe UI, Arial, sans-serif','fontSize':'14px','primaryColor':'#DBEAFE','primaryBorderColor':'#2563A8','primaryTextColor':'#0B2A4A','lineColor':'#3B6EA5','secondaryColor':'#E0E7FF','tertiaryColor':'#F4F8FD','clusterBkg':'#F4F8FD','clusterBorder':'#93B4DB','edgeLabelBackground':'#FFFFFF','textColor':'#0B2A4A','titleColor':'#0B2A4A'}}}%%
flowchart TB
  subgraph core[3 · Core services]
    coord[Ingestion coordinator]
    workers[Ingestion workers]
  end
  subgraph ports[4 · Provider ports]
    queue[JobQueue]
    blob[BlobStore]
    meta[MetadataStore]
    model[Embedder]
    index[VectorIndex]
  end
  subgraph platform[5 · Azure services]
    bus[Service Bus Standard\npublic endpoint · Entra auth only]
    storage[Blob Storage]
    pg[PostgreSQL Flexible Server]
    aoai[Azure OpenAI embeddings]
    search[Azure AI Search]
  end
  coord --> queue
  coord --> meta
  workers --> queue
  workers --> blob
  workers --> meta
  workers --> model
  workers --> index
  queue --> bus
  blob --> storage
  meta --> pg
  model --> aoai
  index --> search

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
  class coord,workers cApp
  class queue,blob,meta,model,index cPort
  class bus cRisk
  class storage,pg,search cData
  class aoai cExt
```

## PNG previews

**Query and evaluation path:**

![PNG export - Container view, query and evaluation path](assets/02-container-view-1.png)

**Ingestion path:**

![PNG export - Container view, ingestion path](assets/02-container-view-2.png)
