variable "subscription_id" {
  type = string
}

variable "location" {
  type        = string
  description = "Regiunea Azure. La Azure for Students trebuie să fie una permisă de politica abonamentului."
}

variable "deployer_ip" {
  type        = string
  description = "IP-ul public de pe care rulează Terraform; singurul din afara VNet-ului care ajunge la Key Vault."
}

variable "alert_email" {
  type = string
}

variable "fault_injection" {
  type        = bool
  default     = false
  description = "Activează /diagnostic/eroare/ (doar admin), pentru demonstrarea alertei."
}
