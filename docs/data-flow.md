# Data Flow And Processing Model

## End-To-End Flow

```mermaid
sequenceDiagram
    participant S as Source
    participant A as ADF / Function
    participant R as Raw ADLS
    participant D as Databricks
    participant C as Curated Delta
    participant Q as Azure SQL
    participant M as Monitoring

    A->>A: Read committed watermark
    A->>S: Extract bounded interval
    S-->>A: Records + source metadata
    A->>R: Write immutable batch
    A->>M: Emit run and volume metrics
    A->>D: Start job with batch manifest
    D->>D: Validate contract and quarantine rejects
    D->>C: MERGE standardized and curated tables
    D->>M: Emit quality and freshness metrics
    D->>Q: Publish affected serving slice
    Q-->>D: Commit success
    D->>A: Mark watermark committed
```

The watermark advances only after all required products publish successfully. A failed run retains its candidate watermark and batch manifest for replay.

## Ingestion Patterns

| Pattern | Domains | Control and replay behavior |
|---|---|---|
| Incremental database extract | Orders, customer master | High-watermark plus deterministic tie-breaker; bounded query interval |
| REST API pagination | Marketing, support | Cursor/checkpoint captured per page; rate limits and `Retry-After` honored |
| Webhook/event ingress | Subscriptions, engagement | Function validates envelope and writes immutable event; source event ID deduplicates downstream |
| File drop | Bulk backfills/reference data | File manifest, checksum, expected naming, and arrival-completeness gate |

Full snapshots are used only where a source cannot expose reliable change tracking. Snapshot comparison occurs after landing so source extraction and change detection remain independently recoverable.

## Raw Layer

Raw data is source-faithful and append-only. Transformations never overwrite landed payloads. A typical path is:

```text
abfss://raw@<account>.dfs.core.windows.net/<domain>/<entity>/ingest_date=YYYY-MM-DD/run_id=<uuid>/part-*.json
```

Each batch records:

- `run_id`, `batch_id`, `source_system`, and `source_entity`
- extraction interval or event offset
- source file/page/event identifiers
- ingestion timestamp in UTC
- record count, byte count, checksum where available, and schema fingerprint
- status and error reference

Payload metadata is kept outside business fields to avoid falsely presenting ingestion attributes as source facts.

## Standardized Layer

Databricks validates the contract by loading the versioned YAML contract for the domain entity, casting fields to declared types, evaluating controlled quality rules, writing rule-level results, normalizing timestamps to UTC, standardizing currency/unit codes, applying deterministic deduplication, and mapping source identifiers to conformed keys. Personally identifiable information is minimized or tokenized according to consumer need.

Delta `MERGE` operations use a business key plus source change sequence or timestamp. Deletes are represented explicitly. Late events are accepted within a documented lookback window; affected partitions and downstream aggregates are recomputed.

Rejected rows are written to quarantine with `reason_code` or failed `rule_id`, `run_id`, `contract_version`, source pointer, and safe diagnostic context. Sensitive payload values are not copied into operational logs.

## Curated Layer

Curated models express agreed business semantics:

- `dim_customer`: canonical identity, current profile, consent, acquisition attributes.
- `fact_order`: one row per order or order line with recognized/refunded value.
- `fact_subscription_event`: lifecycle transition history.
- `fact_engagement_daily`: aggregated feature and session activity.
- `fact_marketing_touchpoint`: channel interactions and attribution inputs.
- `fact_support_ticket`: support demand, severity, and response/resolution measures.
- `customer_360`: current cross-domain customer summary.
- `customer_value_features`: reproducible LTV/churn feature snapshot, not model output.
- `acquisition_funnel_daily` and `retention_cohort_monthly`: governed KPI products.

Customer identity resolution is deterministic in the baseline implementation: trusted CRM ID, authenticated account ID, then normalized verified email hash. Probabilistic matching is excluded until stewardship, evaluation, and correction workflows exist.

## Serving Layer

Azure SQL exposes schemas by product rather than source. Consumers receive access to views or stored procedures, not base load tables. Publication uses staging tables plus transactional rename/view-switch semantics so dashboards never observe partially loaded data.

Serving contracts include column descriptions, units, timezone, freshness, owner, and breaking-change policy. Power BI incremental refresh can align with curated partition keys; direct lake access is reserved for engineering, data science, or explicitly governed use cases.

## Incremental And Backfill Semantics

1. ADF reads the last committed watermark.
2. It derives a closed-open interval `[from, to)` and writes a run manifest.
3. Extraction lands data under a unique `run_id`.
4. Databricks validates and merges using deterministic keys.
5. Curated jobs rebuild only impacted customers and date windows.
6. Serving publish succeeds atomically.
7. The control store commits `to` as the next watermark.

Backfills specify source interval, affected products, expected volume, and an incident/change reference. They use isolated `run_id` values and the same transformation code as routine runs. A backfill never silently advances the routine watermark.

## Semantic Definitions

Metric definitions are versioned with the product. Examples:

- **Active customer:** customer with a completed order, active paid subscription, or qualifying product activity in the defined lookback window.
- **Logo retention:** customers active at period end divided by customers active at period start, excluding documented eligibility changes.
- **Gross revenue retention:** retained recurring revenue excluding expansion, with currency normalized at the agreed rate date.
- **Conversion:** eligible entities reaching the target stage divided by eligible entities entering the funnel; identity and attribution windows are explicit.

Definitions remain intentionally parameterized until business owners approve values such as lookback periods and attribution models.
