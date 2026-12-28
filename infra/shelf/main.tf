variable "project" {
  type = object({ name = string, area = string, group = string })
}
resource "azurerm_storage_account" "books" {
  name                            = var.project.name
  resource_group_name             = var.project.group
  location                        = var.project.area
  account_tier                    = "Standard"
  account_replication_type        = "LRS"
  account_kind                    = "StorageV2"
  allow_nested_items_to_be_public = false
  shared_access_key_enabled       = false
  default_to_oauth_authentication = true
  min_tls_version                 = "TLS1_2"
}
resource "azurerm_storage_container" "private" {
  for_each              = toset(["bundles", "shelf"])
  name                  = each.key
  storage_account_id    = azurerm_storage_account.books.id
  container_access_type = "private"
}
# Migrate early installations without deleting the existing table.
removed {
  from = azurerm_storage_table.profiles
  lifecycle {
    destroy = false
  }
}
# The AzureRM table ACL operation tries to use Shared Key. Deploy this
# child resource entirely through the control plane, keeping keys disabled.
resource "azurerm_resource_group_template_deployment" "readings" {
  name                = "readings-schema"
  resource_group_name = var.project.group
  deployment_mode     = "Incremental"
  template_content = jsonencode({
    "$schema"      = "https://schema.management.azure.com/schemas/2019-04-01/deploymentTemplate.json#"
    contentVersion = "1.0.0.0"
    resources = [{
      type       = "Microsoft.Storage/storageAccounts/tableServices/tables"
      apiVersion = "2023-05-01"
      name       = "${azurerm_storage_account.books.name}/default/Readings"
      properties = {}
    }]
  })
}
output "storage" {
  value = {
    id     = azurerm_storage_account.books.id
    name   = azurerm_storage_account.books.name
    table  = azurerm_storage_account.books.primary_table_endpoint
    blob   = azurerm_storage_account.books.primary_blob_endpoint
    bundle = azurerm_storage_container.private["bundles"].name
  }
}
