terraform {
  # 1.11 is what Microsoft's firewall module needs.
  required_version = ">= 1.11.0"

  required_providers {
    azurerm = {
      source = "hashicorp/azurerm"
      # Written against the 5.x arguments (checked against the 5.16.0 documentation).
      version = ">= 5.0.0"
    }
    # Used only by Microsoft's firewall module (firewall.tf).
    azapi = {
      source  = "Azure/azapi"
      version = "~> 2.12"
    }
  }
}
