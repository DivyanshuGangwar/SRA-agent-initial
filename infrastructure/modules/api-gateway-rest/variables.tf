variable "project_name" {
  description = "Name of the project"
  type        = string
}

variable "environment" {
  description = "Deployment environment"
  type        = string
}

variable "cognito_user_pool_arn" {
  description = "Cognito User Pool ARN for authorizer"
  type        = string
}

variable "api_conversations_invoke_arn" {
  type = string
}

variable "api_conversations_function_name" {
  type = string
}

variable "api_tasks_invoke_arn" {
  type = string
}

variable "api_tasks_function_name" {
  type = string
}

variable "api_documents_invoke_arn" {
  type = string
}

variable "api_documents_function_name" {
  type = string
}

variable "api_users_invoke_arn" {
  type = string
}

variable "api_users_function_name" {
  type = string
}
