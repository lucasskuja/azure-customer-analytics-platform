# Azure Customer Analytics Platform

> Production-style Azure data platform for governed customer analytics, designed to turn fragmented operational data into trusted Customer 360, retention, conversion, and executive reporting products.

[![Terraform](https://img.shields.io/badge/IaC-Terraform-7B42BC)](infra/terraform)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

This repository presents the design and representative implementation of a cloud-native customer analytics platform on Azure. It is deliberately structured as an engineering repository rather than a tutorial: architecture decisions, operational controls, deployment boundaries, and business-facing data products are treated as first-class deliverables.

The sample assets are deployable patterns, not a claim that a live Azure estate is included. Environment-specific secrets, identities, private endpoints, and production data remain external to source control.

## Business Context

Customer insight is often split across CRM records, transactions, subscription events, marketing platforms, digital engagement streams, and support systems. Teams consequently disagree on basic measures such as active customers, acquired customers, retained revenue, or campaign conversion.

This platform establishes shared customer and metric definitions across six source domains:

| Domain | Typical source | Analytical contribution |
|---|---|---|
| Customer master | CRM SaaS/API | Identity, profile, consent, account hierarchy |
| Orders | OLTP database/files | Revenue, products, refunds, purchase behavior |
| Subscriptions | Event API | Activation, renewal, upgrade, pause, cancellation |
| Marketing | Campaign APIs | Spend, impressions, clicks, attribution touchpoints |
| Engagement | App/product events | Adoption, sessions, feature usage, funnel progression |
| Support | Ticketing API | Cases, response times, sentiment, customer friction |

The resulting products support Customer 360 views, acquisition and retention KPIs, churn indicators, LTV-ready features, conversion funnels, and executive performance reporting.

## Platform Goals

- Deliver traceable, reusable data products with explicit owners, freshness targets, and contracts.
- Decouple source extraction from transformation so workloads can be replayed without re-reading operational systems.
- Preserve immutable source history while publishing standardized, privacy-aware business entities.
- Make failures diagnosable through correlated pipeline, job, batch, and data-quality telemetry.
- Promote the same artifacts across environments using workload identity, infrastructure as code, and approval gates.
- Balance performance and cost through incremental processing, workload isolation, lifecycle policies, and fit-for-purpose serving.

## Azure Architecture

Azure Data Factory (ADF) coordinates scheduled and event-driven ingestion. Data lands unchanged in Azure Data Lake Storage Gen2 (ADLS) and is transformed by Azure Databricks into Delta-based standardized and curated products. Azure SQL Database exposes stable relational marts to BI and downstream consumers. Azure Functions handles lightweight webhook normalization and operational callbacks; it is not used as a general transformation engine.

```mermaid
flowchart LR
    subgraph Sources
        CRM["CRM / customer master"]
        ORD["Orders database"]
        SUB["Subscription events"]
        MKT["Marketing APIs"]
        ENG["Product engagement"]
        SUP["Support tickets"]
    end

    subgraph Azure["Azure platform"]
        ADF["Azure Data Factory\ncontrol and ingestion"]
        FUNC["Azure Functions\nwebhooks and callbacks"]
        RAW["ADLS Gen2\nraw / immutable"]
        STD["ADLS Gen2 + Delta\nstandardized"]
        DBX["Azure Databricks\nquality and transformation"]
        CUR["ADLS Gen2 + Delta\ncurated products"]
        SQL["Azure SQL\nserving marts"]
        MON["Azure Monitor + Log Analytics\ntelemetry and alerts"]
        KV["Key Vault + managed identities"]
    end

    BI["Power BI / analysts"]
    DS["Data science / activation"]

    CRM & ORD & MKT & SUP --> ADF
    SUB & ENG --> FUNC --> RAW
    ADF --> RAW
    RAW --> DBX --> STD
    STD --> DBX --> CUR
    CUR --> SQL
    CUR --> DS
    SQL --> BI
    KV -. access .-> ADF & DBX & FUNC
    ADF & DBX & FUNC & SQL --> MON
```

Production deployments should add private endpoints, private DNS, disabled public network access, customer-managed keys where required, and Microsoft Purview integration. See [Platform Architecture](docs/architecture.md) for component responsibilities, security boundaries, and availability choices.

## Data Flow

Every run carries a `run_id`, `batch_id`, source watermark, and ingestion timestamp from orchestration through serving. This enables lineage, idempotent replay, and targeted remediation.

```mermaid
flowchart LR
    S["Operational sources"] -->|"incremental extract / event"| R["Raw\nsource-faithful, append-only"]
    R -->|"schema and quality gate"| Q{"Contract valid?"}
    Q -->|"no"| X["Quarantine\nreason + payload reference"]
    Q -->|"yes"| T["Standardized\ntyped, deduplicated, conformed"]
    T -->|"business rules"| C["Curated\nCustomer 360, KPI, funnel, features"]
    C -->|"controlled publish"| V["Serving\nAzure SQL views and marts"]
    V --> P["Power BI / consumers"]
    C --> D["Data science / activation"]
```

| Layer | Contract | Retention and write pattern |
|---|---|---|
| Raw | Source-faithful payload plus ingestion metadata | Append-only, date-partitioned, lifecycle-managed |
| Standardized | Typed domain entities with conformed IDs and UTC timestamps | Delta `MERGE`; late-arrival and deletion aware |
| Curated | Versioned business entities, facts, aggregates, and ML-ready features | Incremental rebuild by affected keys/periods |
| Serving | Consumer-facing SQL schemas with stable names and grants | Transactional publish or view switch |

Detailed invariants and representative flows are documented in [Data Flow](docs/data-flow.md).

## Governance And Quality

Governance is embedded in delivery rather than applied after publication:

- Contracts define required fields, types, nullability, semantic keys, classification, and compatibility expectations.
- Automated checks cover schema, completeness, uniqueness, accepted values, format checks, reconciliation, and freshness.
- Databricks loads versioned YAML contracts at runtime through `databricks/libs/data_contracts` and writes rule-level quality results.
- Failed records are quarantined with reason codes; failed critical assertions prevent publication.
- Least-privilege Microsoft Entra groups and managed identities separate orchestration, transformation, serving, and consumer access.
- Sensitive attributes are minimized, tagged, encrypted, masked in serving views, and excluded from logs.
- Dataset owners approve breaking contract changes and own quality SLOs.

See [Governance and Quality](docs/governance-and-quality.md) and the example [customer contract](contracts/customer.yaml).

## Observability And Operations

ADF run diagnostics, Databricks job telemetry, Function logs, SQL diagnostics, and custom data-quality metrics converge in Log Analytics. Alerts are based on user impact: missed freshness targets, repeated extraction failures, abnormal volumes, quality gate failures, and serving availability.

Retries are reserved for transient errors and use bounded exponential backoff. Deterministic data errors route to quarantine instead of retry loops. Idempotent writes, checkpoints, watermarks, and batch manifests make replay safe. Runbooks define triage, containment, backfill, communication, and post-incident actions.

The service model, example SLAs, recovery procedures, and failure taxonomy are in [Observability and Operations](docs/observability-and-operations.md).

## CI/CD And Infrastructure

Terraform provisions the representative Azure foundation. GitHub Actions validates source assets on pull requests and separates infrastructure planning from protected-environment deployment.

```mermaid
flowchart LR
    DEV["Feature branch"] --> PR["Pull request"]
    PR --> CI["CI: JSON, Python, SQL, contracts, Terraform"]
    CI --> REVIEW["Engineering + owner review"]
    REVIEW --> MAIN["Merge to main"]
    MAIN --> PLAN["Terraform plan\ndev"]
    PLAN --> DEVDEP["Deploy infra + artifacts\ndev"]
    DEVDEP --> TEST["Smoke and data-contract tests"]
    TEST --> APPROVE["Protected environment approval"]
    APPROVE --> PROD["Promote immutable release\nproduction"]
    PROD --> VERIFY["Post-deploy verification"]
```

The workflow uses GitHub OpenID Connect (OIDC) to obtain short-lived Azure credentials. Production should use separate subscriptions or tightly isolated resource groups and state backends, with environment-specific variable files stored outside the reusable modules. See [Deployment](docs/deployment.md) and [.github/workflows](.github/workflows).

## Cost And Trade-Offs

The design deliberately pays for an immutable raw layer and Delta history because replayability and auditability outweigh the incremental storage cost. Databricks job clusters provide scalable transformation and workload isolation, while Azure SQL is selected for a predictable BI-serving workload; Synapse serverless or Databricks SQL may be better where concurrency, lake-native access, or data volume dominates.

ADF is retained as the integration control plane because managed connectors and operational visibility are valuable, but transformations stay in Databricks to avoid split business logic. Azure Functions is restricted to short-running integration logic to prevent an unobservable second orchestration layer.

Cost controls include autoscaling with maximum workers, cluster policies, spot workers where recovery is safe, incremental models, ADLS lifecycle tiers, compacted Delta files, API extraction windows, tagged resources, and budgets. The full decision register is in [Cost and Trade-offs](docs/cost-and-tradeoffs.md).

## Repository Structure

```text
.
|-- .github/workflows/       # Pull-request validation and deployment workflows
|-- adf/                     # Factory resources: pipelines, datasets, linked services
|-- contracts/               # Versioned source and data-product contracts
|-- databricks/
|   |-- libs/                # Reusable data contract validation package
|   |-- jobs/                # Declarative Databricks job definitions
|   `-- notebooks/           # Ingestion, standardization, and product transformations
|-- diagrams/                # Standalone Mermaid diagram sources
|-- docs/                    # Architecture and operating model
|-- functions/               # Lightweight event ingress Azure Function
|-- infra/terraform/         # Reusable Azure infrastructure definition
|-- sql/                     # Serving schemas, views, and publish procedures
|-- tests/                   # Fast repository-level contract tests
|-- LICENSE
`-- README.md
```

## What This Repository Demonstrates

This repository demonstrates:

- System design across ingestion, storage, compute, orchestration, serving, and operations.
- Senior-level ownership of non-functional concerns: security, recoverability, data quality, lineage, cost, and change management.
- Translation of customer analytics requirements into durable domain models and measurable data products.
- Pragmatic technology boundaries rather than using every Azure service for every problem.
- CI/CD practices that validate infrastructure and analytics assets and promote immutable releases with controlled approvals.
- Communication of architecture decisions and operating expectations to engineering and business stakeholders.

## Representative Assets

- [Metadata-driven ADF orchestration](adf/pipelines/pl_ingest_domain.json)
- [Databricks standardization notebook](databricks/notebooks/standardized/standardize_customers.py)
- [Runtime data contract validator](databricks/libs/data_contracts)
- [Customer 360 model](databricks/notebooks/curated/build_customer_360.py)
- [Serving SQL](sql/002_customer_360.sql)
- [Terraform foundation](infra/terraform/main.tf)
- [Event ingress Function](functions/event_ingress/function_app.py)

## Future Enhancements

- Add Microsoft Purview collection registration, automated lineage, and glossary workflows.
- Adopt Unity Catalog with external locations and row/column policies for multi-workspace governance.
- Add near-real-time engagement ingestion through Event Hubs and Databricks Structured Streaming.
- Introduce a semantic model and deployment pipeline for Power BI.
- Add privacy workflows for consent changes, subject access requests, retention, and erasure propagation.
- Publish feature tables for governed churn and LTV model training, monitoring, and activation.
- Add multi-region recovery exercises and automated recovery-time evidence.

## License

This project is licensed under the [MIT License](LICENSE), permitting reuse while preserving attribution and warranty limitations.
