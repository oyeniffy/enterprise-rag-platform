# 10. CI/CD, release and fork-safe path

**Question answered:** How do changes move from a contribution to a signed, evaluated and promoted release without exposing Azure credentials to fork code?

**Legend:** Solid arrows are CI data flow. The dotted arrow into the red box marks privileges that are explicitly denied. Promotion is blocked until evaluation and provenance artifacts exist.

```mermaid
%%{init: {'fontFamily':'DM Sans, Segoe UI, Arial, sans-serif','theme':'base','themeVariables':{'fontFamily':'DM Sans, Segoe UI, Arial, sans-serif','fontSize':'14px','primaryColor':'#DBEAFE','primaryBorderColor':'#2563A8','primaryTextColor':'#0B2A4A','lineColor':'#3B6EA5','secondaryColor':'#E0E7FF','tertiaryColor':'#F4F8FD','clusterBkg':'#F4F8FD','clusterBorder':'#93B4DB','edgeLabelBackground':'#FFFFFF','textColor':'#0B2A4A','titleColor':'#0B2A4A'}}}%%
flowchart LR
  fork[Fork pull request]
  repo[Protected repository branch]
  safe[Unprivileged CI runner\nread-only token]
  checks[Lint · type · unit · contracts\nmock evaluation · safety fixtures]
  review[Maintainer review and approval]
  build[Trusted build\nimmutable image digest]
  scan[SBOM · dependency/image/IaC scan\nprovenance and signature]
  eval[Protected full evaluation\npinned dataset, model and prompt]
  gate{Evaluation and\nsecurity gates pass?}
  deploy[OIDC to Azure\nTerraform/Helm promotion]
  canary[10% canary\nSLO and safety watch]
  release[Signed release and evidence bundle]
  deny[No secrets · no cache sharing\nno Azure federation]
  fork --> safe --> checks
  checks -->|checks only| review
  fork -. denied cloud credentials .-> deny
  review --> repo --> build --> scan --> eval --> gate
  gate -->|no| review
  gate -->|yes| deploy --> canary
  canary -->|healthy| release
  canary -->|breach · rollback prior digest| deploy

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
  class fork cActor
  class safe,checks cExt
  class repo,review,deploy,canary cApp
  class build,scan,eval cSec
  class gate cGate
  class release cOk
  class deny cDeny
```


## PNG preview

![PNG export — CI/CD and release path](assets/10-cicd.png)
