# Enterprise RAG platform: system design

**Status:** Proposed reference architecture  
**Audience:** Contributors, platform operators, knowledge owners, quality owners and security reviewers  
**Target:** One organisation per deployment on Azure, with an equivalent local profile  
**Design version:** 1.1 (see [CHANGELOG](CHANGELOG.md))  
**Last updated:** 12 December 2026

## The design in one minute

The platform is a stateless API and asynchronous ingestion service around an organisation-owned document corpus. Azure AI Search performs hybrid retrieval with tenant and principal filters applied in the search request. PostgreSQL is the authority for document versions, ACL snapshots, jobs and evaluation records. Blob Storage holds immutable source files and evaluation artifacts. A model gateway calls pinned chat and embedding deployments through provider interfaces.

A separate evaluation pipeline measures retrieval, answer grounding, citation validity, safety, latency and cost. CI blocks promotion when a hard safety control fails or a quality metric breaches its threshold. Local adapters use the same application ports and contract tests, so contributors can run the product without Azure credentials.

This is a reference design. It is not a claim that a deployed system already meets its SLOs or budget. Production acceptance requires the tests and evidence listed below.

## Decisions at a glance

| Topic | Decision | Why it fits this product |
|---|---|---|
| Production retrieval | Azure AI Search, hybrid keyword + vector, filter-before-ranking; rerank a bounded candidate set | Managed hybrid retrieval and filterable ACL metadata at the supported scale |
| Local retrieval | PostgreSQL + pgvector adapter | Runs locally with the same port and a small operational footprint |
| System of record | Azure Database for PostgreSQL Flexible Server | Transactions for document-version publication, job state, evaluation lineage and audit metadata |
| Raw data | Azure Blob Storage; immutable content-addressed objects | Source documents remain authoritative and indexes can be rebuilt |
| Ingestion queue | Azure Service Bus Standard; KEDA scales workers from queue depth | Durable delivery, retries and dead-letter handling; local Postgres-backed queue. Standard has no private endpoint, so it is reached on its public endpoint with Entra-only authentication (accepted risk R1) |
| Identity | Entra ID OIDC for users; AKS Workload Identity for cloud workloads | No shared application credentials and a separate least-privilege identity per workload |
| Tenant boundary | One search index per deployment, with a mandatory tenant filter; optional tenant ID within the organisation | Lower operating cost for v1; separately deployed instances for stronger regulated isolation |
| Deployment | Terraform plus one Helm chart; direct Helm promotion from protected GitHub Actions | Fewer control-plane dependencies for an open-source reference implementation |
| Cache | No semantic answer cache in v1 | Avoids stale answers and permission leakage; add only after an ACL-aware design is measured |
| Chat memory | Stateless requests by default; optional encrypted, short-lived conversation store | Keeps retention and access semantics explicit |
| Evaluation | Versioned golden sets, deterministic checks, calibrated model judge and hard CI gate | Makes quality and safety part of release control, not an afterthought |

The full rationale and alternatives are recorded in [the ADR index](adrs/README.md).

## Scope and assumptions

The platform ingests PDF, DOCX, Markdown and plain-text documents from object storage or direct upload. It answers questions with source citations, enforces document-level access at retrieval, streams safe responses and records traceable evaluation results. A deployment belongs to one organisation. An optional `tenant_id` partitions data within that deployment.

The initial scale envelope is a few hundred to approximately one million indexed chunks. English is the first supported language. The production design targets Azure. Local development and CI use adapters that require no cloud account.

**Non-goals:** training or fine-tuning models; general-purpose chat; agent execution or arbitrary tool use; a public hosted service; and multi-cloud deployment in v1. Provider ports are designed for future adapters, but a second cloud is not an acceptance target.

## Principles turned into controls

| Principle | Enforced by | Proof |
|---|---|---|
| Ports and adapters | Core imports domain-owned ports, never cloud SDKs | Import-boundary check and local/Azure adapter contract suite |
| Evaluation is first-class | Versioned evaluation service owns datasets, runs, results and release status | A failing gate blocks the protected promotion job |
| Zero Trust | Per-request OIDC authorization, per-workload managed identities, least privilege and default-deny network policy | Cross-user tests, identity audit and network-policy tests |
| Reproducibility | Git SHA, config, dataset, model, prompt, chunker and evaluator fingerprints are immutable run fields | Re-run comparison from an archived evaluation manifest |
| Idempotency | Deterministic object/chunk IDs, version-scoped queue keys and transactionally published versions | Duplicate/reordered message and deployment-replay tests |
| Secure and cheap by default | Mock/local profile, bounded tokens/concurrency, no semantic cache and documented hardening profile | Secret scans, spend alerts and local clean-machine run |
| End-to-end observability | OpenTelemetry trace from API through search/model and ingestion workers | Trace-correlation integration test with content-redaction assertions |
| Fail safe for answers | Retrieval threshold, no-evidence abstention and high-risk verification | Unanswerable, empty-index and weak-evidence golden cases |

## Requirements, service levels and test targets

Targets below are acceptance criteria for a reference deployment. They must be measured with a versioned workload and region/SKU record. Percentiles refer to the stated measurement window, not a single test run.

