output "registry" {
  description = "Where to push the sensors image."
  value       = azurerm_container_registry.this.login_server
}

output "ingest_url" {
  description = "Address of the ingest service, once deploy_apps is true."
  value       = var.deploy_apps ? "https://${azurerm_container_app.api[0].ingress[0].fqdn}" : null
}

output "database_host" {
  description = "Private name of the database. It resolves only inside the network."
  value       = azurerm_postgresql_flexible_server.this.fqdn
}

output "start_setup_job" {
  description = "Command that starts the database setup job, once deploy_setup_job is true."
  value       = var.deploy_setup_job ? "az containerapp job start --name ${azurerm_container_app_job.setup[0].name} --resource-group ${azurerm_resource_group.this.name}" : null
}

output "identities" {
  description = "The three identities and what each is for."
  value       = { for part, identity in azurerm_user_assigned_identity.part : part => identity.name }
}
