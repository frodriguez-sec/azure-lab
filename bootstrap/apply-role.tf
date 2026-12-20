# The apply identity does not get the built-in Contributor role. Contributor
# can add a trust entry to a managed identity, so anyone who controlled the
# pipeline for a short time could add their own and keep access afterwards.
#
# This role is Contributor without that right. Its exclusions start from the
# built-in role's own list, read from Azure, so it stays in step with Microsoft.
data "azurerm_role_definition" "contributor" {
  name  = "Contributor"
  scope = data.azurerm_subscription.lab.id
}

resource "azurerm_role_definition" "apply" {
  name        = "Lab pipeline apply"
  scope       = data.azurerm_subscription.lab.id
  description = "Contributor, without the right to change who a managed identity trusts."

  permissions {
    actions = data.azurerm_role_definition.contributor.permissions[0].actions

    not_actions = concat(
      data.azurerm_role_definition.contributor.permissions[0].not_actions,
      [
        "Microsoft.ManagedIdentity/userAssignedIdentities/federatedIdentityCredentials/write",
        "Microsoft.ManagedIdentity/userAssignedIdentities/federatedIdentityCredentials/delete",
      ],
    )
  }

  assignable_scopes = [data.azurerm_subscription.lab.id]
}

# A delete lock on the group that holds the two pipeline identities. The apply
# identity cannot remove a lock, so it cannot delete the identities or the group.
#
# An administrator who needs to delete something in this group removes the lock
# first, on purpose.
resource "azurerm_management_lock" "pipeline" {
  name       = "pipeline-identities"
  scope      = azurerm_resource_group.pipeline.id
  lock_level = "CanNotDelete"
  notes      = "Holds the identities the pipeline signs in as. Remove this lock only to change them."

  depends_on = [
    azurerm_federated_identity_credential.plan,
    azurerm_federated_identity_credential.apply,
  ]
}
