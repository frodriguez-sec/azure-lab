variable "tenant_id" {
  description = "The directory the lab subscription belongs to."
  type        = string
}

variable "subscription_id" {
  description = "The lab subscription. The identities get rights here and nowhere else."
  type        = string
}

variable "location" {
  description = "Azure region for the identities. Use the same region as the lab."
  type        = string
}

# The three names below make up the exact string Azure checks before it lets a
# run sign in. They must match the HCP Terraform organisation, project and
# workspace character for character, including capitals and spaces.
variable "tfc_organization" {
  description = "HCP Terraform organisation name."
  type        = string
}

variable "tfc_project" {
  description = "HCP Terraform project name, as shown on the workspace page."
  type        = string
}

variable "tfc_workspace" {
  description = "HCP Terraform workspace name."
  type        = string
}
