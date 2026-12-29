# Câte o identitate pentru fiecare componentă, cu drepturi minime.
resource "azurerm_user_assigned_identity" "app" {
  for_each            = toset(["web", "func"])
  name                = "id-campusfix-${each.key}"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
}

locals {
  roles = {
    web_photos  = { who = "web", role = "Storage Blob Data Contributor", scope = azurerm_storage_container.main["photos"].id }
    web_thumbs  = { who = "web", role = "Storage Blob Data Reader", scope = azurerm_storage_container.main["thumbnails"].id }
    web_queue   = { who = "web", role = "Storage Queue Data Message Sender", scope = azurerm_storage_queue.main["photo-uploaded"].id }
    web_secrets = { who = "web", role = "Key Vault Secrets User", scope = azurerm_key_vault.main.id }
    # Runtime-ul Functions își ține lock-urile în Blob și coada -poison, deci are nevoie de drepturi pe cont.
    func_blob    = { who = "func", role = "Storage Blob Data Owner", scope = azurerm_storage_account.main.id }
    func_queue   = { who = "func", role = "Storage Queue Data Contributor", scope = azurerm_storage_account.main.id }
    func_secrets = { who = "func", role = "Key Vault Secrets User", scope = azurerm_key_vault.main.id }
  }
}

resource "azurerm_role_assignment" "app" {
  for_each             = local.roles
  scope                = each.value.scope
  role_definition_name = each.value.role
  principal_id         = azurerm_user_assigned_identity.app[each.value.who].principal_id
  principal_type       = "ServicePrincipal"
}

# --- Key Vault ---
resource "azurerm_key_vault" "main" {
  name                       = "kv-campusfix-${local.suffix}"
  resource_group_name        = azurerm_resource_group.main.name
  location                   = azurerm_resource_group.main.location
  tenant_id                  = data.azurerm_client_config.current.tenant_id
  sku_name                   = "standard"
  rbac_authorization_enabled = true
  soft_delete_retention_days = 7
  tags                       = local.tags

  network_acls {
    default_action = "Deny"
    bypass         = "AzureServices"
    ip_rules       = ["${var.deployer_ip}/32"]
  }
}

resource "azurerm_role_assignment" "deployer" {
  scope                = azurerm_key_vault.main.id
  role_definition_name = "Key Vault Secrets Officer"
  principal_id         = data.azurerm_client_config.current.object_id
}

# Rolurile se propagă cu întârziere; fără pauză, scrierea secretelor poate da 403.
resource "time_sleep" "rbac" {
  depends_on      = [azurerm_role_assignment.deployer, azurerm_role_assignment.app]
  create_duration = "120s"
}

resource "random_password" "django" {
  length = 64
}

resource "random_password" "admin" {
  length      = 20
  special     = false
  min_numeric = 2
}

locals {
  secrets = {
    "django-secret-key" = random_password.django.result
    "admin-password"    = random_password.admin.result
    "db-password"       = random_password.db.result
  }
}

resource "azurerm_key_vault_secret" "main" {
  for_each     = toset(["django-secret-key", "admin-password", "db-password"])
  name         = each.key
  value        = local.secrets[each.key]
  key_vault_id = azurerm_key_vault.main.id
  depends_on   = [time_sleep.rbac]
}
