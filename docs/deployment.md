# Deployment And Release Model

## Release Principles

- Pull requests are the change boundary; direct production edits are prohibited.
- CI validates Terraform, Python, JSON, SQL, and data contracts before review completion.
- GitHub Actions authenticates to Azure with OIDC and environment-scoped identities.
- The same versioned artifacts are promoted through environments.
- Infrastructure plans are reviewed; production uses a protected GitHub environment approval.
- Data and schema changes follow backward-compatible expand/migrate/contract releases.

## Deployment Sequence

```mermaid
flowchart TD
    PR["Pull request"] --> VALIDATE["Static validation + unit tests"]
    VALIDATE --> TFPLAN["Terraform plan"]
    TFPLAN --> REVIEW["Plan and owner review"]
    REVIEW --> MERGE["Merge / immutable release"]
    MERGE --> INFRA["Terraform apply"]
    INFRA --> ADF["Publish ADF resources"]
    ADF --> DBX["Deploy Databricks jobs/code"]
    DBX --> SQL["Apply compatible SQL migrations"]
    SQL --> FUNC["Deploy Function package"]
    FUNC --> SMOKE["Connectivity + contract smoke tests"]
    SMOKE --> OBS["Verify telemetry and freshness marker"]
```

Infrastructure is deployed before dependent application assets. Destructive changes require explicit review. Triggers are enabled only after connections and smoke checks succeed.

## Environment Inputs

Environment-specific values include subscription, region, CIDRs, SKUs, retention, alert destinations, domain names, and federated identity IDs. Secrets are resolved from Key Vault at runtime. Terraform state uses a dedicated encrypted Azure Storage backend with locking and restricted access; backend configuration is supplied by the workflow and is not committed.

## GitHub Environment Controls

Recommended environments are `development`, `test`, and `production`. Production requires reviewers, branch protection, and environment-scoped Azure identifiers. Repository variables may contain non-secret IDs; no client secret is required when OIDC federation is configured.

Expected deployment variables:

```text
AZURE_CLIENT_ID
AZURE_TENANT_ID
AZURE_SUBSCRIPTION_ID
TF_STATE_RESOURCE_GROUP
TF_STATE_STORAGE_ACCOUNT
TF_STATE_CONTAINER
```

## Validation Gates

| Gate | Evidence |
|---|---|
| Repository validation | Passing CI for JSON, Python, contracts, SQL conventions, Terraform format/validate |
| Infrastructure review | Saved plan and reviewer approval |
| Data compatibility | Contract diff and backward-compatibility result |
| Deployment smoke | Identity access, storage write/read, job submission, SQL migration version |
| Product verification | Critical quality rules and publication freshness marker |
| Observability | Logs correlated by deployment version; no new high-severity alerts |

## Rollback

Application rollback redeploys the last known-good immutable artifact. Compatible database objects remain in place until the contract window ends. A failed infrastructure deployment is corrected through a new reviewed Terraform change. Data changes use bounded Delta restore or deterministic replay from raw after assessing downstream consumption; watermark state is never advanced manually without reconciliation evidence.