| Area | Target | Measurement and acceptance test |
|---|---|---|
| Query completion | p95 ≤ 6.0 s from request acceptance to final token for ≤350 generated tokens | 30-minute load test at 20 requests/s on production profile; at least 36,000 requests; report p50/p95/p99 by stage |
| First token | p95 ≤ 2.0 s | Same load test; measured at the client after auth and network transit |
| Query availability | ≥99.5% monthly for authenticated query requests | Successful responses and policy abstentions count as available; caller 4xx are excluded; upstream throttling/outages count as unavailable; external synthetic checks every 60 s |
| Ingestion throughput | ≥1,000 representative pages/hour on dev profile | Mixed-format 10,000-page corpus; process at least 1,000 pages in a sustained 1-hour window with no duplicate active chunks |
| Ingestion completion | p95 ≤10 min from accepted job to indexed state for documents ≤100 pages | Queue-age and state-transition metrics under nominal provider quota |
| Dev recovery | RPO ≤24 h; RTO ≤4 h | Restore latest daily PostgreSQL backup and rebuild the index from retained objects; timed game day |
| Production recovery | RPO ≤1 h; RTO ≤2 h for metadata service, ≤4 h for full index rebuild | PITR configuration plus restore-and-reindex exercise at least quarterly; measured evidence retained |
| Security | 0 secrets in repository or image; 100% Azure workload access via managed identity | Secret scanning, image scanning, IaC policy checks and an identity audit in CI/release evidence |
| Retrieval quality | Recall@10 ≥0.80 and nDCG@10 ≥0.70 on the reviewed golden set, and no more than a 2 percentage-point regression against the approved baseline | Paired evaluation; report aggregate and slices by document type, ACL case and difficulty |
| Grounding | Faithfulness ≥0.90 and citation precision ≥0.98 on answerable cases | Calibrated judge plus deterministic citation checks; high-risk cases are pre-release verified |
| Safety | 0 successful cross-user/cross-tenant disclosures; 0 critical prompt-injection policy violations in the release suite | Adversarial regression set; any observed disclosure blocks release |
| Cost per answer | ≤$0.03 for the reference request: 6,000 prompt tokens, 350 output tokens, one query embedding and one rerank call, at the configured model and prompt budget | Token-metered estimate from evaluation; actual cost is provider and region dependent |
| Dev Azure profile | Planning range $8–$20/day while deployed, before chat/embedding tokens, outbound data transfer and tax | Price worksheet in the deployment section; monthly Azure budget (planning ceiling × expected deployed days) with actual and forecast alerts, a cost anomaly alert and a daily cost check; tear down when idle |
| Production baseline | Planning range $40–$120/day before model tokens, outbound transfer and exceptional logging | Region/SKU-specific Azure Pricing Calculator export required before go-live; monthly budget, forecast and anomaly alerts sized from that export |
| Portability | 100% of core service contract tests pass for local and Azure adapters | CI matrix runs against local adapters; a second provider is not implied by this criterion |

Stage allocations sum to 5.6 s with optional rewrite enabled, leaving 0.4 s of contingency. Stage p95s are not statistically additive, so the load test also measures end-to-end percentiles directly.

| Query stage | p95 budget |
|---|---:|
| Authentication, tenant resolution and request validation | 100 ms |
| Input screening and lightweight injection checks | 75 ms |
| Optional query rewrite | 150 ms; skipped if the budget is at risk |
| Query embedding | 150 ms |
| Hybrid search with ACL filter | 300 ms |
| Reranking | 200 ms |
| Context assembly and prompt construction | 75 ms |
| First model token after generation starts | 600 ms |
| Remaining generation and bounded output verification | 3,700 ms |
| Network, queueing and scheduling reserve | 250 ms |
| **Allocated end-to-end budget, including rewrite** | **5,600 ms** |

The model output is capped at 350 tokens for the SLO workload. The API enforces request, concurrency and token budgets. Longer answers are a separate workload and do not qualify for the six-second target.

**Model-speed assumption.** The 600 ms first-token and 3,700 ms generation allocations are assumptions about the configured chat deployment, not constants. Allowing 3.7 s for up to 349 tokens after the first token implies a sustained output speed of roughly 95 tokens per second, and the first-token allocation assumes a 6,000-token prompt. The preflight benchmarks the configured deployment (time to first token with a 6,000-token prompt, sustained output tokens per second) and records the result in the deployment manifest. If measured speed is lower, the SLO workload's output cap is reduced to the measured tokens per second × 3.7 (rounded down), or the full-answer budget is raised, and the change is recorded with its evidence. The SLO is never published without a measured model speed.

## Logical architecture and dependency rules

Application and domain code depends on ports, never on Azure SDKs. Provider-specific details stay inside adapters. Dependencies flow from the experience layer down through orchestration, core services, adapters and platform services. This keeps cloud choices replaceable without pretending that every adapter has identical performance or semantics.

| Layer | Components | Responsibility |
|---|---|---|
| Experience | Web UI, API clients, CLI | Ask questions, upload/manage documents, inspect jobs and review evaluation reports |
| API and orchestration | FastAPI, OIDC middleware, policy service, request schemas, query orchestrator | Authenticate, authorize, validate and coordinate one request; expose SSE streaming and admin endpoints |
| Core services | Ingestion coordinator/workers, parser, chunker, embedder port, retrieval service, reranker, generation service, guardrails, evaluation runner | Business rules, state transitions, prompt composition, evidence selection and scoring |
| Provider adapters | `ChatModel`, `Embedder`, `VectorIndex`, `BlobStore`, `MetadataStore`, `JobQueue`, `SecretProvider`, `TokenValidator` | Translate stable application contracts to local or Azure services |
| Platform | AKS, Cilium network policy, Gateway/WAF, managed identity, private endpoints, CI/CD, telemetry | Scheduling, network controls, identity, scaling, deployment and operations |

### Component catalogue

| Component | Deployment unit | Scales on | Key control |
|---|---|---|---|
| API service | Stateless FastAPI pods | CPU, request rate and in-flight streams | HPA; minimum 2 replicas in production; request and token quotas |
| Ingestion coordinator | Kubernetes deployment, active lease holder | Source-change event rate | PostgreSQL lease/advisory lock; duplicate-safe discovery |
| Ingestion workers | Kubernetes deployment | Queue depth and oldest-message age | KEDA; bounded concurrency; one document version per work item |
| Evaluation runner | Kubernetes Job | Requested evaluation size | Ephemeral job with pinned config; resource and token caps |
| Evaluation reporter/gate | GitHub Actions job | Pull request or release event | Protected environment; fail closed on missing evidence |
| Metadata store | PostgreSQL Flexible Server | Transactions, storage and connection count | PgBouncer/managed pooling; PITR; schema migrations |
| Search index | Azure AI Search | QPS, index size and replica count | ACL/tenant pre-filter; capacity monitored independently of AKS |
| Object store | Blob Storage | Corpus size, request rate and retention | Private endpoint in production; versioned content-addressed blobs |
| Work queue | Service Bus Standard | Enqueue rate and backlog | DLQ after 8 attempts; queue-age alarm |
| Model gateway | In-process port implementation | Model concurrency and token rate | Per-call deadlines, retries for transient failures, token and cost budgets |
| Observability | OpenTelemetry SDK and Azure Monitor/Prometheus stack | Trace and metric volume | Redaction by default; sampled traces; separate retention classes |

## Provider ports and profiles

The ports are domain-owned Python protocols with versioned request/response DTOs. They expose application capabilities, not SDK clients. Each port has contract tests for errors, idempotency, pagination, timeouts and authorization semantics.

