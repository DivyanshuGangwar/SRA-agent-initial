locals {
  prefix = "${var.project_name}-${var.environment}"
}

resource "aws_api_gateway_rest_api" "main" {
  name        = "${local.prefix}-api"
  description = "Personal Assistant REST API"

  endpoint_configuration {
    types = ["REGIONAL"]
  }

  tags = {
    Project     = var.project_name
    Environment = var.environment
  }
}

# --- Cognito Authorizer ---

resource "aws_api_gateway_authorizer" "cognito" {
  name            = "${local.prefix}-cognito"
  rest_api_id     = aws_api_gateway_rest_api.main.id
  type            = "COGNITO_USER_POOLS"
  provider_arns   = [var.cognito_user_pool_arn]
  identity_source = "method.request.header.Authorization"
}

# --- /v1 resource ---

resource "aws_api_gateway_resource" "v1" {
  rest_api_id = aws_api_gateway_rest_api.main.id
  parent_id   = aws_api_gateway_rest_api.main.root_resource_id
  path_part   = "v1"
}

# --- /v1/conversations ---

resource "aws_api_gateway_resource" "conversations" {
  rest_api_id = aws_api_gateway_rest_api.main.id
  parent_id   = aws_api_gateway_resource.v1.id
  path_part   = "conversations"
}

resource "aws_api_gateway_resource" "conversation_id" {
  rest_api_id = aws_api_gateway_rest_api.main.id
  parent_id   = aws_api_gateway_resource.conversations.id
  path_part   = "{id}"
}

# GET /v1/conversations
module "conversations_get" {
  source = "./method"

  rest_api_id   = aws_api_gateway_rest_api.main.id
  resource_id   = aws_api_gateway_resource.conversations.id
  http_method   = "GET"
  authorizer_id = aws_api_gateway_authorizer.cognito.id
  lambda_uri    = var.api_conversations_invoke_arn
}

# GET /v1/conversations/{id}
module "conversation_get" {
  source = "./method"

  rest_api_id   = aws_api_gateway_rest_api.main.id
  resource_id   = aws_api_gateway_resource.conversation_id.id
  http_method   = "GET"
  authorizer_id = aws_api_gateway_authorizer.cognito.id
  lambda_uri    = var.api_conversations_invoke_arn
}

# DELETE /v1/conversations/{id}
module "conversation_delete" {
  source = "./method"

  rest_api_id   = aws_api_gateway_rest_api.main.id
  resource_id   = aws_api_gateway_resource.conversation_id.id
  http_method   = "DELETE"
  authorizer_id = aws_api_gateway_authorizer.cognito.id
  lambda_uri    = var.api_conversations_invoke_arn
}

# --- /v1/tasks ---

resource "aws_api_gateway_resource" "tasks" {
  rest_api_id = aws_api_gateway_rest_api.main.id
  parent_id   = aws_api_gateway_resource.v1.id
  path_part   = "tasks"
}

resource "aws_api_gateway_resource" "task_id" {
  rest_api_id = aws_api_gateway_rest_api.main.id
  parent_id   = aws_api_gateway_resource.tasks.id
  path_part   = "{id}"
}

module "tasks_get" {
  source        = "./method"
  rest_api_id   = aws_api_gateway_rest_api.main.id
  resource_id   = aws_api_gateway_resource.tasks.id
  http_method   = "GET"
  authorizer_id = aws_api_gateway_authorizer.cognito.id
  lambda_uri    = var.api_tasks_invoke_arn
}

module "tasks_post" {
  source        = "./method"
  rest_api_id   = aws_api_gateway_rest_api.main.id
  resource_id   = aws_api_gateway_resource.tasks.id
  http_method   = "POST"
  authorizer_id = aws_api_gateway_authorizer.cognito.id
  lambda_uri    = var.api_tasks_invoke_arn
}

module "task_get" {
  source        = "./method"
  rest_api_id   = aws_api_gateway_rest_api.main.id
  resource_id   = aws_api_gateway_resource.task_id.id
  http_method   = "GET"
  authorizer_id = aws_api_gateway_authorizer.cognito.id
  lambda_uri    = var.api_tasks_invoke_arn
}

module "task_put" {
  source        = "./method"
  rest_api_id   = aws_api_gateway_rest_api.main.id
  resource_id   = aws_api_gateway_resource.task_id.id
  http_method   = "PUT"
  authorizer_id = aws_api_gateway_authorizer.cognito.id
  lambda_uri    = var.api_tasks_invoke_arn
}

module "task_delete" {
  source        = "./method"
  rest_api_id   = aws_api_gateway_rest_api.main.id
  resource_id   = aws_api_gateway_resource.task_id.id
  http_method   = "DELETE"
  authorizer_id = aws_api_gateway_authorizer.cognito.id
  lambda_uri    = var.api_tasks_invoke_arn
}

# --- /v1/documents ---

resource "aws_api_gateway_resource" "documents" {
  rest_api_id = aws_api_gateway_rest_api.main.id
  parent_id   = aws_api_gateway_resource.v1.id
  path_part   = "documents"
}

resource "aws_api_gateway_resource" "documents_presigned" {
  rest_api_id = aws_api_gateway_rest_api.main.id
  parent_id   = aws_api_gateway_resource.documents.id
  path_part   = "presigned-url"
}

module "documents_get" {
  source        = "./method"
  rest_api_id   = aws_api_gateway_rest_api.main.id
  resource_id   = aws_api_gateway_resource.documents.id
  http_method   = "GET"
  authorizer_id = aws_api_gateway_authorizer.cognito.id
  lambda_uri    = var.api_documents_invoke_arn
}

