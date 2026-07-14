# Terraform Foundation

This root module provisions a compact reference foundation: resource group, ADLS Gen2 zones, Data Factory, Databricks, Azure SQL, Key Vault, Log Analytics, Application Insights, and a Linux Function App. It intentionally leaves enterprise landing-zone concerns such as hub/spoke networking, private DNS, policy assignment, and centralized identity modules to the consuming organization.

## Usage

```powershell
terraform init -backend-config=<environment-backend.hcl>
terraform plan -var-file=<environment.tfvars>
terraform apply <reviewed-plan-file>
```

Use separate remote state, identities, and variable files per environment. The committed `terraform.tfvars.example` contains no credentials. Production deployments should enable the optional private-network implementation before loading sensitive data.