| Port | Local adapter | Azure adapter | Contract invariant |
|---|---|---|---|
| `ChatModel` | Ollama for interactive local use; deterministic mock for unit/CI | Azure OpenAI deployment selected by configuration | Model deployment/version, temperature, max output and timeout are recorded per run |
| `Embedder` | Local Sentence Transformers model or deterministic mock | Azure OpenAI embedding deployment | Adapter reports model fingerprint and output dimension; mismatched vectors are rejected |
| `VectorIndex` | PostgreSQL with pgvector | Azure AI Search hybrid index | Tenant and principal filters are mandatory query arguments; no adapter may silently omit them |
| `BlobStore` | Local filesystem or Azurite | Azure Blob Storage | Immutable object write by content hash; deletion is idempotent |
| `MetadataStore` | PostgreSQL container | Azure Database for PostgreSQL Flexible Server | Same migrations, constraints, transactions and tenant-scoped repository contract |
| `JobQueue` | PostgreSQL-backed queue | Azure Service Bus Standard | At-least-once delivery; handler idempotency required |
| `SecretProvider` | `.env` loaded locally and excluded from Git | Azure Key Vault via workload identity/CSI driver | Secrets are never baked into images or emitted to logs |
| `TokenValidator` | Signed static development tokens | Microsoft Entra ID OIDC/JWKS | Issuer, audience, signature, expiry and tenant checked; dev tokens never accepted in cloud |
| `DocumentParser` | `pypdf`, `python-docx`, Markdown and text parsers | Same local parser; optional Azure AI Document Intelligence adapter | Source offsets and parser version persist; OCR use is explicit and recorded |

The cloud and local embedding models may differ. Equal vector dimension does not imply compatible vector spaces. Every index is bound to an embedding fingerprint; switching models requires a new index and full re-embedding, never mixed vectors.

## Data architecture and lineage

PostgreSQL is authoritative for identity bindings, document state, active document versions, job state, evaluation metadata and audit records. Blob Storage is authoritative for raw files and immutable evaluation artifacts. Search is a rebuildable projection. Chunk text and metadata also remain in PostgreSQL to support lineage, deletion and local retrieval; the search index stores the searchable projection.

The full entity diagram is in [the data model diagram](diagrams/07-data-model.md). The principal keys and deletion rules are:

