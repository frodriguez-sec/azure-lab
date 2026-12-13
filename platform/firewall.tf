# Outbound control. Made only when deploy_firewall is true, and it is the one
# part of the lab that must never be left on: about $0.40 an hour.
#
# Without this file the apps can open a connection to any address on the
# internet. With it, everything that leaves the apps subnet goes to the
# firewall, and the firewall allows only the names listed below.
#
# The list of names is Microsoft's published list for Container Apps:
# https://learn.microsoft.com/azure/container-apps/use-azure-firewall
# It is a starting point. The firewall's own log shows what was refused, and
# the list is corrected from that log, not from a guess.
#
# The address plan, continued from network.tf:
#   10.40.0.128/26  AzureFirewallSubnet             (Azure fixes the name and wants a /26)
#   10.40.0.192/26  AzureFirewallManagementSubnet   (the Basic tier needs it)
#   10.40.0.80 to 10.40.0.127 is still not used.

resource "azurerm_subnet" "firewall" {
  count = var.deploy_firewall ? 1 : 0

  name                 = "AzureFirewallSubnet"
  resource_group_name  = azurerm_resource_group.this.name
  virtual_network_name = azurerm_virtual_network.this.name
  address_prefixes     = ["10.40.0.128/26"]
}

resource "azurerm_subnet" "firewall_management" {
  count = var.deploy_firewall ? 1 : 0

  name                 = "AzureFirewallManagementSubnet"
  resource_group_name  = azurerm_resource_group.this.name
  virtual_network_name = azurerm_virtual_network.this.name
  address_prefixes     = ["10.40.0.192/26"]
}

# Two public addresses. One is the address the apps' outbound traffic appears
# to come from. The other is for Azure's own management of the firewall.
resource "azurerm_public_ip" "firewall" {
  for_each = var.deploy_firewall ? toset(["traffic", "management"]) : toset([])

  name                = "pip-${var.name_prefix}-firewall-${each.key}"
  location            = azurerm_resource_group.this.location
  resource_group_name = azurerm_resource_group.this.name
  allocation_method   = "Static"
  sku                 = "Standard"
}

# The rules live in a policy, not in the firewall. The tiers must match.
resource "azurerm_firewall_policy" "this" {
  count = var.deploy_firewall ? 1 : 0

  name                = "afwp-${var.name_prefix}"
  location            = azurerm_resource_group.this.location
  resource_group_name = azurerm_resource_group.this.name
  sku                 = "Basic"

  # The Basic tier can warn about a known bad address. It cannot refuse one.
  threat_intelligence_mode = "Alert"
}

resource "azurerm_firewall_policy_rule_collection_group" "apps" {
  count = var.deploy_firewall ? 1 : 0

  name               = "apps-outbound"
  firewall_policy_id = azurerm_firewall_policy.this[0].id
  priority           = 200

  # Anything not allowed here is refused. That is the firewall's default.
  application_rule_collection {
    name     = "container-apps-platform"
    priority = 200
    action   = "Allow"

    rule {
      name              = "microsoft-container-registry"
      source_addresses  = azurerm_subnet.apps.address_prefixes
      destination_fqdns = ["mcr.microsoft.com", "*.data.mcr.microsoft.com"]
      protocols {
        type = "Https"
        port = 443
      }
    }

    rule {
      name              = "platform-binaries"
      source_addresses  = azurerm_subnet.apps.address_prefixes
      destination_fqdns = ["packages.aks.azure.com", "acs-mirror.azureedge.net"]
      protocols {
        type = "Https"
        port = 443
      }
    }

    rule {
      name             = "lab-registry"
      source_addresses = azurerm_subnet.apps.address_prefixes
      destination_fqdns = [
        azurerm_container_registry.this.login_server,
        "*.blob.core.windows.net",
        "login.microsoft.com",
      ]
      protocols {
        type = "Https"
        port = 443
      }
    }

    # Each part asks Entra ID for its token through these names.
    rule {
      name             = "managed-identity"
      source_addresses = azurerm_subnet.apps.address_prefixes
      destination_fqdns = [
        "*.identity.azure.net",
        "login.microsoftonline.com",
        "*.login.microsoftonline.com",
        "*.login.microsoft.com",
      ]
      protocols {
        type = "Https"
        port = 443
      }
    }
  }

  # Here only until the Redis image is copied into the lab's registry.
  application_rule_collection {
    name     = "docker-hub-for-redis"
    priority = 300
    action   = "Allow"

    rule {
      name             = "docker-hub"
      source_addresses = azurerm_subnet.apps.address_prefixes
      destination_fqdns = [
        "hub.docker.com",
        "registry-1.docker.io",
        "production.cloudflare.docker.com",
      ]
      protocols {
        type = "Https"
        port = 443
      }
    }
  }
}

# The firewall itself is made by Microsoft's verified module. The module makes
# the firewall and its log setting. Everything that decides what the firewall
# does (the policy and rules above, the route below) is written here.
module "firewall" {
  source  = "Azure/avm-res-network-azurefirewall/azurerm"
  version = "0.5.0"
  count   = var.deploy_firewall ? 1 : 0

  name                = "afw-${var.name_prefix}"
  location            = azurerm_resource_group.this.location
  resource_group_name = azurerm_resource_group.this.name
  firewall_sku_name   = "AZFW_VNet"
  firewall_sku_tier   = "Basic"
  firewall_policy_id  = azurerm_firewall_policy.this[0].id

  # The module's default is three zones. The lab uses none. See decision record 13.
  firewall_zones = []

  ip_configurations = {
    traffic = {
      name                 = "traffic"
      subnet_id            = azurerm_subnet.firewall[0].id
      public_ip_address_id = azurerm_public_ip.firewall["traffic"].id
    }
  }

  firewall_management_ip_configuration = {
    name                 = "management"
    subnet_id            = azurerm_subnet.firewall_management[0].id
    public_ip_address_id = azurerm_public_ip.firewall["management"].id
  }

  # What the firewall allowed and refused, kept where it can be searched.
  diagnostic_settings = {
    workspace = {
      name                  = "diag-firewall"
      workspace_resource_id = azurerm_log_analytics_workspace.this.id
    }
  }

  # The module reports its use to Microsoft unless told not to.
  enable_telemetry = false

  # On 12 December 2026 a destroy stopped here: Azure was still changing
  # something that touches the firewall, and refused the delete. Two guards.
  # If Azure gives that answer, ask again.
  retry = {
    error_message_regex = ["AnotherOperationInProgress"]
  }

  # The rules are made before the firewall and removed after it, so the two
  # are never changed at the same moment.
  depends_on = [azurerm_firewall_policy_rule_collection_group.apps]
}

# The route that sends the apps' outbound traffic to the firewall. Traffic to
# the database stays inside the network and does not pass through it.
resource "azurerm_route_table" "apps" {
  count = var.deploy_firewall ? 1 : 0

  name                = "rt-${var.name_prefix}-apps"
  location            = azurerm_resource_group.this.location
  resource_group_name = azurerm_resource_group.this.name

  route {
    name                   = "everything-to-the-firewall"
    address_prefix         = "0.0.0.0/0"
    next_hop_type          = "VirtualAppliance"
    next_hop_in_ip_address = module.firewall[0].private_ip_address
  }
}

resource "azurerm_subnet_route_table_association" "apps" {
  count = var.deploy_firewall ? 1 : 0

  subnet_id      = azurerm_subnet.apps.id
  route_table_id = azurerm_route_table.apps[0].id

  # The rules must be in place before traffic is sent to the firewall.
  depends_on = [azurerm_firewall_policy_rule_collection_group.apps]
}
