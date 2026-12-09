# Connects Datadog to one Azure subscription, read-only, with no stored secret.
#
# What this creates:
#   1. An app registration in Entra that Datadog signs in as.
#   2. A federated credential on it, so Azure accepts a short-lived token from Datadog
#      in place of a password. Nothing to store, nothing to rotate.
#   3. The Monitoring Reader role for that app on the subscription. Read-only.
#   4. The matching record on the Datadog side.
#
# What this deliberately leaves out: Datadog's setup page also offers read access to the
# whole directory (users, groups, apps, policies) through Microsoft Graph. That is not
# needed to monitor Azure resources, so it is not granted here.

provider "azurerm" {
  features {}
  tenant_id       = var.tenant_id
  subscription_id = var.subscription_id
}

provider "azuread" {
  tenant_id = var.tenant_id
}

provider "datadog" {
  api_key = var.datadog_api_key
  app_key = var.datadog_user_credential
  api_url = var.datadog_api_url
}

resource "azuread_application" "datadog" {
  display_name = var.app_display_name
}

resource "azuread_application_federated_identity_credential" "datadog" {
  application_id = azuread_application.datadog.id
  display_name   = "datadog"
  description    = "Lets Datadog authenticate without a stored client secret"
  audiences      = ["api://AzureADTokenExchange"]
  issuer         = "https://oidc.datadoghq.com"
  subject        = "datadog-oidc:external-auth-id:${var.datadog_external_auth_id}"
}

resource "azuread_service_principal" "datadog" {
  client_id = azuread_application.datadog.client_id
}

resource "azurerm_role_assignment" "monitoring_reader" {
  scope                = "/subscriptions/${var.subscription_id}"
  role_definition_name = "Monitoring Reader"
  principal_id         = azuread_service_principal.datadog.object_id
}

resource "datadog_integration_azure" "this" {
  depends_on = [
    azurerm_role_assignment.monitoring_reader,
    azuread_application_federated_identity_credential.datadog,
  ]

  tenant_name             = var.tenant_id
  client_id               = azuread_application.datadog.client_id
  secretless_auth_enabled = true

  automute = true

  metrics_enabled         = true
  metrics_enabled_default = true
  usage_metrics_enabled   = true
  custom_metrics_enabled  = false

  resource_collection_enabled = true
  cspm_enabled                = false
}
