locals {
  workload = "aca"
  prefix   = "${local.workload}-${var.environment}"
  compact  = "${local.workload}${var.environment}${var.instance_suffix}"

  common_tags = {
    environment         = var.environment
    workload            = var.project_name
    owner               = var.owner
    cost_center         = var.cost_center
    data_classification = "restricted"
    managed_by          = "terraform"
  }
}

