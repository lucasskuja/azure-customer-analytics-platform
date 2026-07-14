# Platform Architecture

## Purpose And Scope

The platform converts six operational domains into governed customer analytics products. It separates integration, storage, transformation, and consumption concerns so each can scale, fail, and evolve independently. The architecture supports daily batch products by default and allows event-driven ingestion where freshness has measurable business value.

## Design Principles

1. **Land before transform.** A source-faithful copy is the recovery boundary and audit record.
2. **Metadata over copy-paste.** Common ingestion behavior is parameterized; domain-specific rules remain explicit.
3. **Contracts at boundaries.** Producers and consumers agree on schemas, semantics, quality thresholds, and change policy.
4. **Idempotency by design.** Repeating a batch produces the same state without duplicate business records.
5. **Identity without secrets.** Managed identities and workload federation are the normal authentication path.
6. **Products have owners.** A dataset is not production-ready until ownership, SLOs, lineage, and support are defined.
7. **Private by default.** Production data paths use private networking and deny public access.

## Logical Architecture

```mermaid
flowchart TB
    subgraph Edge["Integration boundary"]
        ADF["Data Factory"]
        AF["Azure Functions"]
    end
    subgraph Lake["ADLS Gen2"]
        RAW["raw container"]
        STD["standardized container"]
        CUR["curated container"]
        QUA["quarantine container"]
    end
    subgraph Compute["Azure Databricks"]
        ING["validation + standardization"]
        MOD["conformed + curated models"]
    end
    subgraph Serve["Consumption boundary"]
        SQL["Azure SQL marts"]
        BI["Power BI"]
        ACT["Activation / data science"]
    end
    subgraph Control["Cross-cutting controls"]
        KV["Key Vault"]
        MON["Monitor / Log Analytics"]
        ENTRA["Microsoft Entra ID"]
        PUR["Purview (target state)"]
    end

    ADF & AF --> RAW
    RAW --> ING --> STD
    ING --> QUA
    STD --> MOD --> CUR
    CUR --> SQL --> BI
    CUR --> ACT
    KV & ENTRA -. secure .-> Edge & Compute & Serve
    Edge & Compute & Serve --> MON
    PUR -. catalog and lineage .-> Lake & Serve
```

## Component Responsibilities

| Component | Owns | Does not own |
|---|---|---|
| Data Factory | Scheduling, dependency coordination, source connectivity, watermark handoff | Business transformations or metric definitions |
| ADLS Gen2 | Durable raw, standardized, curated, and quarantine storage | Query concurrency management |
| Databricks | Schema enforcement, Delta processing, entity resolution, business models, quality execution | External scheduling policy or BI semantic presentation |
| Azure SQL | Stable relational contracts, controlled grants, BI-oriented views and aggregates | Raw history or large-scale transformations |
| Azure Functions | Webhook authentication, envelope validation, lightweight callbacks | Long-running transformations or workflow state |
| Key Vault | Secrets that cannot use identity, certificates, rotation boundary | Configuration that can safely live in deployment variables |
| Monitor / Log Analytics | Central diagnostics, correlation, dashboards, alert rules | Dataset semantics |

## Domain And Product Boundaries

Source-aligned standardized datasets preserve domain ownership: `crm.customer`, `commerce.order`, `subscription.lifecycle_event`, `marketing.touchpoint`, `product.engagement_event`, and `support.ticket`. Curated products combine domains only after conformed keys, timestamps, currency, and consent rules are applied.

Primary products:

| Product | Grain | Owner | Target freshness |
|---|---|---|---|
| `customer_360` | One row per canonical customer | Customer Analytics | Daily by 07:00 UTC |
| `customer_daily_activity` | Customer and activity date | Product Analytics | Daily by 06:30 UTC |
| `acquisition_funnel_daily` | Date, channel, campaign, stage | Growth Analytics | Daily by 08:00 UTC |
| `retention_cohort_monthly` | Acquisition cohort and age month | Customer Analytics | Monthly, business day 2 |
| `customer_value_features` | Customer and feature snapshot | Data Science | Daily by 07:30 UTC |

## Identity And Network Model

- ADF, Databricks access connectors, Functions, and deployment workflows use distinct identities.
- RBAC is granted at the narrowest practical container, resource, or database boundary.
- Databricks reads raw and writes standardized/curated; it cannot modify historical raw objects.
- ADF can create raw objects and read orchestration metadata but cannot query serving data.
- Production storage, Key Vault, Databricks, and SQL use private endpoints and private DNS.
- SQL access uses Microsoft Entra authentication; local SQL passwords are break-glass only.
- GitHub Actions uses OIDC and environment-scoped federated credentials, not stored client secrets.

## Availability And Recovery

The daily analytical workload prioritizes recoverability over active-active complexity. ADLS zone-redundant storage, versioning/soft delete, Terraform-managed infrastructure, source watermarks, and immutable raw data support reconstruction. Databricks compute is ephemeral. SQL point-in-time restore protects serving state, but curated Delta remains the authoritative rebuild source.

Recovery objectives are product-specific. The baseline target is RPO <= 24 hours and RTO <= 8 hours for daily executive products. Tighter objectives require explicit source replay capability and cost justification.

## Key Architecture Decisions

| Decision | Rationale | Consequence |
|---|---|---|
| ADLS + Delta as analytical system of record | Open storage, transactional lake processing, replayability | Requires file sizing, retention, and optimization discipline |
| ADF orchestration with Databricks transformation | Strong connector/control-plane capability and scalable compute | Cross-service run correlation must be designed explicitly |
| Azure SQL serving default | Familiar SQL contracts and predictable BI concurrency | Duplicates curated data and adds publish operations |
| Batch-first, streaming by exception | Matches most KPI freshness needs at lower operational cost | Not appropriate for real-time intervention use cases |
| One platform, domain-owned contracts | Reuses controls while keeping semantic accountability | Requires governance forums and owner participation |

## Environment Strategy

Development, test, and production use separate state, identities, Key Vault instances, storage accounts, workspaces, factories, and SQL databases. Production should be in a separate subscription where organizational controls allow it. Artifact versions are promoted; code is not rebuilt between stages. Environment differences are configuration only.

