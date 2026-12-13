# 7. Relational data model and index projection

**Question answered:** Which records preserve source lineage, idempotency, ACL state and evaluation reproducibility?

**Legend:** Solid lines denote foreign-key relationships. The dashed line shows the relational-to-search projection. Search is derived and rebuildable; PostgreSQL and immutable Blob objects are authoritative.

```mermaid
%%{init: {'fontFamily':'DM Sans, Segoe UI, Arial, sans-serif','theme':'base','themeVariables':{'fontFamily':'DM Sans, Segoe UI, Arial, sans-serif','fontSize':'14px','primaryColor':'#DBEAFE','primaryBorderColor':'#2563A8','primaryTextColor':'#0B2A4A','lineColor':'#3B6EA5','secondaryColor':'#E0E7FF','tertiaryColor':'#F4F8FD','clusterBkg':'#F4F8FD','clusterBorder':'#93B4DB','edgeLabelBackground':'#FFFFFF','textColor':'#0B2A4A','titleColor':'#0B2A4A','attributeBackgroundColorOdd':'#FFFFFF','attributeBackgroundColorEven':'#F4F8FD'}}}%%
erDiagram
  DOCUMENT ||--o{ DOCUMENT_VERSION : has
  DOCUMENT ||--o{ INGESTION_JOB : tracks
  DOCUMENT_VERSION ||--o{ CHUNK : contains
  DOCUMENT_VERSION ||--o{ DOCUMENT_ACL : grants
  DOCUMENT_VERSION ||--o{ INGESTION_JOB : processes
  EVAL_DATASET ||--|{ EVAL_CASE : versions
  EVAL_DATASET ||--o{ EVAL_RUN : evaluated_by
  EVAL_RUN ||--|{ EVAL_RESULT : records
  EVAL_CASE ||--o{ EVAL_RESULT : measured_for
  CHUNK }o..o{ SEARCH_INDEX_DOCUMENT : projects_to

  DOCUMENT {
    uuid document_id PK
    string org_id
    string tenant_id
    string source_id
    string external_key
    uuid active_version_id FK
    string lifecycle_state
    datetime created_at
  }
  DOCUMENT_VERSION {
    uuid version_id PK
    uuid document_id FK
    string source_sha256
    string acl_revision
    string config_fingerprint
    string embedding_fingerprint
    string source_object_uri
    string state
  }
  CHUNK {
    string chunk_id PK
    uuid version_id FK
    string tenant_id
    int chunk_ordinal
    string content_hash
    string content
    string source_location
  }
  DOCUMENT_ACL {
    uuid version_id PK, FK
    string principal_type PK
    string principal_id PK
    string acl_revision
  }
  IDENTITY_BINDING {
    uuid binding_id PK
    string issuer
    string subject_oid
    string tenant_id
    string role
    string acl_scope
    string status
  }
  INGESTION_JOB {
    uuid job_id PK
    uuid document_id FK
    uuid version_id FK
    string stage
    string idempotency_key
    string status
  }
  EVAL_DATASET {
    string dataset_id PK
    string dataset_version PK
    string content_digest
    string approval_state
  }
  EVAL_CASE {
    uuid case_id PK
    string dataset_id FK
    string dataset_version FK
    string tenant_id
    string case_key
    string risk_tag
  }
  EVAL_RUN {
    uuid run_id PK
    string git_sha
    string config_hash
    string dataset_id FK
    string dataset_version
    string model_bundle
    string prompt_version
    string evaluator_fingerprint
    int replicates
    string seed
    string status
  }
  EVAL_RESULT {
    uuid result_id PK
    uuid run_id FK
    uuid case_id FK
    int replicate
    float cost_usd
    int latency_ms
    string output_artifact_uri
    string metrics_json
  }
  AUDIT_EVENT {
    uuid event_id PK
    string tenant_id
    string event_type
    string actor_id
    string aggregate_type
    string aggregate_id
    datetime occurred_at
  }
```

`document` has a unique constraint on `(org_id, tenant_id, source_id, external_key)`. A single-tenant deployment uses a fixed `tenant_id`. The companion [index schema](../system-design.md#search-index-schema) defines filterable tenant and principal fields, version pointers, searchable text and vector dimensions.

`document_acl` holds the normalized principal set for each `acl_revision` of a version and is what the per-candidate authorization recheck reads. `identity_binding` maps a validated Entra subject to a tenant, a role and, for knowledge owners, the ACL scope they may assign. `chunk.tenant_id` is denormalized and constrained to equal the document's so repository queries can scope by tenant without a join. A version's `state` includes `superseded`.

**PNG export:** ![Relational data model ERD](assets/07-data-model.png)
