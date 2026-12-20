# A spending alert for the whole lab subscription. The platform sets its own
# budget on its resource group. This one sits a level above it and still
# applies if something is built outside that group.
#
# A budget sends email. It does not stop spending.
variable "budget_amount" {
  description = "Monthly amount, in the billing currency, that the alerts are measured against."
  type        = number
}

variable "budget_alert_email" {
  description = "Where the alerts go."
  type        = string
  sensitive   = true
}

resource "azurerm_consumption_budget_subscription" "lab" {
  name            = "budget-sub-lab"
  subscription_id = data.azurerm_subscription.lab.id
  amount          = var.budget_amount
  time_grain      = "Monthly"

  time_period {
    start_date = "2026-12-01T00:00:00Z"
  }

  # Spending so far has reached 80 percent of the amount.
  notification {
    enabled        = true
    threshold      = 80
    threshold_type = "Actual"
    operator       = "GreaterThanOrEqualTo"
    contact_emails = [var.budget_alert_email]
  }

  # Spending is on course to pass the amount by the end of the month.
  notification {
    enabled        = true
    threshold      = 100
    threshold_type = "Forecasted"
    operator       = "GreaterThanOrEqualTo"
    contact_emails = [var.budget_alert_email]
  }

  # Azure requires a start date on the first of a month. Once set, leave it.
  lifecycle {
    ignore_changes = [time_period]
  }
}
