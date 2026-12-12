# Holds the sensors container image. The admin account stays off: each part
# pulls with its own identity.
resource "azurerm_container_registry" "this" {
  name                = "cr${var.name_prefix}${var.unique_suffix}"
  location            = azurerm_resource_group.this.location
  resource_group_name = azurerm_resource_group.this.name
  sku                 = "Basic"
  admin_enabled       = false
}

# Pull only. No identity here can push an image or change the registry.
resource "azurerm_role_assignment" "pull" {
  for_each = azurerm_user_assigned_identity.part

  scope                = azurerm_container_registry.this.id
  role_definition_name = "AcrPull"
  principal_id         = each.value.principal_id
}
