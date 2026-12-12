# Three identities, one for each job to be done. None has a password or a key:
# Azure holds the credential and gives each part a short-lived token.
#
#   setup   administers the database. Only the setup job uses it.
#   ingest  the ingest service. In the database it can read the newest reports.
#   worker  the worker. In the database it can write reports.
#
# What "ingest" and "worker" may do in the database is set by the setup job,
# from one table in sensors/app/setup_database.py.
locals {
  parts = toset(["setup", "ingest", "worker"])
}

resource "azurerm_user_assigned_identity" "part" {
  for_each = local.parts

  name                = "id-${var.name_prefix}-${each.key}"
  location            = azurerm_resource_group.this.location
  resource_group_name = azurerm_resource_group.this.name
}

resource "azurerm_postgresql_flexible_server" "this" {
  name                = "psql-${var.name_prefix}-${var.unique_suffix}"
  location            = azurerm_resource_group.this.location
  resource_group_name = azurerm_resource_group.this.name
  version             = "16"
  sku_name            = "B_Standard_B1ms"
  storage_mb          = 32768

  # Inside the network only.
  delegated_subnet_id           = azurerm_subnet.database.id
  private_dns_zone_id           = azurerm_private_dns_zone.database.id
  public_network_access_enabled = false

  # Sign-in with Entra identities only. There is no database password to leak.
  authentication {
    active_directory_auth_enabled = true
    password_auth_enabled         = false
    tenant_id                     = var.tenant_id
  }

  depends_on = [
    azurerm_private_dns_zone_virtual_network_link.database,
    azurerm_subnet_network_security_group_association.database,
  ]

  # Azure chooses the availability zone when it makes the server. This file
  # names none, so do not treat Azure's choice as a difference to undo.
  lifecycle {
    ignore_changes = [zone]
  }
}

# The setup identity is the only administrator. The database cannot be reached
# from outside the network, so the setup job runs inside it, as this identity,
# and makes the two lesser roles.
resource "azurerm_postgresql_flexible_server_active_directory_administrator" "setup" {
  server_name         = azurerm_postgresql_flexible_server.this.name
  resource_group_name = azurerm_resource_group.this.name
  tenant_id           = var.tenant_id
  object_id           = azurerm_user_assigned_identity.part["setup"].principal_id
  principal_name      = azurerm_user_assigned_identity.part["setup"].name
  principal_type      = "ServicePrincipal"
}

resource "azurerm_postgresql_flexible_server_database" "tracks" {
  name      = "tracks"
  server_id = azurerm_postgresql_flexible_server.this.id
}
