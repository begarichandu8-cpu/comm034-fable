terraform {
  required_version = ">= 1.9"
  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "= 4.81.0"
    }
  }
}
provider "azurerm" {
  features {}
  subscription_id                 = var.subscription_id
  resource_provider_registrations = "none"
  storage_use_azuread             = true
}
variable "subscription_id" {
  type = string
}
variable "location" {
  type    = string
  default = "uksouth"
}
variable "group" {
  type    = string
  default = "rg-fable-study"
}
variable "trial" {
  description = "Use the accelerated timer for a controlled demonstration."
  type        = bool
  default     = false
}
