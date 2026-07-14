output "resource_group_name" {
  value = azurerm_resource_group.platform.name
}

output "data_factory_name" {
  value = azurerm_data_factory.platform.name
}

output "data_lake_account_name" {
  value = azurerm_storage_account.lake.name
}

output "databricks_workspace_url" {
  value = azurerm_databricks_workspace.platform.workspace_url
}

output "sql_server_fqdn" {
  value = azurerm_mssql_server.serving.fully_qualified_domain_name
}

output "function_app_name" {
  value = azurerm_linux_function_app.event_ingress.name
}

