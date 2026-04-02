variable "project_name" {
  description = "Name of the project"
  type        = string
}

variable "environment" {
  description = "Deployment environment"
  type        = string
}

variable "chat_connect_invoke_arn" {
  description = "Invoke ARN for chat connect Lambda"
  type        = string
}

variable "chat_connect_function_name" {
  description = "Function name for chat connect Lambda"
  type        = string
}

variable "chat_disconnect_invoke_arn" {
  description = "Invoke ARN for chat disconnect Lambda"
  type        = string
}

variable "chat_disconnect_function_name" {
  description = "Function name for chat disconnect Lambda"
  type        = string
}

variable "chat_message_invoke_arn" {
  description = "Invoke ARN for chat message Lambda"
  type        = string
}

variable "chat_message_function_name" {
  description = "Function name for chat message Lambda"
  type        = string
}

variable "authorizer_invoke_arn" {
  description = "Invoke ARN for authorizer Lambda"
  type        = string
}

variable "authorizer_function_name" {
  description = "Function name for authorizer Lambda"
  type        = string
}
