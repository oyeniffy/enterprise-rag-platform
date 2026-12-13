# 6. Evaluation and release assurance

**Question answered:** How do versioned tests become an enforceable release decision with reproducible evidence?

**Legend:** Solid arrows are evaluation data flow. A red diamond is a blocking gate. Fork CI is untrusted and receives no credentials; cloud evaluation is limited to a trusted protected workflow.

```mermaid
%%{init: {'fontFamily':'DM Sans, Segoe UI, Arial, sans-serif','theme':'base','themeVariables':{'fontFamily':'DM Sans, Segoe UI, Arial, sans-serif','fontSize':'14px','primaryColor':'#DBEAFE','primaryBorderColor':'#2563A8','primaryTextColor':'#0B2A4A','lineColor':'#3B6EA5','secondaryColor':'#E0E7FF','tertiaryColor':'#F4F8FD','clusterBkg':'#F4F8FD','clusterBorder':'#93B4DB','edgeLabelBackground':'#FFFFFF','textColor':'#0B2A4A','titleColor':'#0B2A4A'}}}%%
flowchart LR
  change[PR changes prompt, retrieval, chunking or model config]
  fork[Fork-safe CI\nMocks · contracts · deterministic tests]
  trusted[Protected trusted workflow\nOIDC only after review]
  dataset[Versioned golden and hidden holdout sets]
  runner[Evaluation runner\n3 repeats · pinned judge · deterministic checks]
  metrics[Retrieval · grounding · citations\nSafety · latency · cost]
  gate{All hard safety and\nquality gates pass?}
  report[Immutable report\nSHA · config · dataset · models · per-case results]
  promote[Canary promotion\n10% or 1,000 requests]
  rollback[Block or rollback\nexception requires dual approval]
  artifacts[SBOM · image signature\nbuild provenance · IaC scan]
  change --> fork
  fork -->|PR checks| gate
  change -->|reviewed change only| trusted
  trusted --> runner
  dataset --> runner
  runner --> metrics --> gate
  gate -->|yes| report --> artifacts --> promote
  gate -->|no or evaluator unavailable| rollback
  record[Promotion record\nappended, report stays immutable]
  promote -->|SLO and safety pass| record
  promote -->|breach| rollback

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
  class change cActor
  class fork cExt
  class trusted cSec
  class dataset,report,artifacts,record cData
  class runner,metrics cApp
  class gate cGate
  class promote cOk
  class rollback cDeny
```


## PNG preview

![PNG export — Evaluation and release assurance flow](assets/06-evaluation.png)
