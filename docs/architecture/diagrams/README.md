# Diagram pack

Each page answers one architecture question, defines its notation and uses the service names from the system design. GitHub renders the Mermaid source in each Markdown file. PNG exports are in [`assets/`](assets/) for documents and social previews.

| # | Diagram | View |
|---:|---|---|
| 1 | [System context](01-system-context.md) | C4 level 1: people, platform boundary and external systems |
| 2 | [Container view](02-container-view.md) | C4 level 2: five layers, deployable services and provider ports, as a query/evaluation view and an ingestion view |
| 3 | [API and core components](03-api-components.md) | C4 level 3: authenticated query path and internal components |
| 4 | [Ingestion](04-ingestion.md) | Worker sequence and document-version state machine |
| 5 | [Query](05-query.md) | Request sequence, access filter and latency allocations |
| 6 | [Evaluation](06-evaluation.md) | Versioned tests, fork-safe CI, release gate and evidence |
| 7 | [Data model](07-data-model.md) | Relational ERD and search projection boundary |
| 8 | [Azure deployment](08-azure-deployment.md) | Network zones, Azure services and workload identities |
| 9 | [Trust boundaries](09-trust-boundaries.md) | Threat-model data flows and privilege transitions |
| 10 | [CI/CD](10-cicd.md) | Build, scan, evaluation, promotion and fork-safe path |

Source pages are canonical. Standalone Mermaid files in `src/` support image generation. PNGs are downloadable exports, not substitutes for the editable pages. For index-field details, see [the system-design index schema](../system-design.md#search-index-schema).

## Colour key

Every diagram uses the same palette, so a colour means the same thing everywhere.

| Colour | Meaning |
|---|---|
| Blue | Platform application components and actors |
| Indigo | Provider ports (the adapter boundaries) |
| Teal | Data stores and evidence |
| Violet | Security controls and trusted pipeline steps |
| Slate | External systems and services we do not operate |
| Amber | Accepted risk or a decision gate |
| Green | Pass, release or healthy state |
| Red | Denied, untrusted or failed |

In the trust boundary diagram the boundary boxes are tinted by trust level instead: red for untrusted, amber for the public edge and the messaging endpoint, blue for the application subnet, teal for the data plane, violet for the release control plane and slate for the model provider.

Each Mermaid block carries its own theme, so GitHub renders the same colours as the PNG exports. The palette is designed for light mode.
