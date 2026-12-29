resource "azurerm_log_analytics_workspace" "main" {
  name                = "log-campusfix"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  sku                 = "PerGB2018"
  retention_in_days   = 30
  daily_quota_gb      = 1
}

resource "azurerm_application_insights" "main" {
  name                = "appi-campusfix"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  workspace_id        = azurerm_log_analytics_workspace.main.id
  application_type    = "web"
}

resource "azurerm_monitor_diagnostic_setting" "web" {
  name                       = "to-log-analytics"
  target_resource_id         = azurerm_linux_web_app.main.id
  log_analytics_workspace_id = azurerm_log_analytics_workspace.main.id
  enabled_log { category = "AppServiceHTTPLogs" }
  enabled_log { category = "AppServiceConsoleLogs" }
}

resource "azurerm_monitor_diagnostic_setting" "vault" {
  name                       = "to-log-analytics"
  target_resource_id         = azurerm_key_vault.main.id
  log_analytics_workspace_id = azurerm_log_analytics_workspace.main.id
  enabled_log { category = "AuditEvent" }
}

resource "azurerm_monitor_action_group" "email" {
  name                = "ag-campusfix"
  resource_group_name = azurerm_resource_group.main.name
  short_name          = "campusfix"
  email_receiver {
    name                    = "owner"
    email_address           = var.alert_email
    use_common_alert_schema = true
  }
}

# Alerta 1 (metrică): cel puțin 3 erori 5xx în 5 minute.
resource "azurerm_monitor_metric_alert" "http_5xx" {
  name                = "alert-http-5xx"
  resource_group_name = azurerm_resource_group.main.name
  scopes              = [azurerm_linux_web_app.main.id]
  description         = "Aplicația web întoarce erori 5xx"
  severity            = 1
  frequency           = "PT1M"
  window_size         = "PT5M"

  criteria {
    metric_namespace = "Microsoft.Web/sites"
    metric_name      = "Http5xx"
    aggregation      = "Total"
    operator         = "GreaterThanOrEqual"
    threshold        = 3
  }

  action {
    action_group_id = azurerm_monitor_action_group.email.id
  }
}

# Alerta 2 (log): o poză a eșuat definitiv, după toate reîncercările.
resource "azurerm_monitor_scheduled_query_rules_alert_v2" "poison" {
  name                  = "alert-thumbnail-failed"
  resource_group_name   = azurerm_resource_group.main.name
  location              = azurerm_resource_group.main.location
  scopes                = [azurerm_log_analytics_workspace.main.id]
  description           = "Procesarea unei poze a eșuat definitiv"
  severity              = 2
  evaluation_frequency  = "PT5M"
  window_duration       = "PT5M"
  skip_query_validation = true # tabelul AppTraces apare abia după primele log-uri

  criteria {
    query                   = "AppTraces | where Message startswith 'thumbnail_failed'"
    time_aggregation_method = "Count"
    operator                = "GreaterThan"
    threshold               = 0
  }

  action {
    action_groups = [azurerm_monitor_action_group.email.id]
  }
}
