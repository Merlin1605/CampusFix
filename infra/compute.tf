# Un singur plan B1 pentru ambele aplicații: cost fix mic și o singură integrare VNet.
resource "azurerm_service_plan" "main" {
  name                = "plan-campusfix"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  os_type             = "Linux"
  sku_name            = "B1"
  tags                = local.tags
}

locals {
  secret_ref = {
    for name, secret in azurerm_key_vault_secret.main :
    name => "@Microsoft.KeyVault(SecretUri=${secret.versionless_id})"
  }
  shared_settings = {
    AZURE_STORAGE_ACCOUNT          = azurerm_storage_account.main.name
    DB_HOST                        = azurerm_postgresql_flexible_server.main.fqdn
    DB_NAME                        = azurerm_postgresql_flexible_server_database.main.name
    DB_USER                        = azurerm_postgresql_flexible_server.main.administrator_login
    DB_PASSWORD                    = local.secret_ref["db-password"]
    SCM_DO_BUILD_DURING_DEPLOYMENT = "true"
  }
}

resource "azurerm_linux_web_app" "main" {
  name                                           = "app-campusfix-${local.suffix}"
  resource_group_name                            = azurerm_resource_group.main.name
  location                                       = azurerm_resource_group.main.location
  service_plan_id                                = azurerm_service_plan.main.id
  virtual_network_subnet_id                      = azurerm_subnet.app.id
  https_only                                     = true
  ftp_publish_basic_authentication_enabled       = false
  webdeploy_publish_basic_authentication_enabled = false
  key_vault_reference_identity_id                = azurerm_user_assigned_identity.app["web"].id
  tags                                           = local.tags

  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.app["web"].id]
  }

  site_config {
    application_stack {
      python_version = "3.12"
    }
    always_on                         = true
    app_command_line                  = "sh startup.sh"
    ftps_state                        = "Disabled"
    minimum_tls_version               = "1.2"
    vnet_route_all_enabled            = true # cerut pentru referințele Key Vault prin endpoint privat
    health_check_path                 = "/healthz"
    health_check_eviction_time_in_min = 5
  }

  app_settings = merge(local.shared_settings, {
    AZURE_CLIENT_ID                       = azurerm_user_assigned_identity.app["web"].client_id
    SECRET_KEY                            = local.secret_ref["django-secret-key"]
    ADMIN_USERNAME                        = "admin"
    ADMIN_PASSWORD                        = local.secret_ref["admin-password"]
    FAULT_INJECTION                       = tostring(var.fault_injection)
    APPLICATIONINSIGHTS_CONNECTION_STRING = azurerm_application_insights.main.connection_string
  })

  depends_on = [azurerm_private_endpoint.main, time_sleep.rbac]
}

resource "azurerm_linux_function_app" "main" {
  name                                           = "func-campusfix-${local.suffix}"
  resource_group_name                            = azurerm_resource_group.main.name
  location                                       = azurerm_resource_group.main.location
  service_plan_id                                = azurerm_service_plan.main.id
  virtual_network_subnet_id                      = azurerm_subnet.app.id
  https_only                                     = true
  ftp_publish_basic_authentication_enabled       = false
  webdeploy_publish_basic_authentication_enabled = false
  key_vault_reference_identity_id                = azurerm_user_assigned_identity.app["func"].id
  storage_account_name                           = azurerm_storage_account.main.name
  storage_uses_managed_identity                  = true
  tags                                           = local.tags

  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.app["func"].id]
  }

  site_config {
    application_stack {
      python_version = "3.12"
    }
    always_on                              = true
    ftps_state                             = "Disabled"
    minimum_tls_version                    = "1.2"
    vnet_route_all_enabled                 = true
    ip_restriction_default_action          = "Deny" # nu are endpoint HTTP; e pornită doar de coadă
    application_insights_connection_string = azurerm_application_insights.main.connection_string
  }

  app_settings = merge(local.shared_settings, {
    AZURE_CLIENT_ID                 = azurerm_user_assigned_identity.app["func"].client_id
    AzureWebJobsStorage__credential = "managedidentity"
    AzureWebJobsStorage__clientId   = azurerm_user_assigned_identity.app["func"].client_id
    ENABLE_ORYX_BUILD               = "true"
  })

  depends_on = [azurerm_private_endpoint.main, time_sleep.rbac]
}
