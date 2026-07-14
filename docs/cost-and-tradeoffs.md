# Cost And Trade-Offs

## Decision Framework

Technology choices are evaluated against business freshness, recoverability, security, team operability, workload shape, and total cost. Lowest unit price is not the same as lowest operating cost; complexity and incident recovery are included in the decision.

## Primary Trade-Offs

### Azure SQL Versus Synapse Or Databricks SQL

Azure SQL is the reference serving layer because customer analytics marts are relational, consumption concurrency is predictable, and broad SQL/Power BI compatibility matters. It also creates another data copy and has scale limits. Synapse serverless is attractive for intermittent lake queries; dedicated pools suit sustained warehouse workloads; Databricks SQL reduces movement when consumers can use a lakehouse-native endpoint. The serving engine should be revisited when concurrency, data volume, latency, or consumer tooling changes.

### ADF Versus Databricks Workflows

ADF owns external integration and top-level dependencies because managed connectors, triggers, monitoring, and integration runtimes reduce custom code. Databricks Workflows owns transformation task graphs close to compute. This boundary avoids duplicating detailed transformation logic in ADF while keeping external ingestion visible to operators.

### Batch Versus Streaming

Daily micro-batch meets executive reporting, retention, and most segmentation needs at substantially lower operational complexity. Event Hubs and Structured Streaming should be introduced only for a use case with a response-time requirement, such as in-session intervention or rapid churn-risk activation. Streaming does not remove the need for replay, contracts, or batch reconciliation.

### Immutable Raw Storage

Source-faithful retention consumes additional storage but supports audit, reprocessing, debugging, and independence from source retention windows. ADLS lifecycle rules transition cold historical objects and delete them only according to approved retention. Curated duplicates are justified by query performance and stable consumer contracts.

### Deterministic Identity Resolution

Deterministic keys are explainable and operationally safe but leave some identities unmatched. Probabilistic matching could improve coverage at the cost of false merges, stewardship workflows, bias evaluation, and reproducibility. It remains a future capability rather than an opaque baseline feature.

## Cost Controls

| Cost driver | Control |
|---|---|
| Databricks compute | Job clusters, autoscaling caps, cluster policies, Photon evaluation, spot workers for replay-safe tasks |
| ADLS capacity/transactions | Lifecycle tiers, right-sized files, avoid excessive listing, retention by classification |
| ADF activity/data movement | Metadata-driven pipelines, incremental extraction, appropriate integration runtime sizing |
| Azure SQL | Serverless or provisioned tier based on measured duty cycle, indexed serving tables, workload monitoring |
| Monitoring ingestion | Structured high-value logs, sampling for verbose traces, retention by operational/legal need |
| Network egress | Co-locate resources, private endpoints, avoid unnecessary cross-region/domain copies |

All resources carry `environment`, `workload`, `owner`, `cost_center`, and `data_classification` tags. Budgets and anomaly alerts are defined per environment; product-level chargeback/showback uses run and cluster tags.

## Performance Choices

- Partition on common bounded filters such as event date, not high-cardinality customer IDs.
- Compact small files and optimize only tables that show measurable scan benefit.
- Use incremental merges with late-arrival windows instead of full rebuilds.
- Precompute stable executive aggregates; retain detail in curated Delta.
- Separate ingestion, transformation, and ad hoc compute policies to prevent workload interference.
- Scale from observed duration, queueing, and SLO risk rather than permanent peak sizing.

## Known Limitations

- The repository models one Azure region and a batch-first baseline.
- Terraform demonstrates core resources but production landing zones, policy assignments, network topology, and organization-specific DNS are external concerns.
- The example identity model does not implement probabilistic linkage or manual stewardship.
- Power BI semantic models and Purview automation are described as integration targets rather than shipped artifacts.
- Example thresholds and SLAs require validation with real source behavior and business owners.

