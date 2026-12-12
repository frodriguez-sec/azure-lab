# Holds the sensors container image. The admin account stays off: each part
# pulls with its own identity.
#
# With registry_private = true the registry is reachable only from inside the
# network, through a private endpoint. That needs the Premium tier. The image
# has to be built first, while the public path is still open: az acr build
# sends the code to the registry over that path.
resource "azurerm_container_registry" "this" {
  name                = "cr${var.name_prefix}${var.unique_suffix}"
  location            = azurerm_resource_group.this.location
  resource_group_name = azurerm_resource_group.this.name
  sku                 = var.registry_private ? "Premium" : "Basic"
  admin_enabled       = false

  public_network_access_enabled = !var.registry_private
}

# Pull only. No identity here can push an image or change the registry.
resource "azurerm_role_assignment" "pull" {
  for_each = azurerm_user_assigned_identity.part

  scope                = azurerm_container_registry.this.id
  role_definition_name = "AcrPull"
  principal_id         = each.value.principal_id
}

# --- The private path to the registry --------------------------------------
#
# The address plan, continued from network.tf:
#   10.40.0.80/28   snet-endpoints   16 addresses, for private endpoints
#   10.40.0.96 to 10.40.0.127 is still not used.

resource "azurerm_subnet" "endpoints" {
  count = var.registry_private ? 1 : 0

  name                 = "snet-endpoints"
  resource_group_name  = azurerm_resource_group.this.name
  virtual_network_name = azurerm_virtual_network.this.name
  address_prefixes     = ["10.40.0.80/28"]

  # Without this, the rules below would not apply to a private endpoint.
  private_endpoint_network_policies = "NetworkSecurityGroupEnabled"
}

# Only the apps subnet may reach the endpoints, and only over HTTPS.
resource "azurerm_network_security_group" "endpoints" {
  count = var.registry_private ? 1 : 0

  name                = "nsg-${var.name_prefix}-endpoints"
  location            = azurerm_resource_group.this.location
  resource_group_name = azurerm_resource_group.this.name

  security_rule {
    name                       = "allow-https-from-apps"
    priority                   = 100
    direction                  = "Inbound"
    access                     = "Allow"
    protocol                   = "Tcp"
    source_address_prefixes    = azurerm_subnet.apps.address_prefixes
    source_port_range          = "*"
    destination_address_prefix = "*"
    destination_port_range     = "443"
  }

  security_rule {
    name                       = "deny-all-other-inbound"
    priority                   = 4096
    direction                  = "Inbound"
    access                     = "Deny"
    protocol                   = "*"
    source_address_prefix      = "*"
    source_port_range          = "*"
    destination_address_prefix = "*"
    destination_port_range     = "*"
  }
}

resource "azurerm_subnet_network_security_group_association" "endpoints" {
  count = var.registry_private ? 1 : 0

  subnet_id                 = azurerm_subnet.endpoints[0].id
  network_security_group_id = azurerm_network_security_group.endpoints[0].id
}

# Inside the network, the registry's name must lead to its private address.
# Azure fixes the name of this zone.
resource "azurerm_private_dns_zone" "registry" {
  count = var.registry_private ? 1 : 0

  name                = "privatelink.azurecr.io"
  resource_group_name = azurerm_resource_group.this.name
}

resource "azurerm_private_dns_zone_virtual_network_link" "registry" {
  count = var.registry_private ? 1 : 0

  name                = "link-${var.name_prefix}-registry"
  private_dns_zone_id = azurerm_private_dns_zone.registry[0].id
  virtual_network_id  = azurerm_virtual_network.this.id
}

resource "azurerm_private_endpoint" "registry" {
  count = var.registry_private ? 1 : 0

  name                = "pe-${var.name_prefix}-registry"
  location            = azurerm_resource_group.this.location
  resource_group_name = azurerm_resource_group.this.name
  subnet_id           = azurerm_subnet.endpoints[0].id

  private_service_connection {
    name                           = "registry"
    private_connection_resource_id = azurerm_container_registry.this.id
    subresource_names              = ["registry"]
    is_manual_connection           = false
  }

  private_dns_zone_group {
    name                 = "default"
    private_dns_zone_ids = [azurerm_private_dns_zone.registry[0].id]
  }

  depends_on = [
    azurerm_private_dns_zone_virtual_network_link.registry,
    azurerm_subnet_network_security_group_association.endpoints,
  ]
}
