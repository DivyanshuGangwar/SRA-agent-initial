variable "project_name" {
  description = "Name of the project"
  type        = string
}

variable "environment" {
  description = "Deployment environment"
  type        = string
}

variable "event_processor_lambda_arn" {
  description = "ARN of the event-processor Lambda function"
  type        = string
}

variable "event_processor_function_name" {
  description = "Name of the event-processor Lambda function"
  type        = string
}
