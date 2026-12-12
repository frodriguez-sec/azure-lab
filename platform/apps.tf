locals {
  image = "${azurerm_container_registry.this.login_server}/sensors:${var.image_tag}"

  # One address per identity. No address holds a password. The name before the
  # "@" is the database role, which has the same name as the identity.
  database_url = {
    for part, identity in azurerm_user_assigned_identity.part :
    part => "postgresql://${identity.name}@${azurerm_postgresql_flexible_server.this.fqdn}:5432/${azurerm_postgresql_flexible_server_database.tracks.name}?sslmode=require"
  }

  # Redis is reached by its app name, from inside the environment only.
  redis_url = "redis://${azurerm_container_app.redis.name}:6379/0"
}

# Where the output of the apps and the setup job is kept, so a failed start
# can be read afterwards.
resource "azurerm_log_analytics_workspace" "this" {
  name                = "log-${var.name_prefix}"
  location            = azurerm_resource_group.this.location
  resource_group_name = azurerm_resource_group.this.name
  sku                 = "PerGB2018"
  retention_in_days   = 30

  # A hard stop. Past this amount in one day the workspace takes in no more
  # logs until the next day. A lab session sends a few megabytes.
  daily_quota_gb = var.log_daily_cap_gb
}

resource "azurerm_container_app_environment" "this" {
  name                     = "cae-${var.name_prefix}"
  location                 = azurerm_resource_group.this.location
  resource_group_name      = azurerm_resource_group.this.name
  infrastructure_subnet_id = azurerm_subnet.apps.id

  logs_destination           = "log-analytics"
  log_analytics_workspace_id = azurerm_log_analytics_workspace.this.id

  workload_profile {
    name                  = "Consumption"
    workload_profile_type = "Consumption"
  }
}

# The waiting room. Reachable only by the other apps in this environment.
resource "azurerm_container_app" "redis" {
  name                         = "redis"
  container_app_environment_id = azurerm_container_app_environment.this.id
  resource_group_name          = azurerm_resource_group.this.name
  revision_mode                = "Single"
  workload_profile_name        = "Consumption"

  template {
    min_replicas = 1
    max_replicas = 1

    container {
      name   = "redis"
      image  = "docker.io/library/redis:7"
      cpu    = 0.25
      memory = "0.5Gi"
    }
  }

  ingress {
    external_enabled = false
    transport        = "tcp"
    target_port      = 6379
    exposed_port     = 6379

    traffic_weight {
      latest_revision = true
      percentage      = 100
    }
  }
}

# Runs once, by hand, before the service and the worker exist. It is the only
# thing that uses the setup identity. It makes the two database roles, makes
# the tables, gives each role its permissions, and reads them back.
resource "azurerm_container_app_job" "setup" {
  count = var.deploy_setup_job ? 1 : 0

  name                         = "setup-database"
  location                     = azurerm_resource_group.this.location
  resource_group_name          = azurerm_resource_group.this.name
  container_app_environment_id = azurerm_container_app_environment.this.id
  workload_profile_name        = "Consumption"

  replica_timeout_in_seconds = 300
  replica_retry_limit        = 0

  manual_trigger_config {
    parallelism              = 1
    replica_completion_count = 1
  }

  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.part["setup"].id]
  }

  registry {
    server   = azurerm_container_registry.this.login_server
    identity = azurerm_user_assigned_identity.part["setup"].id
  }

  template {
    container {
      name    = "setup-database"
      image   = local.image
      cpu     = 0.25
      memory  = "0.5Gi"
      command = ["python", "-m", "app.setup_database"]

      env {
        name  = "DATABASE_URL"
        value = local.database_url["setup"]
      }
      env {
        name  = "DATABASE_SIGN_IN"
        value = "entra"
      }
      env {
        name  = "AZURE_CLIENT_ID"
        value = azurerm_user_assigned_identity.part["setup"].client_id
      }
      # The role names, and the identity each role is tied to.
      env {
        name  = "INGEST_ROLE"
        value = azurerm_user_assigned_identity.part["ingest"].name
      }
      env {
        name  = "INGEST_OBJECT_ID"
        value = azurerm_user_assigned_identity.part["ingest"].principal_id
      }
      env {
        name  = "WORKER_ROLE"
        value = azurerm_user_assigned_identity.part["worker"].name
      }
      env {
        name  = "WORKER_OBJECT_ID"
        value = azurerm_user_assigned_identity.part["worker"].principal_id
      }
    }
  }

  depends_on = [
    azurerm_role_assignment.pull,
    azurerm_postgresql_flexible_server_active_directory_administrator.setup,
  ]
}

# The one public door. Only var.allowed_source_cidr may knock.
resource "azurerm_container_app" "api" {
  count = var.deploy_apps ? 1 : 0

  name                         = "ingest"
  container_app_environment_id = azurerm_container_app_environment.this.id
  resource_group_name          = azurerm_resource_group.this.name
  revision_mode                = "Single"
  workload_profile_name        = "Consumption"

  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.part["ingest"].id]
  }

  registry {
    server   = azurerm_container_registry.this.login_server
    identity = azurerm_user_assigned_identity.part["ingest"].id
  }

  template {
    min_replicas = 1
    max_replicas = 1

    container {
      name   = "ingest"
      image  = local.image
      cpu    = 0.25
      memory = "0.5Gi"

      env {
        name  = "REDIS_URL"
        value = local.redis_url
      }
      env {
        name  = "DATABASE_URL"
        value = local.database_url["ingest"]
      }
      env {
        name  = "DATABASE_SIGN_IN"
        value = "entra"
      }
      env {
        name  = "AZURE_CLIENT_ID"
        value = azurerm_user_assigned_identity.part["ingest"].client_id
      }
      env {
        name  = "QUEUE_MAX_BATCHES"
        value = tostring(var.queue_max_batches)
      }
    }
  }

  ingress {
    external_enabled = true
    target_port      = 8000

    # HTTPS only. Written out so that it does not depend on the provider's default.
    allow_insecure_connections = false

    ip_security_restriction {
      name             = "allowed-sender"
      action           = "Allow"
      ip_address_range = var.allowed_source_cidr
    }

    traffic_weight {
      latest_revision = true
      percentage      = 100
    }
  }

  depends_on = [azurerm_role_assignment.pull]
}

# The worker has no door at all. It only reaches out, to Redis and the database.
resource "azurerm_container_app" "worker" {
  count = var.deploy_apps ? 1 : 0

  name                         = "worker"
  container_app_environment_id = azurerm_container_app_environment.this.id
  resource_group_name          = azurerm_resource_group.this.name
  revision_mode                = "Single"
  workload_profile_name        = "Consumption"

  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.part["worker"].id]
  }

  registry {
    server   = azurerm_container_registry.this.login_server
    identity = azurerm_user_assigned_identity.part["worker"].id
  }

  template {
    min_replicas = 1
    max_replicas = 1

    container {
      name    = "worker"
      image   = local.image
      cpu     = 0.25
      memory  = "0.5Gi"
      command = ["python", "-m", "app.worker"]

      env {
        name  = "REDIS_URL"
        value = local.redis_url
      }
      env {
        name  = "DATABASE_URL"
        value = local.database_url["worker"]
      }
      env {
        name  = "DATABASE_SIGN_IN"
        value = "entra"
      }
      env {
        name  = "AZURE_CLIENT_ID"
        value = azurerm_user_assigned_identity.part["worker"].client_id
      }
    }
  }

  depends_on = [azurerm_role_assignment.pull]
}
