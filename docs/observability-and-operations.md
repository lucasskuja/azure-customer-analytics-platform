# Observability And Operations

## Service Objectives

Monitoring starts from consumer expectations rather than infrastructure counters alone.

| Product tier | Example | Freshness SLO | Availability target | Response target |
|---|---|---|---|---|
| Tier 1 | Executive KPI / Customer 360 | Available by 07:00 UTC daily, 99% monthly | 99.5% during reporting hours | Acknowledge within 30 minutes |
| Tier 2 | Funnel / feature tables | Within 24 hours, 98% monthly | 99.0% | Acknowledge within 4 business hours |
| Tier 3 | Exploratory products | Best effort, documented cadence | Best effort | Next business day |

Targets are examples for this reference implementation and should be agreed against business impact. Service-level indicators include successful on-time publication, data freshness, quality pass rate, and serving query availability.

## Telemetry Model

Every component emits structured context using a common correlation model:

- `environment`, `service`, `domain`, `product`
- `run_id`, `batch_id`, `parent_run_id`, `deployment_version`
- source interval/offset and contract version
- start/end timestamps, duration, status, attempt
- records read/written/rejected, bytes, and affected partitions
- quality rule outcomes and publication timestamp
- normalized `error_code`, transient flag, and safe error detail

ADF diagnostic settings, Databricks job events, Function Application Insights telemetry, Azure SQL diagnostics, and custom quality metrics are routed to Log Analytics. Operational dashboards show freshness, success rate, duration percentiles, retry rate, volume variance, rejected rows, cluster consumption, and SLO burn.

## Failure Taxonomy And Handling

| Failure class | Example | Handling |
|---|---|---|
| Transient dependency | API 429/503, temporary network failure | Bounded exponential backoff with jitter; respect `Retry-After` |
| Authentication/configuration | Expired credential, missing secret/config | Fail fast, page platform owner, no repeated retries |
| Contract/schema | Missing required field, incompatible type | Stop affected dataset, preserve raw batch, notify source owner |
| Record quality | Invalid optional record | Quarantine with reason; continue only within approved threshold |
| Reconciliation | Count or amount mismatch | Block publication and watermark commit |
| Compute/capacity | Cluster unavailable, SQL throttling | Retry within run window, then scale/escalate according to runbook |
| Code regression | Deterministic job failure after release | Halt promotion, rollback artifact, replay unchanged raw batch |

Retries must be idempotent. A maximum attempt count and overall deadline prevent retries from masking an SLO breach. Dead-letter/quarantine records require an owner and aging alert.

## Alerting

Alerts are routed by product tier and ownership metadata. Page-worthy conditions include a missed Tier 1 freshness target, repeated full-run failure, serving unavailability, loss of source events, or a critical data leak/security signal. Warnings include unusual duration, volume drift, elevated quarantine, or projected cost anomaly.

Each alert should contain product impact, current run ID, last successful publication, failed stage, safe error summary, dashboard link, and runbook link. Duplicate symptoms are grouped under one incident where possible.

## Run Lifecycle

1. Create run manifest and correlation ID.
2. Acquire a dataset-level lease to prevent conflicting writes.
3. Execute bounded extraction and record control totals.
4. Validate contract, transform, and publish using idempotent keys.
5. Evaluate quality and reconciliation gates.
6. Commit watermark and publish success event only after serving succeeds.
7. Release lease and retain execution evidence.

Stale leases expire through a controlled mechanism; expiration never implies success.

## Incident And Recovery Runbook

1. **Assess:** confirm affected products, consumers, interval, and SLO impact.
2. **Contain:** stop dependent publication or mark the product degraded; preserve raw inputs.
3. **Diagnose:** correlate ADF, Databricks, SQL, and quality telemetry using `run_id`.
4. **Recover:** retry transient stages, correct configuration, roll back code, or replay a bounded batch.
5. **Validate:** reconcile counts/amounts, rerun critical tests, and verify serving publication.
6. **Communicate:** update consumer status with impact and restored data timestamp.
7. **Learn:** document cause, detection gap, corrective action, owner, and due date.

Backfills and manual corrections are auditable changes. They require explicit scope and must not mutate raw history or skip quality gates.

## Deployment And Rollback Operations

Deployment telemetry records commit SHA, artifact versions, Terraform plan reference, approver, and target environment. Database changes use expand/migrate/contract where a breaking change cannot be avoided. Databricks jobs and notebooks are versioned artifacts. ADF triggers are stopped only when required, then restarted after validation.

Rollback restores the prior application artifacts and compatible serving contract. Data rollback is handled by Delta time travel or reconstruction from raw only after impact assessment; infrastructure rollback is a reviewed forward Terraform change rather than an ad hoc portal edit.

## Operational Reviews

- Daily: failed or late runs, quarantine backlog, source delays.
- Weekly: SLO performance, recurring failure patterns, quality trends, unresolved alerts.
- Monthly: cost by domain/product, capacity, access exceptions, recovery evidence.
- Quarterly: restore exercise, access recertification, retention enforcement, SLO and runbook review.

