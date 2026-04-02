variable "project_name" {
  description = "Name of the project"
  type        = string
}

variable "environment" {
  description = "Deployment environment"
  type        = string
}

variable "lambda_packages_bucket" {
  description = "S3 bucket for Lambda deployment packages"
  type        = string
}

variable "conversations_table_name" {
  description = "DynamoDB conversations table name"
  type        = string
}

variable "conversations_table_arn" {
  description = "DynamoDB conversations table ARN"
  type        = string
}

variable "messages_table_name" {
  description = "DynamoDB messages table name"
  type        = string
}

variable "messages_table_arn" {
  description = "DynamoDB messages table ARN"
  type        = string
}

variable "tasks_table_name" {
  description = "DynamoDB tasks table name"
  type        = string
}

variable "tasks_table_arn" {
  description = "DynamoDB tasks table ARN"
  type        = string
}

variable "connections_table_name" {
  description = "DynamoDB connections table name"
  type        = string
}

variable "connections_table_arn" {
  description = "DynamoDB connections table ARN"
  type        = string
}

variable "documents_table_name" {
  description = "DynamoDB documents table name"
  type        = string
}

variable "documents_table_arn" {
  description = "DynamoDB documents table ARN"
  type        = string
}

variable "documents_bucket_name" {
  description = "S3 documents bucket name"
  type        = string
}

variable "documents_bucket_arn" {
  description = "S3 documents bucket ARN"
  type        = string
}

variable "websocket_endpoint" {
  description = "API Gateway WebSocket callback URL for @connections"
  type        = string
}

variable "cognito_user_pool_arn" {
  description = "Cognito User Pool ARN"
  type        = string
}

variable "cognito_user_pool_id" {
  description = "Cognito User Pool ID"
  type        = string
}

variable "cognito_app_client_id" {
  description = "Cognito App Client ID"
  type        = string
}

variable "bedrock_model_id" {
  description = "Bedrock model ID for chat"
  type        = string
  default     = "us.amazon.nova-micro-v1:0"
}

variable "bedrock_rag_model_id" {
  description = "Bedrock model ID for RAG"
  type        = string
  default     = "us.amazon.nova-lite-v1:0"
}

variable "knowledge_base_id" {
  description = "Bedrock Knowledge Base ID (optional, create via console)"
  type        = string
  default     = ""
}

# --- Events Pipeline ---

variable "events_table_name" {
  description = "DynamoDB events table name"
  type        = string
}

variable "events_table_arn" {
  description = "DynamoDB events table ARN"
  type        = string
}
