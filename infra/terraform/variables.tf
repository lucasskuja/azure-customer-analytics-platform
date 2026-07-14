variable "project_name" {
  description = "Short workload name used in resource names."
  type        = string
  default     = "customer-analytics"
}

variable "environment" {
  description = "Deployment environment."
  type        = string

  validation {
    condition     = contains(["dev", "test", "prod"], var.environment)
    error_message = "environment must be dev, test, or prod."
  }
}

variable "location" {
  description = "Primary Azure region."
  type        = string
  default     = "eastus2"
}

variable "instance_suffix" {
  description = "Globally unique lowercase suffix used by globally named resources."
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9]{4,10}$", var.instance_suffix))
    error_message = "instance_suffix must contain 4-10 lowercase letters or digits."
  }
}

variable "owner" {
  description = "Team accountable for the deployed resources."
  type        = string
  default     = "data-platform"
}

variable "cost_center" {
  description = "Cost allocation identifier."
  type        = string
  default     = "analytics"
}

variable "sql_admin_login" {
  description = "Microsoft Entra administrator login name for Azure SQL."
  type        = string
}

variable "sql_admin_object_id" {
  description = "Microsoft Entra object ID for the Azure SQL administrator."
  type        = string
}

variable "sql_sku_name" {
  description = "Azure SQL database SKU."
  type        = string
  default     = "S0"
}

variable "databricks_sku" {
  description = "Azure Databricks workspace SKU."
  type        = string
  default     = "premium"
}

