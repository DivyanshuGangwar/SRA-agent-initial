variable "project_name" {
  description = "Name of the project"
  type        = string
}

variable "environment" {
  description = "Deployment environment"
  type        = string
}

variable "frontend_bucket_name" {
  description = "S3 bucket name for frontend assets"
  type        = string
}

variable "frontend_bucket_arn" {
  description = "S3 bucket ARN for frontend assets"
  type        = string
}

variable "frontend_bucket_regional_domain" {
  description = "Regional domain name of frontend S3 bucket"
  type        = string
}
