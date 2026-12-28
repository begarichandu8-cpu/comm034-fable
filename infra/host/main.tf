variable "project" {
  type = object({ name = string, area = string, group = string })
}
variable "storage" {
  type = object({ id = string, name = string, table = string, blob = string, bundle = string })
}
variable "build" {
  type = string
}
variable "clock" {
  type = string
}
resource "azurerm_service_plan" "flex" {
  name                = "plan-${var.project.name}"
  resource_group_name = var.project.group
  location            = var.project.area
  sku_name            = "FC1"
  os_type             = "Linux"
}
resource "azurerm_function_app_flex_consumption" "reader" {
  name                                           = var.project.name
  resource_group_name                            = var.project.group
  location                                       = var.project.area
  service_plan_id                                = azurerm_service_plan.flex.id
  storage_container_type                         = "blobContainer"
  storage_container_endpoint                     = "${var.storage.blob}${var.storage.bundle}"
  storage_authentication_type                    = "SystemAssignedIdentity"
  runtime_name                                   = "python"
  runtime_version                                = "3.12"
  maximum_instance_count                         = 40
  instance_memory_in_mb                          = 2048
  http_concurrency                               = 4
  webdeploy_publish_basic_authentication_enabled = false
  https_only                                     = true
  identity {
    type = "SystemAssigned"
  }
  site_config {
    minimum_tls_version = "1.2"
  }
  app_settings = {
    AzureWebJobsStorage              = ""
    AzureWebJobsStorage__accountName = var.storage.name
    AzureWebJobsStorage__credential  = "managedidentity"
    BLOB_URL                         = var.storage.blob
    TABLES_URL                       = var.storage.table
    FABLE_BUILD                      = var.build
    FABLE_CLOCK                      = var.clock
  }
  lifecycle {
    ignore_changes = [app_settings["AzureWebJobsStorage"]]
    postcondition {
      condition     = coalesce(lookup(self.app_settings, "AzureWebJobsStorage", ""), "blank") == "blank"
      error_message = "Host storage requires managed identity."
    }
  }
  tags = { "azd-service-name" = "web" }
}
output "principal" {
  value = azurerm_function_app_flex_consumption.reader.identity[0].principal_id
}
output "url" {
  value = "https://${azurerm_function_app_flex_consumption.reader.default_hostname}"
}
