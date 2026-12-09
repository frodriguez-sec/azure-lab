variable "tenant_id" {
  description = "Entra tenant that owns the subscription. Terraform refuses to run against any other tenant."
  type        = string
}

variable "subscription_id" {
  description = "Azure subscription Datadog is allowed to read."
  type        = string
}

variable "datadog_external_auth_id" {
  description = "Identifier Datadog issues for this Datadog organization. Azure trusts sign-ins from Datadog only when they carry it."
  type        = string
}

variable "datadog_api_url" {
  description = "Datadog site API address."
  type        = string
  default     = "https://api.datadoghq.com"
}

variable "app_display_name" {
  description = "Name shown in Entra for the app registration Datadog signs in as."
  type        = string
  default     = "datadog-azure-monitoring"
}

# The two Datadog keys are read from the environment (TF_VAR_datadog_api_key and
# TF_VAR_datadog_user_credential). They are never written to a file in this folder.
variable "datadog_api_key" {
  description = "Datadog API key."
  type        = string
  sensitive   = true
}

variable "datadog_user_credential" {
  description = "Datadog application key."
  type        = string
  sensitive   = true
}
