# Reader is not quite enough to plan. To compare a container app with the
# configuration, the provider asks Azure for the app's secrets, and Reader
# does not include that action. Found by running a remote plan against a
# deployed lab.
#
# This role adds that one kind of action and nothing else. It is assigned only
# to the plan identity.
#
# Trade-off: a plan can now read container app secrets. The lab's apps hold
# none (they sign in to the database with managed identities), so the cost is
# low here. Revisit if an app is ever given a secret.
resource "azurerm_role_definition" "plan_extras" {
  name        = "Lab pipeline plan extras"
  scope       = data.azurerm_subscription.lab.id
  description = "Read actions that a Terraform plan needs and Reader lacks."

  permissions {
    actions = [
      "Microsoft.App/containerApps/listSecrets/action",
      "Microsoft.App/jobs/listSecrets/action",
    ]
  }

  assignable_scopes = [data.azurerm_subscription.lab.id]
}

resource "azurerm_role_assignment" "plan_extras" {
  scope              = data.azurerm_subscription.lab.id
  role_definition_id = azurerm_role_definition.plan_extras.role_definition_resource_id
  principal_id       = azurerm_user_assigned_identity.plan.principal_id
  principal_type     = "ServicePrincipal"
}
