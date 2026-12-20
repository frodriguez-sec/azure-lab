data "azurerm_subscription" "lab" {}

# Looked up by name so the role's ID is read from Azure, not typed from memory.
data "azurerm_role_definition" "registry_pull" {
  name  = "AcrPull"
  scope = data.azurerm_subscription.lab.id
}

locals {
  # HCP Terraform presents a signed token whose subject names the organisation,
  # project, workspace and phase. Azure compares it to this string exactly.
  subject_prefix = "organization:${var.tfc_organization}:project:${var.tfc_project}:workspace:${var.tfc_workspace}:run_phase"

  registry_pull_role = basename(data.azurerm_role_definition.registry_pull.id)

  # Microsoft's "constrain roles" condition. The apply identity may create or
  # remove a role assignment only when the role is the registry pull role.
  only_registry_pull = join(" ", [
    "(",
    "(!(ActionMatches{'Microsoft.Authorization/roleAssignments/write'}))",
    "OR",
    "(@Request[Microsoft.Authorization/roleAssignments:RoleDefinitionId] ForAnyOfAnyValues:GuidEquals {${local.registry_pull_role}})",
    ")",
    "AND",
    "(",
    "(!(ActionMatches{'Microsoft.Authorization/roleAssignments/delete'}))",
    "OR",
    "(@Resource[Microsoft.Authorization/roleAssignments:RoleDefinitionId] ForAnyOfAnyValues:GuidEquals {${local.registry_pull_role}})",
    ")",
  ])
}

# The identities live in their own resource group, apart from the lab's, so
# tearing the lab down does not remove them.
resource "azurerm_resource_group" "pipeline" {
  name     = "rg-lab-pipeline-identity"
  location = var.location
}

# Two identities, one per phase. A plan can read. Only an apply can change.
# Managed identities cannot hold a password or key, so there is nothing to leak.
resource "azurerm_user_assigned_identity" "plan" {
  name                = "id-lab-pipeline-plan"
  location            = azurerm_resource_group.pipeline.location
  resource_group_name = azurerm_resource_group.pipeline.name
}

resource "azurerm_user_assigned_identity" "apply" {
  name                = "id-lab-pipeline-apply"
  location            = azurerm_resource_group.pipeline.location
  resource_group_name = azurerm_resource_group.pipeline.name
}

# The trust entries. Each identity accepts a token from HCP Terraform only for
# this one workspace and only for its own phase.
resource "azurerm_federated_identity_credential" "plan" {
  name                      = "hcp-terraform-plan"
  user_assigned_identity_id = azurerm_user_assigned_identity.plan.id
  issuer                    = "https://app.terraform.io"
  audience                  = ["api://AzureADTokenExchange"]
  subject                   = "${local.subject_prefix}:plan"
}

resource "azurerm_federated_identity_credential" "apply" {
  name                      = "hcp-terraform-apply"
  user_assigned_identity_id = azurerm_user_assigned_identity.apply.id
  issuer                    = "https://app.terraform.io"
  audience                  = ["api://AzureADTokenExchange"]
  subject                   = "${local.subject_prefix}:apply"
}

# Plan: read the lab subscription.
resource "azurerm_role_assignment" "plan_read" {
  scope                = data.azurerm_subscription.lab.id
  role_definition_name = "Reader"
  principal_id         = azurerm_user_assigned_identity.plan.principal_id
  principal_type       = "ServicePrincipal"
}

# Apply: build and remove resources in the lab subscription. The role is
# Contributor without the right to change who a managed identity trusts. It is
# defined in apply-role.tf.
resource "azurerm_role_assignment" "apply_contribute" {
  scope              = data.azurerm_subscription.lab.id
  role_definition_id = azurerm_role_definition.apply.role_definition_resource_id
  principal_id       = azurerm_user_assigned_identity.apply.principal_id
  principal_type     = "ServicePrincipal"
}

# Apply: assign roles, limited by condition to the registry pull role. The
# platform makes exactly one role assignment, and this allows that one kind.
resource "azurerm_role_assignment" "apply_assign_registry_pull_only" {
  scope                = data.azurerm_subscription.lab.id
  role_definition_name = "Role Based Access Control Administrator"
  principal_id         = azurerm_user_assigned_identity.apply.principal_id
  principal_type       = "ServicePrincipal"
  condition_version    = "2.0"
  condition            = local.only_registry_pull
}

# The two values to enter as workspace variables in HCP Terraform. They are
# identifiers, not secrets.
output "plan_client_id" {
  value = azurerm_user_assigned_identity.plan.client_id
}

output "apply_client_id" {
  value = azurerm_user_assigned_identity.apply.client_id
}
