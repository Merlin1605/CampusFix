resource "azurerm_virtual_network" "main" {
  name                = "vnet-campusfix"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  address_space       = ["10.20.0.0/16"]
}

# Ieșirea din App Service și Functions către resursele private.
resource "azurerm_subnet" "app" {
  name                 = "snet-app"
  resource_group_name  = azurerm_resource_group.main.name
  virtual_network_name = azurerm_virtual_network.main.name
  address_prefixes     = ["10.20.1.0/26"]
  delegation {
    name = "appservice"
    service_delegation {
      name    = "Microsoft.Web/serverFarms"
      actions = ["Microsoft.Network/virtualNetworks/subnets/action"]
    }
  }
}

# PostgreSQL este injectat direct în VNet.
resource "azurerm_subnet" "db" {
  name                 = "snet-db"
  resource_group_name  = azurerm_resource_group.main.name
  virtual_network_name = azurerm_virtual_network.main.name
  address_prefixes     = ["10.20.2.0/28"]
  delegation {
    name = "postgres"
    service_delegation {
      name    = "Microsoft.DBforPostgreSQL/flexibleServers"
      actions = ["Microsoft.Network/virtualNetworks/subnets/join/action"]
    }
  }
}

# Endpoint-uri private pentru Blob, Queue și Key Vault.
resource "azurerm_subnet" "endpoints" {
  name                              = "snet-endpoints"
  resource_group_name               = azurerm_resource_group.main.name
  virtual_network_name              = azurerm_virtual_network.main.name
  address_prefixes                  = ["10.20.3.0/27"]
  private_endpoint_network_policies = "NetworkSecurityGroupEnabled"
}

# Doar subrețeaua aplicației ajunge la date, și doar pe portul necesar.
locals {
  protected_subnets = {
    db        = { subnet_id = azurerm_subnet.db.id, port = "5432" }
    endpoints = { subnet_id = azurerm_subnet.endpoints.id, port = "443" }
  }
}

resource "azurerm_network_security_group" "data" {
  for_each            = local.protected_subnets
  name                = "nsg-${each.key}"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location

  security_rule {
    name                       = "allow-app"
    priority                   = 100
    direction                  = "Inbound"
    access                     = "Allow"
    protocol                   = "Tcp"
    source_address_prefix      = azurerm_subnet.app.address_prefixes[0]
    source_port_range          = "*"
    destination_address_prefix = "*"
    destination_port_range     = each.value.port
  }

  security_rule {
    name                       = "deny-others"
    priority                   = 200
    direction                  = "Inbound"
    access                     = "Deny"
    protocol                   = "Tcp"
    source_address_prefix      = "*"
    source_port_range          = "*"
    destination_address_prefix = "*"
    destination_port_range     = each.value.port
  }
}

resource "azurerm_subnet_network_security_group_association" "data" {
  for_each                  = local.protected_subnets
  subnet_id                 = each.value.subnet_id
  network_security_group_id = azurerm_network_security_group.data[each.key].id
}

# DNS privat: numele publice ale serviciilor se rezolvă la IP-uri private din VNet.
resource "azurerm_private_dns_zone" "main" {
  for_each = {
    blob     = "privatelink.blob.core.windows.net"
    queue    = "privatelink.queue.core.windows.net"
    vault    = "privatelink.vaultcore.azure.net"
    postgres = "campusfix.private.postgres.database.azure.com"
  }
  name                = each.value
  resource_group_name = azurerm_resource_group.main.name
}

resource "azurerm_private_dns_zone_virtual_network_link" "main" {
  for_each              = azurerm_private_dns_zone.main
  name                  = "link-${each.key}"
  resource_group_name   = azurerm_resource_group.main.name
  private_dns_zone_name = each.value.name
  virtual_network_id    = azurerm_virtual_network.main.id
}

resource "azurerm_private_endpoint" "main" {
  for_each = {
    blob  = azurerm_storage_account.main.id
    queue = azurerm_storage_account.main.id
    vault = azurerm_key_vault.main.id
  }
  name                = "pe-${each.key}"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  subnet_id           = azurerm_subnet.endpoints.id

  private_service_connection {
    name                           = "psc-${each.key}"
    private_connection_resource_id = each.value
    subresource_names              = [each.key]
    is_manual_connection           = false
  }

  private_dns_zone_group {
    name                 = "default"
    private_dns_zone_ids = [azurerm_private_dns_zone.main[each.key].id]
  }
}
