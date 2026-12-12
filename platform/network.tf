provider "azurerm" {
  features {}
  tenant_id       = var.tenant_id
  subscription_id = var.subscription_id
}

# The second provider. Only Microsoft's firewall module uses it.
provider "azapi" {
  tenant_id       = var.tenant_id
  subscription_id = var.subscription_id
}

resource "azurerm_resource_group" "this" {
  name     = "rg-${var.name_prefix}-lab"
  location = var.location
}

# One private network. Nothing in it has a public address except the ingest
# service's front door, which Container Apps provides.
#
# The address plan is sized to need, with room left over:
#   10.40.0.0/24    the whole network             256 addresses
#   10.40.0.0/26    snet-apps                      64  (Container Apps needs a /27 or larger)
#   10.40.0.64/28   snet-database                  16  (the smallest PostgreSQL accepts)
#   10.40.0.80 up   not used                           (kept for later subnets)
# A small range is less likely to overlap with another network joined to this
# one later.
resource "azurerm_virtual_network" "this" {
  name                = "vnet-${var.name_prefix}"
  location            = azurerm_resource_group.this.location
  resource_group_name = azurerm_resource_group.this.name
  address_space       = ["10.40.0.0/24"]
}

# Each managed service gets a subnet handed over to it ("delegated"). Azure
# then places that service's machines inside the network.
resource "azurerm_subnet" "apps" {
  name                 = "snet-apps"
  resource_group_name  = azurerm_resource_group.this.name
  virtual_network_name = azurerm_virtual_network.this.name
  address_prefixes     = ["10.40.0.0/26"]

  delegation {
    name = "container-apps"

    service_delegation {
      name    = "Microsoft.App/environments"
      actions = ["Microsoft.Network/virtualNetworks/subnets/join/action"]
    }
  }
}

resource "azurerm_subnet" "database" {
  name                 = "snet-database"
  resource_group_name  = azurerm_resource_group.this.name
  virtual_network_name = azurerm_virtual_network.this.name
  address_prefixes     = ["10.40.0.64/28"]

  delegation {
    name = "postgresql"

    service_delegation {
      name    = "Microsoft.DBforPostgreSQL/flexibleServers"
      actions = ["Microsoft.Network/virtualNetworks/subnets/join/action"]
    }
  }
}

# A firewall on the database subnet. The database already has no public
# address. This adds the rule inside the network: only the apps subnet may
# reach it, and only on the PostgreSQL port. Without the second rule, Azure's
# default would let anything in the network connect.
resource "azurerm_network_security_group" "database" {
  name                = "nsg-${var.name_prefix}-database"
  location            = azurerm_resource_group.this.location
  resource_group_name = azurerm_resource_group.this.name

  security_rule {
    name                       = "allow-postgresql-from-apps"
    priority                   = 100
    direction                  = "Inbound"
    access                     = "Allow"
    protocol                   = "Tcp"
    source_address_prefixes    = azurerm_subnet.apps.address_prefixes
    source_port_range          = "*"
    destination_address_prefix = "*"
    destination_port_range     = "5432"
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

resource "azurerm_subnet_network_security_group_association" "database" {
  subnet_id                 = azurerm_subnet.database.id
  network_security_group_id = azurerm_network_security_group.database.id
}

# The database has no public name. This private zone is how things inside the
# network find it.
resource "azurerm_private_dns_zone" "database" {
  name                = "${var.name_prefix}-${var.unique_suffix}.private.postgres.database.azure.com"
  resource_group_name = azurerm_resource_group.this.name
}

resource "azurerm_private_dns_zone_virtual_network_link" "database" {
  name                = "link-${var.name_prefix}"
  private_dns_zone_id = azurerm_private_dns_zone.database.id
  virtual_network_id  = azurerm_virtual_network.this.id
}
