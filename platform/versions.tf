terraform {
  required_version = ">= 1.9.0"

  required_providers {
    azurerm = {
      source = "hashicorp/azurerm"
      # Written against the 5.x arguments (checked against the 5.16.0 documentation).
      version = ">= 5.0.0"
    }
  }
}
