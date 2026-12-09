# Alerts. Each one says what it watches, why silence matters, and what to do first.

variable "alert_recipient" {
  description = "Datadog handle that receives alerts, for example an email address of a Datadog user."
  type        = string
}

# The log pipeline into Sentinel going quiet looks exactly like a quiet day unless
# something is counting. This counts rows arriving through the collection rule that
# carries the Cribl pipeline, and fires when an hour passes with none.
#
# Baseline when written (2026-12-08): 1,200 to 2,500 rows every hour, day and night,
# so an empty hour is not normal.
#
# What it does not cover: logs that reach Sentinel by another route.
resource "datadog_monitor" "sentinel_ingestion_stopped" {
  name = "Logs have stopped arriving in Sentinel (Cribl pipeline)"
  type = "query alert"

  query = "sum(last_1h):sum:azure.insights_datacollectionrules.rows_received_count{*} < 1"

  message = <<-EOT
    No log rows have arrived in Sentinel through the collection rule in the last hour.
    The normal rate is over 1,000 rows an hour, so detections are running blind until this is fixed.

    Check first:
    1. Is the Cribl pipeline running, and is its Sentinel destination healthy?
    2. Azure portal > the data collection rule > Metrics: are requests arriving and being rejected, or not arriving at all?
    3. Has anything changed on the app registration or secret Cribl uses to send?

    @${var.alert_recipient}
  EOT

  monitor_thresholds {
    critical = 1
  }

  # Azure metrics reach Datadog some minutes late. Wait before judging the latest window.
  evaluation_delay = 900

  # No data at all is the same failure as zero rows, so alert on that too.
  notify_no_data    = true
  no_data_timeframe = 120

  require_full_window = false
  include_tags        = false

  tags = ["managed-by:terraform", "area:log-pipeline"]
}
