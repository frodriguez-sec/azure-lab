# A warning, not a stop. Azure has no spending limit for a pay-as-you-go
# subscription, so the lab's resource group gets a monthly budget that sends
# email as the spend rises. The real control is to destroy the lab after each
# session (see README.md).
resource "azurerm_consumption_budget_resource_group" "lab" {
  name              = "budget-${var.name_prefix}"
  resource_group_id = azurerm_resource_group.this.id

  amount     = var.monthly_budget_usd
  time_grain = "Monthly"

  time_period {
    # Must be the first day of a month. Changing it replaces the budget.
    start_date = var.budget_start_date
  }

  # Spend so far this month.
  dynamic "notification" {
    for_each = [50, 80, 100]
    content {
      enabled        = true
      operator       = "GreaterThanOrEqualTo"
      threshold      = notification.value
      threshold_type = "Actual"
      contact_emails = [var.alert_email]
    }
  }

  # Where the month is heading, before the money is spent.
  notification {
    enabled        = true
    operator       = "GreaterThanOrEqualTo"
    threshold      = 100
    threshold_type = "Forecasted"
    contact_emails = [var.alert_email]
  }
}
