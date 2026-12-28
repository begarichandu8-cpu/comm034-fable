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
resource "azurerm_storage_table" "profiles" {
  name               = "Readings"
  storage_account_id = azurerm_storage_account.books.id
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
