output "resource_group" { value = azurerm_resource_group.main.name }
output "web_app" { value = azurerm_linux_web_app.main.name }
output "function_app" { value = azurerm_linux_function_app.main.name }
output "key_vault" { value = azurerm_key_vault.main.name }
output "url" { value = "https://${azurerm_linux_web_app.main.default_hostname}" }