module "documents_delete" {
  source        = "./method"
  rest_api_id   = aws_api_gateway_rest_api.main.id
  resource_id   = aws_api_gateway_resource.documents.id
  http_method   = "DELETE"
  authorizer_id = aws_api_gateway_authorizer.cognito.id
  lambda_uri    = var.api_documents_invoke_arn
}

module "documents_presigned_post" {
  source        = "./method"
  rest_api_id   = aws_api_gateway_rest_api.main.id
  resource_id   = aws_api_gateway_resource.documents_presigned.id
  http_method   = "POST"
  authorizer_id = aws_api_gateway_authorizer.cognito.id
  lambda_uri    = var.api_documents_invoke_arn
}

# --- /v1/users/preferences ---

resource "aws_api_gateway_resource" "users" {
  rest_api_id = aws_api_gateway_rest_api.main.id
  parent_id   = aws_api_gateway_resource.v1.id
  path_part   = "users"
}

resource "aws_api_gateway_resource" "preferences" {
  rest_api_id = aws_api_gateway_rest_api.main.id
  parent_id   = aws_api_gateway_resource.users.id
  path_part   = "preferences"
}

module "preferences_get" {
  source        = "./method"
  rest_api_id   = aws_api_gateway_rest_api.main.id
  resource_id   = aws_api_gateway_resource.preferences.id
  http_method   = "GET"
  authorizer_id = aws_api_gateway_authorizer.cognito.id
  lambda_uri    = var.api_users_invoke_arn
}

module "preferences_put" {
  source        = "./method"
  rest_api_id   = aws_api_gateway_rest_api.main.id
  resource_id   = aws_api_gateway_resource.preferences.id
  http_method   = "PUT"
  authorizer_id = aws_api_gateway_authorizer.cognito.id
  lambda_uri    = var.api_users_invoke_arn
}

# --- CORS: OPTIONS for each resource ---

module "conversations_options" {
  source      = "./cors"
  rest_api_id = aws_api_gateway_rest_api.main.id
  resource_id = aws_api_gateway_resource.conversations.id
}

module "conversation_id_options" {
  source      = "./cors"
  rest_api_id = aws_api_gateway_rest_api.main.id
  resource_id = aws_api_gateway_resource.conversation_id.id
}

module "tasks_options" {
  source      = "./cors"
  rest_api_id = aws_api_gateway_rest_api.main.id
  resource_id = aws_api_gateway_resource.tasks.id
}

module "task_id_options" {
  source      = "./cors"
  rest_api_id = aws_api_gateway_rest_api.main.id
  resource_id = aws_api_gateway_resource.task_id.id
}

module "documents_options" {
  source      = "./cors"
  rest_api_id = aws_api_gateway_rest_api.main.id
  resource_id = aws_api_gateway_resource.documents.id
}

module "documents_presigned_options" {
  source      = "./cors"
  rest_api_id = aws_api_gateway_rest_api.main.id
  resource_id = aws_api_gateway_resource.documents_presigned.id
}

module "preferences_options" {
  source      = "./cors"
  rest_api_id = aws_api_gateway_rest_api.main.id
  resource_id = aws_api_gateway_resource.preferences.id
}

# --- Deployment ---

resource "aws_api_gateway_deployment" "main" {
  rest_api_id = aws_api_gateway_rest_api.main.id

  triggers = {
    redeployment = sha1(jsonencode([
      aws_api_gateway_resource.v1,
      aws_api_gateway_resource.conversations,
      aws_api_gateway_resource.conversation_id,
      aws_api_gateway_resource.tasks,
      aws_api_gateway_resource.task_id,
      aws_api_gateway_resource.documents,
      aws_api_gateway_resource.documents_presigned,
      aws_api_gateway_resource.users,
      aws_api_gateway_resource.preferences,
    ]))
  }

  lifecycle {
    create_before_destroy = true
  }

  depends_on = [
    module.conversations_get,
    module.conversation_get,
    module.conversation_delete,
    module.tasks_get,
    module.tasks_post,
    module.task_get,
    module.task_put,
    module.task_delete,
    module.documents_get,
    module.documents_delete,
    module.documents_presigned_post,
    module.preferences_get,
    module.preferences_put,
  ]
}

resource "aws_api_gateway_stage" "main" {
  deployment_id = aws_api_gateway_deployment.main.id
  rest_api_id   = aws_api_gateway_rest_api.main.id
  stage_name    = var.environment

  tags = {
    Project     = var.project_name
    Environment = var.environment
  }
}

# --- Execution Logs / Metrics (all methods) ---

resource "aws_api_gateway_method_settings" "all" {
  rest_api_id = aws_api_gateway_rest_api.main.id
  stage_name  = aws_api_gateway_stage.main.stage_name
  method_path = "*/*"

  settings {
    metrics_enabled    = true
    logging_level      = "ERROR"
    data_trace_enabled = false
  }
}

# --- Lambda Permissions ---

resource "aws_lambda_permission" "conversations" {
  statement_id  = "AllowAPIGateway"
  action        = "lambda:InvokeFunction"
  function_name = var.api_conversations_function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_api_gateway_rest_api.main.execution_arn}/*"
}

resource "aws_lambda_permission" "tasks" {
  statement_id  = "AllowAPIGateway"
  action        = "lambda:InvokeFunction"
  function_name = var.api_tasks_function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_api_gateway_rest_api.main.execution_arn}/*"
}

resource "aws_lambda_permission" "documents" {
  statement_id  = "AllowAPIGateway"
  action        = "lambda:InvokeFunction"
  function_name = var.api_documents_function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_api_gateway_rest_api.main.execution_arn}/*"
}

resource "aws_lambda_permission" "users" {
  statement_id  = "AllowAPIGateway"
  action        = "lambda:InvokeFunction"
  function_name = var.api_users_function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_api_gateway_rest_api.main.execution_arn}/*"
}
