# 4. Ingestion sequence and state machine

**Question answered:** How does a source change become a query-visible version without duplicate work or partial publication?

**Legend:** Sequence arrows are calls/events. The state graph is per `document_version`; `published` is the only query-visible state. Colours follow the colour key in the diagrams README: green is the published state, red is failure, and slate is superseded or tombstoned.

## Worker sequence

```mermaid
%%{init: {'fontFamily':'DM Sans, Segoe UI, Arial, sans-serif','theme':'base','themeVariables':{'fontFamily':'DM Sans, Segoe UI, Arial, sans-serif','fontSize':'14px','primaryColor':'#DBEAFE','primaryBorderColor':'#2563A8','primaryTextColor':'#0B2A4A','lineColor':'#3B6EA5','secondaryColor':'#E0E7FF','tertiaryColor':'#F4F8FD','clusterBkg':'#F4F8FD','clusterBorder':'#93B4DB','edgeLabelBackground':'#FFFFFF','textColor':'#0B2A4A','titleColor':'#0B2A4A','actorBkg':'#DBEAFE','actorBorder':'#1D4ED8','actorTextColor':'#0B2A4A','actorLineColor':'#93B4DB','signalColor':'#1E3A8A','signalTextColor':'#0B2A4A','labelBoxBkgColor':'#DBEAFE','labelBoxBorderColor':'#1D4ED8','labelTextColor':'#0B2A4A','loopTextColor':'#0B2A4A','noteBkgColor':'#FEF3C7','noteBorderColor':'#B45309','noteTextColor':'#451A03','activationBkgColor':'#BFDBFE','activationBorderColor':'#1D4ED8','sequenceNumberColor':'#FFFFFF'}}}%%
sequenceDiagram
  autonumber
  actor Owner as Knowledge owner
  participant API as FastAPI
  participant Coord as Ingestion coordinator
  participant DB as MetadataStore
  participant Q as JobQueue
  participant W as Ingestion worker
  participant B as BlobStore
  participant P as Parser and chunker
  participant E as Embedder
  participant I as VectorIndex
  Owner->>API: Upload or source-change event
  API->>B: Store immutable object by SHA-256
  API->>DB: Create document/version and ACL snapshot
  API->>Coord: Discover version
  Coord->>Q: Enqueue version-scoped job (idempotency key)
  Q-->>W: Deliver at least once
  W->>DB: Claim stage lease
  W->>P: Validate, parse, structure-aware chunk
  P-->>W: Text, offsets, page ranges, chunk hashes
  W->>E: Batch embed (throttled)
  E-->>W: Vectors and model fingerprint
  W->>I: Upsert staged version with tenant and principals
  I-->>W: Indexed count and validation result
  W->>DB: Transactionally advance active_version_id (prior version becomes superseded)
  Note over DB,I: Query filters by tenant and principals in index, then validates active version in DB
  W->>Q: Complete message
```

## Version state machine

```mermaid
%%{init: {'fontFamily':'DM Sans, Segoe UI, Arial, sans-serif','theme':'base','themeVariables':{'fontFamily':'DM Sans, Segoe UI, Arial, sans-serif','fontSize':'14px','primaryColor':'#DBEAFE','primaryBorderColor':'#2563A8','primaryTextColor':'#0B2A4A','lineColor':'#3B6EA5','secondaryColor':'#E0E7FF','tertiaryColor':'#F4F8FD','clusterBkg':'#F4F8FD','clusterBorder':'#93B4DB','edgeLabelBackground':'#FFFFFF','textColor':'#0B2A4A','titleColor':'#0B2A4A'}}}%%
stateDiagram-v2
  [*] --> discovered
  discovered --> parsed: validated and extracted
  parsed --> chunked: structure and offsets retained
  chunked --> embedded: vectors match fingerprint
  embedded --> indexed: staged index count verified
  indexed --> published: DB active-version transaction
  discovered --> failed: permanent input error
  parsed --> failed: parser failure
  chunked --> failed: invalid chunk set
  embedded --> failed: quota after retry budget
  indexed --> failed: index validation failure
  failed --> discovered: operator replay after correction
  published --> superseded: newer version published
  published --> tombstoned: source deletion or revoke
  superseded --> tombstoned: source deletion or retention expiry
  discovered --> tombstoned: deleted before processing
  parsed --> tombstoned: delete wins
  chunked --> tombstoned: delete wins
  embedded --> tombstoned: delete wins
  indexed --> tombstoned: delete wins
  tombstoned --> [*]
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
  class published cOk
  class failed cDeny
  class tombstoned,superseded cExt
```


## PNG previews

**Worker sequence:**

![PNG export — Ingestion worker sequence](assets/04-ingestion-1.png)

**Document-version state machine:**

![PNG export — Document-version state machine](assets/04-ingestion-2.png)
