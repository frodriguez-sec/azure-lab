variable "tenant_id" {
  description = "Entra tenant that owns the subscription."
  type        = string
}

variable "subscription_id" {
  description = "Subscription the platform is created in."
  type        = string
}

variable "location" {
  description = "Azure region for everything in this folder."
  type        = string
}

variable "name_prefix" {
  description = "Short name used at the start of every resource name."
  type        = string
  default     = "sensors"

  validation {
    condition     = can(regex("^[a-z][a-z0-9]{2,11}$", var.name_prefix))
    error_message = "Use 3 to 12 lowercase letters or digits, starting with a letter."
  }
}

variable "unique_suffix" {
  description = "A few lowercase letters or digits. The registry and database names must be unique across all of Azure, and this makes them so."
  type        = string

  validation {
    condition     = can(regex("^[a-z0-9]{3,8}$", var.unique_suffix))
    error_message = "Use 3 to 8 lowercase letters or digits."
  }
}

variable "allowed_source_cidr" {
  description = "The only address range allowed to reach the ingest service, for example 203.0.113.7/32. Everything else is refused at the door."
  type        = string
}

variable "deploy_setup_job" {
  description = "Leave false for the first apply, which creates the registry. Build and push the image, then set true to create the database setup job. Start the job and read its output before the next step."
  type        = bool
  default     = false
}

variable "deploy_apps" {
  description = "Set true after the setup job has completed. Creates the ingest service and the worker."
  type        = bool
  default     = false

  validation {
    condition     = !var.deploy_apps || var.deploy_setup_job
    error_message = "The service and the worker need the roles that the setup job makes. Set deploy_setup_job = true as well."
  }
}

variable "deploy_firewall" {
  description = "Make the outbound firewall and send the apps' traffic through it. It costs about $0.40 an hour, so it is off unless asked for."
  type        = bool
  default     = false
}

variable "registry_private" {
  description = "Close the registry's public path and reach it through a private endpoint. Set true only after the image is built: the build uses the public path. Uses the Premium tier."
  type        = bool
  default     = false
}

variable "image_tag" {
  description = "Tag of the sensors image in the registry."
  type        = string
  default     = "v1"
}

variable "queue_max_batches" {
  description = "How many batches may wait in Redis before the service answers 503."
  type        = number
  default     = 200
}

variable "alert_email" {
  description = "Where budget warnings are sent. Set it in terraform.tfvars, which is not in git."
  type        = string

  validation {
    condition     = can(regex("^[^@ ]+@[^@ ]+\\.[^@ ]+$", var.alert_email))
    error_message = "Give one email address."
  }
}

variable "monthly_budget_usd" {
  description = "Monthly budget for the lab's resource group, in US dollars. Email is sent at 50, 80 and 100 percent."
  type        = number
  default     = 25
}

variable "budget_start_date" {
  description = "First day of the month the budget starts in, as 2026-12-01T00:00:00Z."
  type        = string
  default     = "2026-12-01T00:00:00Z"
}

variable "log_daily_cap_gb" {
  description = "The most log data the workspace takes in per day, in gigabytes."
  type        = number
  default     = 0.5
}
