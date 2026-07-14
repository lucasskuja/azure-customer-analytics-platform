resource "azurerm_resource_group" "platform" {
  name     = "rg-${local.prefix}-${var.location}"
  location = var.location
  tags     = local.common_tags
}

resource "azurerm_log_analytics_workspace" "platform" {
  name                = "log-${local.prefix}-${var.location}"
  location            = azurerm_resource_group.platform.location
  resource_group_name = azurerm_resource_group.platform.name
  sku                 = "PerGB2018"
  retention_in_days   = var.environment == "prod" ? 90 : 30
  tags                = local.common_tags
}

resource "azurerm_application_insights" "functions" {
  name                = "appi-${local.prefix}-${var.location}"
  location            = azurerm_resource_group.platform.location
  resource_group_name = azurerm_resource_group.platform.name
  workspace_id        = azurerm_log_analytics_workspace.platform.id
  application_type    = "web"
  tags                = local.common_tags
}

resource "azurerm_storage_account" "lake" {
  name                            = "st${local.compact}dl"
  resource_group_name             = azurerm_resource_group.platform.name
  location                        = azurerm_resource_group.platform.location
  account_tier                    = "Standard"
  account_replication_type        = var.environment == "prod" ? "ZRS" : "LRS"
  account_kind                    = "StorageV2"
  is_hns_enabled                  = true
  min_tls_version                 = "TLS1_2"
  shared_access_key_enabled       = false
  allow_nested_items_to_be_public = false
  tags                            = local.common_tags

  blob_properties {
    versioning_enabled = true

    delete_retention_policy {
      days = var.environment == "prod" ? 30 : 7
    }

    container_delete_retention_policy {
      days = var.environment == "prod" ? 30 : 7
    }
  }

  network_rules {
    default_action = "Deny"
    bypass         = ["AzureServices"]
  }
}

resource "azurerm_storage_container" "zones" {
  for_each = toset(["raw", "standardized", "curated", "quarantine"])

  name                  = each.value
  storage_account_id    = azurerm_storage_account.lake.id
  container_access_type = "private"
}

resource "azurerm_data_factory" "platform" {
  name                            = "adf-${local.prefix}-${var.instance_suffix}"
  location                        = azurerm_resource_group.platform.location
  resource_group_name             = azurerm_resource_group.platform.name
  public_network_enabled          = false
  managed_virtual_network_enabled = true
  tags                            = local.common_tags

  identity {
    type = "SystemAssigned"
  }
}

resource "azurerm_role_assignment" "adf_raw_contributor" {
  scope                = azurerm_storage_container.zones["raw"].resource_manager_id
  role_definition_name = "Storage Blob Data Contributor"
  principal_id         = azurerm_data_factory.platform.identity[0].principal_id
}

resource "azurerm_databricks_workspace" "platform" {
  name                          = "dbw-${local.prefix}-${var.location}"
  resource_group_name           = azurerm_resource_group.platform.name
  location                      = azurerm_resource_group.platform.location
  sku                           = var.databricks_sku
  public_network_access_enabled = false
  tags                          = local.common_tags
}

resource "azurerm_databricks_access_connector" "platform" {
  name                = "dac-${local.prefix}-${var.location}"
  resource_group_name = azurerm_resource_group.platform.name
  location            = azurerm_resource_group.platform.location
  tags                = local.common_tags

  identity {
    type = "SystemAssigned"
  }
}

resource "azurerm_role_assignment" "databricks_zone_access" {
  for_each = {
    raw          = "Storage Blob Data Reader"
    standardized = "Storage Blob Data Contributor"
    curated      = "Storage Blob Data Contributor"
    quarantine   = "Storage Blob Data Contributor"
  }

  scope                = azurerm_storage_container.zones[each.key].resource_manager_id
  role_definition_name = each.value
  principal_id         = azurerm_databricks_access_connector.platform.identity[0].principal_id
}

resource "azurerm_key_vault" "platform" {
  name                          = "kv-${local.compact}"
  location                      = azurerm_resource_group.platform.location
  resource_group_name           = azurerm_resource_group.platform.name
  tenant_id                     = data.azurerm_client_config.current.tenant_id
  sku_name                      = "standard"
  enable_rbac_authorization     = true
  purge_protection_enabled      = var.environment == "prod"
  soft_delete_retention_days    = 90
  public_network_access_enabled = false
  tags                          = local.common_tags
}

data "azurerm_client_config" "current" {}

resource "azurerm_mssql_server" "serving" {
  name                          = "sql-${local.prefix}-${var.instance_suffix}"
  resource_group_name           = azurerm_resource_group.platform.name
  location                      = azurerm_resource_group.platform.location
  version                       = "12.0"
  minimum_tls_version           = "1.2"
  public_network_access_enabled = false
  tags                          = local.common_tags

  azuread_administrator {
    login_username              = var.sql_admin_login
    object_id                   = var.sql_admin_object_id
    azuread_authentication_only = true
  }
}

resource "azurerm_mssql_database" "serving" {
  name                                = "sqldb-customer-analytics"
  server_id                           = azurerm_mssql_server.serving.id
  sku_name                            = var.sql_sku_name
  zone_redundant                      = var.environment == "prod" && var.sql_sku_name != "S0"
  storage_account_type                = var.environment == "prod" ? "Zone" : "Local"
  transparent_data_encryption_enabled = true
  tags                                = local.common_tags
}

resource "azurerm_storage_account" "functions" {
  name                            = "st${local.compact}fn"
  resource_group_name             = azurerm_resource_group.platform.name
  location                        = azurerm_resource_group.platform.location
  account_tier                    = "Standard"
  account_replication_type        = "LRS"
  min_tls_version                 = "TLS1_2"
  allow_nested_items_to_be_public = false
  tags                            = local.common_tags
}

resource "azurerm_service_plan" "functions" {
  name                = "asp-${local.prefix}-${var.location}"
  resource_group_name = azurerm_resource_group.platform.name
  location            = azurerm_resource_group.platform.location
  os_type             = "Linux"
  sku_name            = "Y1"
  tags                = local.common_tags
}

resource "azurerm_linux_function_app" "event_ingress" {
  name                       = "func-${local.prefix}-${var.instance_suffix}"
  resource_group_name        = azurerm_resource_group.platform.name
  location                   = azurerm_resource_group.platform.location
  service_plan_id            = azurerm_service_plan.functions.id
  storage_account_name       = azurerm_storage_account.functions.name
  storage_account_access_key = azurerm_storage_account.functions.primary_access_key
  https_only                 = true
  tags                       = local.common_tags

  identity {
    type = "SystemAssigned"
  }

  site_config {
    application_insights_connection_string = azurerm_application_insights.functions.connection_string
    minimum_tls_version                     = "1.2"

    application_stack {
      python_version = "3.11"
    }
  }

  app_settings = {
    RAW_STORAGE_ACCOUNT_URL = azurerm_storage_account.lake.primary_blob_endpoint
  }
}

resource "azurerm_role_assignment" "function_raw_contributor" {
  scope                = azurerm_storage_container.zones["raw"].resource_manager_id
  role_definition_name = "Storage Blob Data Contributor"
  principal_id         = azurerm_linux_function_app.event_ingress.identity[0].principal_id
}
