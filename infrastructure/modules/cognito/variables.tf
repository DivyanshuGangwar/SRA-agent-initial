variable "project_name" {
  description = "Name of the project"
  type        = string
}

variable "environment" {
  description = "Deployment environment (dev, staging, prod)"
  type        = string
}

variable "frontend_domain" {
  description = "Custom frontend domain for callback URLs (optional)"
  type        = string
  default     = ""
}
