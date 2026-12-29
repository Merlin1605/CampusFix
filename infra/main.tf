data "azurerm_client_config" "current" {}

resource "random_string" "suffix" {
  length  = 6
  upper   = false
  special = false
}

locals {
  suffix = random_string.suffix.result
  tags   = { project = "campusfix", course = "cloud-computing" }
}

resource "azurerm_resource_group" "main" {
  name     = "rg-campusfix"
  location = var.location
  tags     = local.tags
}
