# One-time setup for the lab's pipeline. Applied by hand, by an administrator,
# from a workstation. It creates the two identities that HCP Terraform uses to
# plan and apply the platform configuration, and nothing else.
#
# State for this folder is local and is not committed. It holds no secrets:
# these identities have no passwords or keys to store.
terraform {
  required_version = ">= 1.11.0"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = ">= 5.0.0"
    }
  }
}

provider "azurerm" {
  features {}
  tenant_id       = var.tenant_id
  subscription_id = var.subscription_id
}