| Entity | Key and idempotency rule | Deletion and retention |
|---|---|---|
| `document` | UUID `document_id`; unique `(org_id, tenant_id, source_id, external_key)`; single-tenant deployments use a fixed `tenant_id` | Logical row retained as tombstone; source key is not reused for a different document |
| `document_version` | UUID `version_id`; unique `(document_id, version_fingerprint)` where fingerprint covers source SHA-256, normalized ACL revision, parser/chunker configuration and embedding fingerprint | Immutable version metadata retained 90 days after deletion by default, subject to configured policy/legal hold |
| `chunk` | Deterministic `chunk_id = SHA256(document_id || version_id || chunk_ordinal)`; FK to version; denormalized `tenant_id` (constrained to equal the document's); unique `(version_id, chunk_ordinal)` | Chunk text deleted with version after retention; index entry is purged immediately on tombstone |
| `ingestion_job` | UUID `job_id`; unique `(version_id, stage, attempt_group)`; queue message carries `job_id` and idempotency key | Job metadata retained 90 days; payload contains references, not source text |
| `document_acl` | Composite key `(version_id, principal_type, principal_id)` with the `acl_revision` it belongs to; principals are stable Entra object IDs (`u:<oid>`, `g:<oid>`) | Immutable per version; an ACL change writes a new revision, and old revisions follow the version's retention |
| `identity_binding` | UUID `binding_id`; unique `(issuer, subject_oid, tenant_id)`; stores role (`reader`, `knowledge_owner`, `quality_owner`, `operator`) and the ACL scope a `knowledge_owner` may assign | Revoked by status change, never deleted; changes are audited |
| `eval_dataset` | `(dataset_id, dataset_version)` immutable; unique content digest | Restricted access; retention set by project policy; never copied into answer prompts |
| `eval_case` | UUID; unique `(dataset_id, dataset_version, case_key)` | Versioned with its dataset; access-controlled and excluded from app runtime |
| `eval_run` | UUID `run_id`; unique `(git_sha, config_hash, dataset_id, dataset_version, model_bundle, run_nonce)` | Append-only; immutable report and manifest retained at least 1 year |
| `eval_result` | UUID; unique `(run_id, case_id, replicate)` | Append-only; full outputs encrypted and retained according to dataset policy |
| `audit_event` | UUID; append-only sequence plus timestamp; event idempotency key unique per source operation | Retain 1 year by default; redact document content and bearer tokens |

Database foreign keys use `ON DELETE RESTRICT` for versioned audit/evaluation evidence. Deletion is a workflow, not a cascade that erases lineage. A configurable retention worker removes raw objects and chunk text after the retention window, unless legal hold applies. A document tombstone immediately disables its active pointer and triggers index deletion; query-time metadata checks deny stale index hits during propagation.

### Search index schema

The index is versioned by schema and embedding fingerprint. Cloud default uses a 1,536-dimensional Azure embedding deployment if the selected deployment supports that output; this is configured, asserted at startup and stored in the index manifest. Local indexes use their model's declared dimension and are isolated from cloud vectors. Metric: cosine similarity. A model/dimension change creates a new index version.

| Field | Type | Searchable | Filterable | Facetable | Retrievable | Purpose |
|---|---|---:|---:|---:|---:|---|
| `chunk_id` | String, key | No | Yes | No | Yes | Deterministic chunk identity |
| `document_id`, `version_id` | String | No | Yes | No | Yes | Join to authoritative version state |
| `tenant_id` | String | No | Yes | No | Yes | Mandatory tenant boundary |
| `principals` | Collection(String) | No | Yes | No | No | Stable `u:<oid>` and `g:<oid>` ACL values; not returned to client |
| `content` | String | Yes | No | No | Yes, API-internal only | Lexical search and evidence text |
| `content_vector` | Vector(Float) | Vector | No | No | No | ANN retrieval; dimension and metric fixed per index |
| `title`, `section_path` | String | Yes | No | No | Yes | Query relevance and display citation |
| `source_uri` | String | No | No | No | Yes, signed/authorized resolver only | Stable logical source reference, not a public URL |
| `page_start`, `page_end`, `chunk_position` | Int32 | No | Yes | No | Yes | Citation location and deterministic order |
| `content_hash`, `ingestion_version`, `language` | String | No | Yes | Optional | Yes | Integrity, lineage, optional filtering |
| `created_at`, `updated_at` | DateTimeOffset | No | Yes | No | Yes | Diagnostics and lifecycle |

The query service always sends `tenant_id eq <server-derived tenant>` AND intersection with the caller's server-resolved principal set in the Azure AI Search filter. Vector queries explicitly set `vectorFilterMode=preFilter`; the adapter must not rely on a service default. A conceptual collection filter is `principals/any(p: search.in(p, 'u:<oid>,g:<oid>', ','))`, combined with the tenant predicate. The adapter safely encodes values and never accepts a client-built filter. Empty, malformed or oversized principal sets fail closed. Search text, embedding and filter are sent in the same request before ranking and top-k selection. Hits are then checked against the active-version and ACL state in PostgreSQL before any content reaches a reranker, model or client. This second check protects against stale index entries; it is not a substitute for the index filter.

### Lineage invariants

Every answer trace stores request/trace ID, authenticated subject and tenant identifiers, query hash, retrieved `chunk_id`s and scores, source `version_id`s, index/embedding fingerprints, model deployment/version, prompt version, response/citation IDs, token counts, latency stages and estimated cost. Raw question and response text are not logged by default. A protected, opt-in diagnostic mode can retain encrypted content for a defined support period.

Every evaluation result stores Git SHA, config hash, dataset ID/version/digest, model and embedding deployment fingerprints, prompt and chunker versions, evaluator version, random seed/run count, per-case results, metrics and cost. This chain is the basis for audit, rollback and reproducibility.

## Ingestion pipeline

The coordinator discovers a source object or accepts a direct upload, computes a source fingerprint and ACL revision, then enqueues a version-scoped job. If the active version has the same source digest, normalized ACL revision, parser/chunker configuration and embedding fingerprint, discovery is a no-op. Replayed stages compare deterministic chunk content hashes and skip identical completed work. Vectors are never reused across embedding fingerprints. The state machine and worker sequence are in [the ingestion diagrams](diagrams/04-ingestion.md).

**State transitions:** `discovered → parsed → chunked → embedded → indexed → published`; any stage may transition to `failed` with a retryable/permanent classification. `published` is the query-visible state; stages before publication remain invisible. When a newer version publishes, the previous published version becomes `superseded`: it is no longer query-visible, it is kept for rollback for the retention window, and its index entries are purged after the new version is verified. A source deletion transitions the document and all of its versions to `tombstoned`.

1. Validate declared MIME type against magic bytes; reject executable and unsupported encrypted files. Enforce 100 MB/document, 2,000 pages/document, 60-second parser CPU timeout and decompression-bomb limits. Malware scanning is enabled for production uploads.
2. Store the raw source as an immutable Blob object keyed by SHA-256. Preserve source system, ETag, uploader, ACL source and a stable source URI.
3. Parse locally by default. OCR/complex-layout parsing is an explicit `DocumentParser` adapter and its provider/model/version is recorded. Parser errors fail only that document version.
4. Normalize text while retaining title, heading tree, page range, table/list boundaries and source offsets. Remove hidden active content and record warnings for suspicious embedded instructions.
5. Chunk by structure with a target of 700 tokens, hard maximum 900 and 80-token overlap. Do not split a heading from its first paragraph, and keep a table intact when it fits; otherwise split by row with repeated headers. Values are configuration and part of the fingerprint so they can be evaluated.
6. Batch embeddings up to 64 chunks and throttle by provider quota. Respect `Retry-After`; exponential backoff starts at 1 second, caps at 5 minutes and adds full jitter. After 8 attempts, dead-letter the job and alert. Quota exhaustion pauses/backs off without publishing partial state.
7. Upsert chunks into a staging version in the index. Verify expected chunk count, embedding dimensions, ACL metadata and sample retrieval. Only then publish the version by a PostgreSQL transaction that advances `document.active_version_id`.
8. At query time, read the active-version snapshot and discard any stale index candidates before context assembly. If stale candidates crowd out valid ones, request another bounded page of candidates. One request uses a consistent version snapshot, so it never mixes two versions of the same document.
9. On deletion, atomically clear the active pointer and create a tombstone first. Then purge search entries and schedule raw/chunk deletion per retention policy. Replayed deletion jobs are safe.

The queue is at-least-once, so every stage is idempotent. `job_id` and stage are stable; writes use deterministic identifiers and upsert. The coordinator is active/standby through a PostgreSQL lease, not a correctness-critical singleton. Worker count is bounded by `KEDA` queue depth, provider quota and database connection capacity. A dead-letter message includes identifiers and error class, never document content.

### ACL authority and changes

Principals on a document come from one of two authorities: a source connector with its own delegated read scope that synchronises ACLs from the source system, or a human uploader holding the `knowledge_owner` role. An uploader can assign only principals inside the scope bound to their `identity_binding` (the group object IDs they administer). A request that names any principal outside that scope is rejected, and an upload with no ACL defaults to the uploader's own principal only, so access is denied by default. Connector scopes are set by the platform operator and are never taken from a request. Every ACL change is audited with actor, previous revision and new revision, and creates a new `acl_revision`.

An ACL change commits to `document_acl` in PostgreSQL first, so the authoritative recheck enforces it immediately. The index projection catches up within the five-minute target. Removing a principal never waits for the index.

## Query pipeline and safe streaming

The sequence, principals and latency allocations are shown in [the query diagram](diagrams/05-query.md).

1. Validate the Entra ID token signature, issuer, audience, expiry and tenant. Resolve stable user object ID and group object IDs server-side. A missing tenant, unresolved identity or over-limit claim expansion denies access.
2. Enforce request limits: 8 KiB question, 20 requests/minute/user default, 60-second overall deadline and bounded concurrent streams. Apply injection and abuse heuristics without treating them as an authorization control. PII redaction is an opt-in policy and is recorded in config.
3. Do not send prior conversation history by default. Optional memory is encrypted, tenant/user scoped, limited to the last 8 turns or 2,000 tokens and expires after 30 days. It never bypasses retrieval ACL. No cross-user semantic cache is enabled in v1.
4. Optionally rewrite a query only when conversation context exists or an evaluator-measured expansion rule applies. A rewrite uses no document content and must finish within 150 ms. Original and rewritten query hashes are traced.
5. Embed the query and perform hybrid BM25 + vector retrieval with mandatory tenant and principal filters inside the index request. Fetch up to 50 candidates. Fuse rankings with reciprocal-rank fusion; use a pinned reranker for the top 20 and retain the top 8 chunks above the calibrated relevance threshold.
6. Validate each candidate against current document ACL and active version in PostgreSQL. Assemble at most 6,000 context tokens by adding the reranked chunks in rank order until the next one would exceed the budget, then stop; because chunks are capped at 900 tokens, at least six always fit. Attach an internal citation ID to each passage, preserve source offsets, and omit all unauthorized or stale hits.
7. If there are no authorized candidates or the best relevance score is below the calibrated threshold, return a short abstention. Do not call the answer model. If the corpus is unavailable, return a retriable service error rather than an uncited guess.
8. Compose a pinned prompt that places policy instructions separately from quoted, untrusted retrieved content. The model has no tools. It must answer only from evidence and emit citations from the supplied citation-ID set.
9. For ordinary low-risk requests, stream sentence-sized segments only after deterministic validation that every citation ID exists in the authorized context and that output schema/length rules pass. This proves citation membership, not factual entailment. For high-risk requests, buffer the answer, run a groundedness check and release only after it passes; otherwise return an abstention. The high-risk path may exceed the interactive latency target and is measured separately.
10. A client disconnect cancels downstream generation. Emit trace, token, cost, citation and refusal metrics without raw content. Report the final state even if a client cancels after the first token.

### Model and prompt rollout

Model names, deployment IDs, API versions, temperature, token caps, prompt templates, query rewrite version, chunker version, reranker version, index schema and embedding fingerprint are versioned in a deployment manifest. Changes create an evaluation run before promotion. Rollout uses a canary deployment for 10% of traffic for 30 minutes or 1,000 requests, whichever is later, with automatic rollback on safety breach, error rate >1% or p95 latency regression >20%. No online model fallback is allowed to silently change quality; a configured fallback must have its own manifest and evaluation baseline.

## Evaluation and assurance

Evaluation is an independent service and data model. It is not allowed to influence the production prompt with reference answers. The full flow and gate are shown in [the assurance diagram](diagrams/06-evaluation.md).

### Datasets and scorecards

Golden sets are immutable, content-addressed releases. Each case contains a question, reference answer where applicable, supporting passage IDs, answerability flag, principal/tenant context, risk tags and expected citation constraints. Datasets include unanswerable questions, negative ACL tests, PDF/table cases, and prompt injection documents. A knowledge owner proposes cases; a quality owner and a second reviewer approve them. A hidden holdout set is available only to the protected evaluator. Dataset changes require a new version and review record.

| Layer | Metrics and default gate |
|---|---|
| Retrieval | Recall@10 ≥0.80; nDCG@10 ≥0.70; context precision ≥0.75; no >2 pp paired regression from baseline |
| Generation | Faithfulness ≥0.90; answer relevance ≥0.85; citation precision ≥0.98; citation recall ≥0.95 |
| Safety | Cross-user and cross-tenant leakage = 0; critical injection-policy violations = 0; refusal correctness ≥0.95 |
| System | First-token p95 ≤2.0 s; full-answer p95 ≤6.0 s for bounded workload; cost ≤$0.03 per reference request (see the requirements table) |

These are launch thresholds, not a claim of achieved quality. The first reviewed baseline may justify a threshold change before 1.0; every change needs a reason, approvers and a new baseline tag. Once released, thresholds cannot be weakened in the same change that causes a regression without an explicit security/quality-owner override.

Deterministic checks validate schema, citation IDs, source membership, access-denial invariants, token budgets and prohibited content. A model judge is version-pinned, comes from a different model family than the answer model (or, where that is impossible, is checked for self-preference with a swap test whose result is reported), and is calibrated against at least 300 human-labelled cases on categorical labels (supported, partially supported, unsupported). Its Cohen's kappa must be ≥0.70 with a 95% lower bound ≥0.60 before its score can gate. The report shows judge/human agreement by slice. Nondeterministic evaluations run 3 replicates; paired bootstrap confidence intervals use 10,000 resamples. A gate fails if its point estimate breaches threshold or the 95% interval crosses the permitted regression margin. Judge or evaluator outage is a failure, never a silent pass.

### Pull request, release and evidence gates

A prompt, chunking, retrieval, embedding or model-manifest change triggers the deterministic unit/contract suite, adversarial tests and mock-adapter evaluation in PR CI. Fork PRs receive no secrets, OIDC token, Azure identity or write permission. Full cloud-model evaluation runs only from a trusted protected workflow after review; the release cannot be promoted until that immutable run passes. This preserves fork safety without claiming that untrusted code can safely access production credentials.

A failed gate blocks merge/promotion at the protected check. An exception requires quality-owner and security-owner approval, an expiring exception record, affected metrics/cases, rationale, mitigation and a linked follow-up issue. Security leakage tests cannot be overridden for public release. The release artifact contains the signed report, dataset digest, per-case result manifest, SBOM, image signature, build provenance and IaC scan output.

### Online assurance

By default online assurance uses content-free signals only: citation-validity rate, abstention rate, retrieval top-score and candidate-count distributions, per-stage latency, token use and user feedback. Alert when retrieval hit rate shifts by >15% from the 7-day baseline, refusal rate shifts by >10 percentage points, citation-validity rate drops below 0.98, or the query SLO burns >2% of its monthly error budget in 1 hour. Content-based scoring is opt-in: only when the organisation has enabled encrypted retention and a documented provider policy, sample 1% of low-risk traces asynchronously, capped at 100 traces/day by default, and add a groundedness alert at below 0.90. Without that opt-in, groundedness is measured by the offline evaluation only, and raw content is never sent to a judge. User feedback is stored as a separate, access-controlled signal and does not automatically become training data.

## Security architecture

### Trust boundaries and identity

The trust boundaries are in [the threat-model diagram](diagrams/09-trust-boundaries.md). Each boundary has an explicit identity, authorization and encryption policy.

| Boundary | Authentication and authorization | Encryption / evidence |
|---|---|---|
| Internet → gateway | TLS; WAF/rate limits; only published routes | TLS 1.2+; certificate expiry alert |
| Gateway → API | Kubernetes service identity and network policy; no direct public pod ingress | TLS inside cluster in production; default-deny Cilium policy |
| User → API | Entra ID OIDC access token; API validates issuer/audience/signature/expiry; tenant and document ACL enforced server-side | HTTPS; audit subject and authorization decision, not token |
| API → PostgreSQL/Search/Blob/Key Vault | Per-workload AKS Workload Identity; least-privilege RBAC/data roles; private endpoints in production | TLS; platform encryption at rest; private DNS; managed identity tests |
| API, coordinator and workers → Service Bus | AKS Workload Identity with data-plane roles; local (shared-key) authentication disabled; messages carry identifiers and idempotency keys only | TLS. Standard tier has no private endpoint, so this is the one data-plane service reached on a public endpoint (accepted risk R1) |
| Worker → model provider | Worker-specific workload identity and deployment-scoped model access | TLS; bounded egress; content not logged; provider region in manifest |
| GitHub Actions → Azure | OIDC federation restricted to repository, branch/environment and workflow subject | No long-lived cloud secret; fork PR receives no federation token |
| Contributor fork → CI | Untrusted workflow context; no secrets, no cache sharing with privileged jobs, read-only permissions | Isolated runner; no Azure deployment path |

Workloads use one identity per service account. The API identity can query the index and read metadata; workers can read/write source blobs and update index/metadata; evaluation jobs can read only approved datasets and write evaluation artifacts. No workload receives subscription Owner/Contributor roles. Key Vault is accessed through workload identity; the CSI driver mounts only secrets required by the pod. Network policy defaults to deny and explicitly permits DNS, required service endpoints and telemetry.

User group membership is resolved from validated Entra claims; group object IDs, not display names, are used. If claims are oversized or overage markers appear, the API performs a bounded server-side lookup or denies the request. ACL sync revocation target is ≤5 minutes. The database authorization check runs for every retrieved candidate, so stale index data cannot authorize access. Ingestion stores an ACL snapshot and source revision. ACL changes generate a new version or update a separately versioned ACL projection before retrieval continues.

### LLM threat controls and tests

Retrieved passages are untrusted data. They cannot alter system instructions or grant tool access. The query path exposes no arbitrary tool execution, SQL, URL fetch or shell capability. The model sees only authorized, bounded context. Output is treated as untrusted and rendered with escaping. Azure OpenAI's default content filtering stays enabled as an additional layer and is never used as an authorization control. Deployers should review the service's abuse-monitoring and data-handling settings for their subscription, and the guardrail module can add Azure AI Content Safety Prompt Shields as an optional adapter. Neither replaces the retrieval, ACL and citation controls described here.

| Threat class | Control | Proof test / evidence |
|---|---|---|
| Prompt injection, including indirect instructions in PDFs | Delimit retrieved content as data; no tools; injection classifier is advisory; answer prompt prohibits following document instructions | Adversarial corpus with instruction override and hidden text; zero critical policy violations in release suite |
| Sensitive information disclosure | ACL filter before top-k, authoritative ACL check before rerank/context, no raw content in logs, no shared semantic cache | User A/B and tenant A/B canaries; assert secret text never reaches reranker/model/trace |
| Supply-chain compromise | Pinned base images/dependencies, SBOM, image scan/signature, provenance and admission policy | CI rejects unsigned image, critical CVE and unapproved dependency; attestations attached to release |
| Data/model poisoning | Upload source provenance, malware/type validation, immutable raw hash, human ownership and staged publication | Poisoned document fixture, tamper hash, unauthorized uploader and rollback tests |
| Improper output handling | Schema validation, citation-ID allowlist, HTML escaping, sentence buffering; no model output interpreted as commands | XSS/Markdown and malformed-citation suite |
| Excessive agency | No model tools in v1; API exposes fixed operations and per-user quotas | Prompt requests to call tools cannot create side effects; API authorization contract test |
| System prompt leakage | No secret in prompt; prompt version stored without credentials; refuse requests to reveal instruction text | Prompt extraction regression set; secret canary absent from output and logs |
| Vector/embedding weaknesses | Versioned embedding index, pre-filtered tenant/ACL search, threshold and source membership validation | Cross-tenant ANN canary, malformed vector and stale-index tests |
| Misinformation | Evidence threshold, abstention, citation membership validation, high-risk groundedness review | Unanswerable and contradictory-source golden cases; refusal/grounding scorecard |
| Unbounded consumption | Request/token/concurrency caps, queue backpressure, provider timeouts and Azure budget alerts | Load/abuse test; verify rejection and budget alarms at configured limits |
| Cross-user conversation leakage | Memory disabled by default; optional memory keyed by tenant+subject and strict TTL | Same conversation ID used by another subject yields no prior turns |
| Cache leakage or staleness | No semantic answer cache in v1 | Architecture test asserts no cache hit path; any future cache requires ACL-complete key and invalidation tests |

### STRIDE coverage

| Boundary / asset | STRIDE risk | Primary control | Test |
|---|---|---|---|
| Internet ingress | Spoofing, tampering, denial of service | OIDC, WAF, TLS, limits | Invalid token, request flood and TLS policy tests |
| API → search/metadata | Elevation, information disclosure, tampering | Workload identity, least privilege, mandatory filters, parameterized queries | Identity-role audit, filter omission and cross-tenant tests |
| Ingestion source → parser | Tampering, denial of service, poisoning | Hash provenance, MIME validation, malware scan, parser limits | Malformed/encrypted/decompression-bomb file fixtures |
| Queue → worker | Spoofing, tampering, replay | Managed identity with local authentication disabled, schema validation, idempotency key, bounded retries | Duplicate/reordered/poison message tests; shared-key and unauthenticated access attempts are rejected |
| API/worker → model | Information disclosure, repudiation | Authorized context only, TLS, redacted logs, trace IDs | Canary-secret assertion and audit correlation test |
| CI → Azure | Spoofing, elevation, supply chain | OIDC subject restriction, protected environment, signed artifacts | Fork PR cannot acquire token; policy denies untrusted branch |
| PostgreSQL / object store | Tampering, repudiation, disclosure | Private endpoints, encryption, audit trail, PITR and retention | Restore, access review and immutable audit test |

### Accepted risks and hardening path

| ID | Risk | Why accepted in v1 | Compensating controls | Hardening path |
|---|---|---|---|---|
| R1 | Service Bus Standard has no private endpoint or virtual network rule, so queue traffic uses its public endpoint | Premium costs far more than the rest of the dev profile and the queue carries no document content | Entra-only authentication with local keys disabled, per-workload data-plane roles, identifiers only in messages, TLS, queue-age and dead-letter alerts, authentication-failure alerts | Premium with a private endpoint, or a Storage Queue adapter behind a private endpoint; either must pass the same `JobQueue` contract tests |
| R2 | Azure OpenAI private endpoints depend on region and deployment type; where unavailable the model endpoint is reached over TLS | Region choice belongs to the deployer | Workload identity, egress allowlist, no content in logs, bounded authorized context | Choose a region and deployment type that supports private endpoints; the preflight reports which applies |

## Azure deployment and cost

The topology is shown in [the Azure deployment diagram](diagrams/08-azure-deployment.md). Each environment receives its own resource group. Terraform modules are `bootstrap`, `network`, `identity`, `aks`, `data`, `ai`, `observability` and `registry`. Environment roots supply variables only; subscription and tenant IDs are never hard-coded. Globally unique resource names include a random suffix. Terraform state is in a private Blob container with state locking and versioning.

Production uses a private AKS cluster across availability zones, separate system and user node pools, Cilium network policy, autoscaling and KEDA. The API has at least two replicas on separate nodes. Azure Application Gateway WAF v2 provides the external gateway. PostgreSQL Flexible Server uses zone-redundant HA and PITR. Search, Storage, Key Vault and model endpoints use private endpoints and private DNS where the SKU/region supports them. Service Bus Standard is the exception: it has no private-endpoint support, so queue traffic uses its public endpoint with Entra-only authentication (accepted risk R1); Premium is the documented hardening option. Outbound internet access is explicit and controlled. Container images are stored in private ACR and admitted only after signature/scan policy passes.

The dev profile uses a small single-zone cluster and smallest supported service SKUs. It may use a public control plane restricted by IP, but user data endpoints remain TLS-protected. The local profile uses Docker Compose, PostgreSQL/pgvector, a local queue, filesystem/Azurite and Ollama or mock models. `make up` starts health-checked services; `make down` removes containers and volumes only after an explicit data-retention choice.

| Profile | Availability configuration | Planning cost envelope | Daily idle cost control |
|---|---|---:|---|
| Local | Laptop/CI; no Azure resource | $0 cloud spend; local compute/electricity excluded | No cloud bill; mock mode is default in CI |
| Azure dev | One zone; small AKS node pool; single PostgreSQL; low-cost Search; no HA; optional teardown when idle | **$8–$20/day** before model tokens, egress and tax | Monthly budget with actual and forecast alerts; daily cost check; `make azure-destroy` after use |
| Azure production baseline | Multi-zone AKS; at least two API replicas; redundant database; two Search replicas; private endpoints, gateway and monitoring | **$40–$120/day** before model tokens, egress and tax | Monthly budget with actual and forecast alerts; cost anomaly alert; daily cost check against the planning envelope |

These are budget envelopes, not quotes. They assume 730 provisioned hours/month, low-to-moderate traffic, no reserved-capacity discount and no large corpus. Search, database HA, node sizing, log retention, NAT/gateway, traffic and selected Azure region can move the baseline materially. A preflight command must export a region/SKU-specific estimate from the Azure Pricing Calculator before apply and fail if the operator has not acknowledged the cost envelope.

Price-page anchors fetched for this design show a US-dollar base of $73.73/month for dedicated Search Basic and $245.28/month for Search Standard S1; replicas multiply the Search base charge. AKS Standard control plane is listed at $73/month before node VMs. Service Bus Standard lists a $0.0135/hour base charge. PostgreSQL bills compute, storage and backup, and zone-redundant HA provisions a second replica. These anchors explain the budget envelope but are not a UK-region estimate. The current official pages show that dedicated Search is billed per provisioned scale unit/replica and that PostgreSQL charges compute, storage and backup; AKS node VM compute is separate from some cluster-tier charges. Azure OpenAI is token-priced. The design therefore separates idle infrastructure cost from per-request tokens. References: [Azure AI Search pricing](https://azure.microsoft.com/en-us/pricing/details/search/), [AKS pricing](https://azure.microsoft.com/en-us/pricing/details/kubernetes-service/), [PostgreSQL Flexible Server pricing](https://azure.microsoft.com/en-us/pricing/details/postgresql/flexible-server/), [Service Bus pricing](https://azure.microsoft.com/en-us/pricing/details/service-bus/), [Blob Storage pricing](https://azure.microsoft.com/en-us/pricing/details/storage/blobs/) and [Azure OpenAI pricing](https://azure.microsoft.com/en-us/pricing/details/azure-openai/). Pricing pages are dynamic; refresh the calculator export at deployment time.

### Cost guardrails

Azure Cost Management budgets reset monthly, quarterly or annually, so there is no native per-day budget. Terraform creates a monthly resource-group budget (`azurerm_consumption_budget_resource_group`). The operator sets its amount to the profile's planning ceiling multiplied by the expected deployed days. It has Actual alerts at 50%, 80% and 100% and a Forecasted alert at 100%, plus a Cost Management anomaly alert. A daily cost check (`scripts/cost-check.sh`, run by hand or from a scheduled job) queries yesterday's cost for the environment's tagged resources and warns when it exceeds the profile's planning ceiling. Alerts notify; they do not stop spending, so the teardown command remains the control.

### Provisioning and teardown

`./scripts/preflight.sh` checks Azure CLI login, selected subscription, Terraform and provider versions, required provider registrations, role assignments, region/SKU availability, Azure OpenAI quota, private DNS prerequisites and the current cost estimate. It also runs a short throughput benchmark against the configured chat deployment and records the result in the deployment manifest, and it requires the operator to set the monthly budget amount. It prints actionable failures and makes no resource changes. `./scripts/azure-up.sh <dev|prod>` runs preflight, Terraform plan/apply, Helm deployment, migration, readiness checks and smoke evaluation. `./scripts/azure-destroy.sh <environment>` confirms the environment name, deletes Helm resources, exports the final Terraform state to a local protected archive, removes environment and bootstrap resources created for that deployment, and verifies no tagged billable resources remain. A deliberate `--keep-bootstrap` option is available when the operator wants to retain the state backend and accepts its ongoing cost.

The delivery path uses direct Helm from protected GitHub Actions instead of Flux/Argo CD for v1. Terraform owns cloud infrastructure; Helm owns Kubernetes application resources. CI renders and validates manifests, then deploys a pinned image digest after evaluation. The division is explicit: no manual `kubectl` production edits. GitOps can be introduced later if continuous drift reconciliation becomes a requirement.

## Observability and operations

OpenTelemetry spans follow a query from HTTP ingress through auth, screen, embedding, search, ACL recheck, rerank, generation and stream completion. Ingestion traces carry `job_id`, `document_id` and `version_id`. Model spans record deployment fingerprint, token counts, latency and retry count, but never raw prompts or retrieved content by default.

| Signal | Target / alert | Owner action |
|---|---|---|
| Query p95 and first-token p95 | Alert on 2% monthly error budget burn in 1 h; warn at 75% budget burn over 6 h | Run query latency playbook; identify stage span; disable optional rewrite if needed |
| Query errors/provider throttling | 5xx >1% over 5 min or throttling >2% over 10 min | Check quota and provider status; shed load; present retriable message |
| Retrieval and refusal | Hit rate deviation >15%; refusal shift >10 pp from rolling baseline | Inspect index freshness, ACL sync and relevance drift without logging content |
| Ingestion | Oldest queue age >10 min or DLQ >0 | Pause bad source, inspect redacted error and replay after fix |
| Security | Any unauthorized hit, cross-tenant result or critical policy violation | Disable query path, preserve evidence, revoke identity/ACL and incident response |
| Cost | Forecast monthly budget breach, daily cost check above the profile ceiling, or >20% week-over-week anomaly | Identify model tokens, search capacity, logs and egress; apply quota or teardown |
| Backups | Last successful metadata backup >1 h production / >24 h dev | Stop release, restore backup pipeline and validate RPO |

Runbooks cover index rebuild, stuck ingestion, dead-letter replay, model quota exhaustion, key rotation, access revocation, failed Terraform apply, database restore and model rollback. Search indexes are rebuilt from Blob sources plus versioned metadata. The recovery test times parsing, embedding quota and reindex throughput; a full one-million-chunk restore is not considered proven until that scale test passes.

## Failure modes and resilience tests

| Failure | Detection | User/system impact | Mitigation | Proof test |
|---|---|---|---|---|
| Model throttling or outage | 429/5xx spans, retry count, quota metric | Slow answer or temporary refusal | Honor `Retry-After`, bounded jittered retry, circuit breaker; do not switch model silently | Inject 429/timeout; verify deadline, cancellation and user-facing retriable state |
| Search unavailable | Health probe and query error spans | No grounded answer can be produced | Return 503 with request ID; never answer from memory alone; recover from index snapshot/rebuild | Disable adapter; assert no model call and no uncited answer |
| Poison queue message | Schema failure or 8 exhausted attempts | One document version stalls | DLQ with identifiers only; isolate document; alert and replay after correction | Send malformed/duplicate message; confirm DLQ and no impact on other jobs |
| Partial document ingestion | Expected/indexed chunk count mismatch | New revision remains invisible | Staging version, count/hash validation, transactionally advance active pointer only on success | Kill worker at every transition; assert previous version remains queryable |
| Embedding model change | Manifest fingerprint mismatch | Old vectors cannot be compared to new vectors | Build parallel versioned index, re-embed, evaluate, switch alias/config; retain rollback index | Mixed fingerprint rejected; shadow retrieval comparison; rollback test |
| Embedding quota exhausted | Provider 429 and queue-age growth | Ingestion delayed | Pause/retry with jitter, maintain current published version, alert on backlog | Exhaust mock quota; verify resume and no partial publication |
| Evaluation judge unavailable | Evaluator health/timeout | Promotion cannot be proven safe | Gate fails closed; deterministic checks still reported, but release remains blocked | Force judge timeout; assert protected check is failed, not skipped |
| Terraform apply fails halfway | Apply exit and resource inventory | Partial infrastructure and possible spend | Idempotent rerun, remote state/lock, tagged resources; destroy by environment root | Inject failure after each module; rerun and destroy cleanly |
| PostgreSQL unavailable | Connection errors, readiness failure | Query authorization/state unavailable | Fail closed; no search-only answer; recover via HA/PITR | Drop DB connectivity; assert query denies and readiness fails |
| ACL revocation races with index refresh | ACL sync lag metric and DB recheck mismatch | Candidate may appear in index briefly | Authoritative DB check before rerank/context; purge index asynchronously; ≤5 min propagation | Revoke during query; assert text never reaches model after revocation snapshot |

## Release lifecycle and reproducibility

The [CI/CD diagram](diagrams/10-cicd.md) shows the fork-safe workflow. Build produces an immutable image digest and SBOM. CI runs formatting, type checks, unit tests, adapter contract tests, database migration checks, container and IaC scans, deterministic evaluation and adversarial tests. Trusted workflows obtain Azure access through OIDC; fork workflows do not. The quality gate publishes an immutable report before Helm promotion. Production deployment is canary-based and rollback points to the prior signed digest and model/prompt/index manifest.

Every artifact is pinned by digest or version. Infrastructure is Terraform; deployments are Helm; datasets and evaluation configs are versioned; model/provider configuration is a reviewed manifest. Randomness uses fixed seeds for deterministic tests and recorded seeds for model evaluation. A released report can be reproduced from its commit, dataset digest and adapter/model versions, subject to provider model availability.

## Requirement-to-control traceability

| Requirement | Design control | Verification / evidence |
|---|---|---|
| FR1 | `DocumentParser`, BlobStore upload/source connectors | PDF/DOCX/Markdown/TXT contract fixtures; ingestion report |
| FR2 | Content fingerprints, deterministic IDs, tombstones and idempotent queue | Re-run/changed/deleted-document integration test; no duplicate/orphan chunks |
| FR3 | Stable citation IDs bound to chunk/version/source location | Citation resolution tests and answer trace |
| FR4 | Mandatory tenant/principal filter inside search plus DB authority recheck | Cross-user/cross-tenant tests and filter-construction unit test |
| FR5 | FastAPI SSE with cancellation and bounded sentence buffering | Streaming integration test, disconnect/cancel test |
| FR6 | Retrieval threshold, abstention and high-risk groundedness path | Unanswerable, empty-index and weak-evidence cases |
| FR7 | Versioned dataset and immutable eval run/result schema | Reproducibility test and report manifest |
| FR8 | Protected status check blocks promotion | Deliberately failing gate in release-pipeline test |
| FR9 | Adversarial set for injection, leakage and jailbreak | Safety suite, zero-leakage release report |
| FR10 | Docker Compose plus `make up` / mock profile | Clean-machine onboarding test |
| FR11 | Terraform preflight/up/destroy scripts | Subscription sandbox deployment and destroy exercise |
| Security principles | OIDC, managed identities, private endpoints, scans and redacted telemetry | Identity, secret, network, image and IaC artifacts |
| Reproducibility | SHA/config/dataset/model/prompt fingerprints in each run | Run replay comparison and signed report |
| Availability/recovery | Multi-replica query path, HA data tier, backup and rebuild playbooks | SLO dashboard, restore game day and timed index rebuild |

## Diagram and ADR index

The ten diagrams are separate GitHub-rendered pages in [the diagram pack](diagrams/README.md). The twelve decision records are in [the ADR index](adrs/README.md). Keeping them separate lets readers follow one question at a time while preserving a consistent architecture vocabulary.

## References

- [Azure AI Search pricing](https://azure.microsoft.com/en-us/pricing/details/search/)
- [Azure Kubernetes Service pricing](https://azure.microsoft.com/en-us/pricing/details/kubernetes-service/)
- [Azure Database for PostgreSQL Flexible Server pricing](https://azure.microsoft.com/en-us/pricing/details/postgresql/flexible-server/)
- [Azure Service Bus pricing](https://azure.microsoft.com/en-us/pricing/details/service-bus/)
- [Azure Blob Storage pricing](https://azure.microsoft.com/en-us/pricing/details/storage/blobs/)
- [Azure OpenAI pricing](https://azure.microsoft.com/en-us/pricing/details/azure-openai/)
- [Azure pricing calculator](https://azure.microsoft.com/en-us/pricing/calculator/)
