output "app_client_id" {
  description = "Client ID of the app registration Datadog signs in as."
  value       = azuread_application.datadog.client_id
}

output "monitoring_scope" {
  description = "What Datadog can read."
  value       = azurerm_role_assignment.monitoring_reader.scope
}
