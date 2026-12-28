# Adapted from Azure Samples' Flex Consumption example. See NOTICE.
resource "azurerm_resource_group" "story" {
  name     = var.group
  location = var.location
}
locals {
  project = {
    group = azurerm_resource_group.story.name
    area  = azurerm_resource_group.story.location
    name  = "fable${substr(sha256("${var.subscription_id}:${var.group}"), 0, 10)}"
  }
  files = setunion(fileset("..", "*.py"), fileset("..", "static/**"),
    fileset("..", "stories/**"), fileset("..", "templates/**"),
  toset(["requirements.txt", "host.json", "shelf.sql", "infra/deliver.py"]))
  build = substr(sha256(join("", [for path in sort(tolist(local.files)) :
  filesha256("../${path}")])), 0, 12)
  clock = var.trial ? "0 */2 * * * *" : "0 0 */8 * * *"
}
module "shelf" {
  source  = "./shelf"
  project = local.project
}
module "host" {
  source  = "./host"
  project = local.project
  storage = module.shelf.storage
  build   = local.build
  clock   = local.clock
}
resource "azurerm_role_assignment" "access" {
  for_each                         = toset(["Storage Blob Data Owner", "Storage Table Data Contributor"])
  scope                            = module.shelf.storage.id
  role_definition_name             = each.value
  principal_id                     = module.host.principal
  principal_type                   = "ServicePrincipal"
  skip_service_principal_aad_check = true
}
resource "terraform_data" "host_identity" {
  triggers_replace = [module.host.principal, local.clock, local.build,
  filesha256("identity.py")]
  depends_on = [module.host, azurerm_role_assignment.access]
  provisioner "local-exec" {
    command = "python identity.py"
    environment = {
      SUBSCRIPTION = var.subscription_id
      APP_NAME     = local.project.name
      STUDY_GROUP  = var.group
    }
  }
}
resource "terraform_data" "code" {
  triggers_replace = [local.build, module.host.principal]
  depends_on       = [terraform_data.host_identity, module.shelf]
  provisioner "local-exec" {
    command = "python deliver.py"
    environment = {
      SUBSCRIPTION = var.subscription_id
      APP_NAME     = local.project.name
      STUDY_GROUP  = var.group
      FABLE_BUILD  = local.build
    }
  }
}
output "url" {
  value = module.host.url
}
output "build" {
  value = local.build
}
output "schedule" {
  value = local.clock
}
