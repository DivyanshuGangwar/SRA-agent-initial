terraform {
  required_version = ">= 1.5.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.90"
    }
  }
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Project     = var.project_name
      Environment = var.environment
      ManagedBy   = "terraform"
    }
  }
}

# =============================================================================
# Foundation Modules
# =============================================================================

module "cognito" {
  source = "../../modules/cognito"

  project_name    = var.project_name
  environment     = var.environment
  frontend_domain = var.frontend_domain
}

module "dynamodb" {
  source = "../../modules/dynamodb"

  project_name = var.project_name
  environment  = var.environment
}

module "api_gateway_logging" {
  source = "../../modules/api-gateway-logging"

  project_name = var.project_name
  environment  = var.environment
}

module "s3" {
  source = "../../modules/s3"

  project_name = var.project_name
  environment  = var.environment
}

# =============================================================================
# Compute Module (Lambda Functions)
# =============================================================================

module "lambda" {
  source = "../../modules/lambda"

  project_name           = var.project_name
  environment            = var.environment
  lambda_packages_bucket = module.s3.lambda_packages_bucket_name

  # DynamoDB
  conversations_table_name = module.dynamodb.conversations_table_name
  conversations_table_arn  = module.dynamodb.conversations_table_arn
  messages_table_name      = module.dynamodb.messages_table_name
  messages_table_arn       = module.dynamodb.messages_table_arn
  tasks_table_name         = module.dynamodb.tasks_table_name
  tasks_table_arn          = module.dynamodb.tasks_table_arn
  connections_table_name   = module.dynamodb.connections_table_name
  connections_table_arn    = module.dynamodb.connections_table_arn
  documents_table_name     = module.dynamodb.documents_table_name
  documents_table_arn      = module.dynamodb.documents_table_arn

  # S3
  documents_bucket_name = module.s3.documents_bucket_name
  documents_bucket_arn  = module.s3.documents_bucket_arn

  # WebSocket
  websocket_endpoint = module.api_gateway_websocket.websocket_callback_url

  # Cognito
  cognito_user_pool_arn  = module.cognito.user_pool_arn
  cognito_user_pool_id   = module.cognito.user_pool_id
  cognito_app_client_id  = module.cognito.app_client_id

  # Bedrock
  knowledge_base_id = var.knowledge_base_id

  # Events pipeline
  events_table_name = module.dynamodb.events_table_name
  events_table_arn  = module.dynamodb.events_table_arn
}

# =============================================================================
# API Gateway - WebSocket (Chat)
# =============================================================================

module "api_gateway_websocket" {
  source = "../../modules/api-gateway-websocket"

  project_name = var.project_name
  environment  = var.environment

  chat_connect_invoke_arn    = module.lambda.chat_connect_invoke_arn
  chat_connect_function_name = module.lambda.chat_connect_function_name
  chat_disconnect_invoke_arn    = module.lambda.chat_disconnect_invoke_arn
  chat_disconnect_function_name = module.lambda.chat_disconnect_function_name
  chat_message_invoke_arn    = module.lambda.chat_message_invoke_arn
  chat_message_function_name = module.lambda.chat_message_function_name
  authorizer_invoke_arn      = module.lambda.authorizer_invoke_arn
  authorizer_function_name   = module.lambda.authorizer_function_name

  depends_on = [module.api_gateway_logging]
}

# =============================================================================
# API Gateway - REST (CRUD)
# =============================================================================

module "api_gateway_rest" {
  source = "../../modules/api-gateway-rest"

  project_name          = var.project_name
  environment           = var.environment
  cognito_user_pool_arn = module.cognito.user_pool_arn

  api_conversations_invoke_arn    = module.lambda.api_conversations_invoke_arn
  api_conversations_function_name = module.lambda.api_conversations_function_name
  api_tasks_invoke_arn            = module.lambda.api_tasks_invoke_arn
  api_tasks_function_name         = module.lambda.api_tasks_function_name
  api_documents_invoke_arn        = module.lambda.api_documents_invoke_arn
  api_documents_function_name     = module.lambda.api_documents_function_name
  api_users_invoke_arn            = module.lambda.api_users_invoke_arn
  api_users_function_name         = module.lambda.api_users_function_name
}

# =============================================================================
# CloudFront (Frontend)
# =============================================================================

module "cloudfront" {
  source = "../../modules/cloudfront"

  project_name                    = var.project_name
  environment                     = var.environment
  frontend_bucket_name            = module.s3.frontend_bucket_name
  frontend_bucket_arn             = module.s3.frontend_bucket_arn
  frontend_bucket_regional_domain = module.s3.frontend_bucket_regional_domain
}

# =============================================================================
# EventBridge (SRE Event Pipeline)
# =============================================================================

module "eventbridge" {
  source = "../../modules/eventbridge"

  project_name                   = var.project_name
  environment                    = var.environment
  event_processor_lambda_arn     = module.lambda.event_processor_arn
  event_processor_function_name  = module.lambda.event_processor_function_name
}

# =============================================================================
# CloudWatch (Observability — Log Groups, Metric Filters, Alarms)
# =============================================================================

module "cloudwatch" {
  source = "../../modules/cloudwatch"

  project_name = var.project_name
  environment  = var.environment
  api_gateway_rest_api_id      = module.api_gateway_rest.rest_api_id
  api_gateway_websocket_api_id = module.api_gateway_websocket.websocket_api_id

  lambda_function_names = {
    authorizer        = module.lambda.authorizer_function_name
    chat_connect      = module.lambda.chat_connect_function_name
    chat_disconnect   = module.lambda.chat_disconnect_function_name
    chat_message      = module.lambda.chat_message_function_name
    api_conversations = module.lambda.api_conversations_function_name
    api_tasks         = module.lambda.api_tasks_function_name
    api_documents     = module.lambda.api_documents_function_name
    api_users         = module.lambda.api_users_function_name
    task_executor     = module.lambda.task_executor_function_name
    kb_sync           = module.lambda.kb_sync_function_name
    event_processor   = module.lambda.event_processor_function_name
  }

  create_log_groups = false
  log_retention_days = 14
  alarm_email        = var.alarm_email
  error_threshold    = 5
  error_period_seconds = 300
}

# =============================================================================
# SQS (Document Processing Pipeline)
# =============================================================================

module "sqs" {
  source = "../../modules/sqs"

  project_name          = var.project_name
  environment           = var.environment
  documents_bucket_name = module.s3.documents_bucket_name
  documents_bucket_arn  = module.s3.documents_bucket_arn
  kb_sync_lambda_arn    = module.lambda.kb_sync_arn
  kb_sync_function_name = module.lambda.kb_sync_function_name
}

# =============================================================================
# Outputs
# =============================================================================

output "cognito_user_pool_id" {
  value = module.cognito.user_pool_id
}

output "cognito_app_client_id" {
  value = module.cognito.app_client_id
}

output "cognito_domain" {
  value = module.cognito.domain
}

output "websocket_url" {
  value = module.api_gateway_websocket.websocket_url
}

output "rest_api_url" {
  value = module.api_gateway_rest.rest_api_url
}

output "cloudfront_domain" {
  value = module.cloudfront.distribution_domain
}

output "cloudfront_distribution_id" {
  value = module.cloudfront.distribution_id
}

output "documents_bucket" {
  value = module.s3.documents_bucket_name
}

output "frontend_bucket" {
  value = module.s3.frontend_bucket_name
}

output "cloudwatch_metric_namespace" {
  value = module.cloudwatch.metric_namespace
}

output "cloudwatch_alarm_names" {
  value = module.cloudwatch.alarm_names
}
