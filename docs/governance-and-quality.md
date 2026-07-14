# Governance And Data Quality

## Operating Model

Governance is shared between platform engineering and domain/product owners. Platform engineering supplies controls, execution, evidence, and secure access patterns. Owners approve semantics, classifications, quality thresholds, and contract changes.

| Role | Accountability |
|---|---|
| Source owner | Source semantics, extraction capability, upstream change notification |
| Data product owner | Fitness for use, definitions, SLOs, access approval, deprecation |
| Data steward | Classification, glossary, quality triage, identity exceptions |
| Platform engineering | Reliable pipelines, control implementation, lineage, infrastructure |
| Security/privacy | Policy, risk acceptance, privileged access, privacy obligations |
| Consumer | Appropriate use, defect reporting, migration from deprecated versions |

## Naming Standards

- Azure resources: `<org>-<workload>-<service>-<env>-<region>-<nn>`, adjusted for service naming limits.
- Storage paths: `<domain>/<entity>/ingest_date=<yyyy-mm-dd>/run_id=<uuid>`.
- Delta tables: `<catalog>.<layer>_<domain>.<entity>` in environments using Unity Catalog.
- SQL objects: `<product_schema>.<business_entity_or_metric>`.
- Pipelines/jobs: `pl_<verb>_<domain>`, `job_<layer>_<product>`.
- Columns: `snake_case`; timestamps end in `_at_utc`; dates end in `_date`; boolean fields begin with `is_` or `has_`.
- Technical metadata uses a reserved `_meta_` prefix.

Names describe business meaning rather than physical source quirks. Acronyms are limited to terms in the governed glossary.

## Data Contracts

Contracts are version-controlled YAML documents that define ownership, classification, grain, keys, schema, quality rules, freshness, and compatibility. The [customer contract](../contracts/customer.yaml) is representative.

Change policy:

| Change | Compatibility | Required action |
|---|---|---|
| Add nullable field | Backward compatible | Automated validation and owner notification |
| Add required field | Breaking | New major contract version and migration window |
| Widen safe numeric/string constraint | Usually compatible | Consumer impact review |
| Rename/remove/change semantic meaning | Breaking | Versioned product, dual-run, deprecation notice |
| Tighten quality threshold | Operationally breaking | Baseline assessment and owner approval |

Contracts are validated in CI and at runtime. CI catches structural problems; runtime validation detects producer drift and data defects. The representative Databricks implementation loads the YAML contract through `databricks/libs/data_contracts`, applies the declared schema, evaluates quality rules, writes rejects to quarantine, and emits one quality-result row per evaluated rule.

## Quality Framework

Quality checks execute at the cheapest useful boundary:

| Dimension | Example | Action |
|---|---|---|
| Schema | Required column missing or type incompatible | Reject batch; do not advance watermark |
| Completeness | `customer_id` null rate exceeds 0% | Quarantine invalid records; fail critical product |
| Uniqueness | Duplicate `(source_system, customer_id)` | Deterministic dedupe if sequence exists; otherwise fail |
| Validity | Currency not ISO-approved; lifecycle transition invalid | Quarantine and alert owner |
| Referential integrity | Order references unknown customer | Hold within late-arrival window, then publish as exception |
| Reconciliation | Landed order value differs from source control total | Fail publish above tolerance |
| Freshness | Product misses `available_by` target | Alert and annotate consumer status |
| Distribution | Daily volume/revenue outside adaptive bounds | Warn or block based on severity and corroborating checks |

Critical rules block publication. Warning rules publish with an observable quality status and assigned follow-up. Thresholds are baselined from evidence, reviewed for seasonality, and owned; they are not arbitrary constants hidden in notebooks.

Quality results include `product` or `contract_name`, `contract_version`, `rule_id`, `run_id`, observed value, threshold, status, evaluated timestamp, and a pointer to safe evidence. Results feed both operational alerts and a longitudinal quality scorecard.

## Customer Identity And Consent

The canonical customer key is a platform-generated opaque identifier. Source identifiers remain in a restricted crosswalk. Matching rules are deterministic, ordered, and auditable. Merge and split corrections are effective-dated so historical reports can be reproduced.

Consent is modeled as a time-varying fact with purpose, jurisdiction, source, and effective interval. Downstream activation datasets apply consent at publication time. Analytics products expose only the minimum required customer attributes.

## Classification And Retention

Classification labels include `public`, `internal`, `confidential`, and `restricted`. Direct identifiers, authentication data, and free-text support content are `restricted` by default. Raw retention follows the source/legal agreement; curated retention follows product need. Deletion and legal-hold behavior must be explicit before production onboarding.

Logs contain IDs, hashes, counts, and reason codes, not emails, names, tokens, ticket text, or payload dumps.

## Access Patterns

- Human access is through Microsoft Entra groups with periodic recertification.
- Workloads use managed identity or service principals scoped per environment.
- Analysts query masked serving views; engineering access to restricted raw data is time-bound and audited.
- Write access is limited to the workload that owns a layer.
- Emergency access is separately controlled, monitored, and reviewed.
- Cross-environment reads and production data copies to development are prohibited unless anonymized and approved.

## Lineage And Discoverability

Each product records source datasets, transformation version, contract version, run ID, and publication timestamp. A target-state Purview integration catalogs technical metadata and lineage. Business glossary terms, ownership, quality status, sample queries, and known limitations remain part of the published product documentation.
