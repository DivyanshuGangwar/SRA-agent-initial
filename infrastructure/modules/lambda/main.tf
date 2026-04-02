data "aws_region" "current" {}
data "aws_caller_identity" "current" {}

locals {
  prefix = "${var.project_name}-${var.environment}"
  common_env = {
    CONVERSATIONS_TABLE = var.conversations_table_name
    MESSAGES_TABLE      = var.messages_table_name
    TASKS_TABLE         = var.tasks_table_name
    CONNECTIONS_TABLE   = var.connections_table_name
    DOCUMENTS_TABLE     = var.documents_table_name
    DOCUMENTS_BUCKET    = var.documents_bucket_name
    BEDROCK_MODEL_ID    = var.bedrock_model_id
    BEDROCK_RAG_MODEL_ID = var.bedrock_rag_model_id
    KNOWLEDGE_BASE_ID   = var.knowledge_base_id
    WEBSOCKET_ENDPOINT  = var.websocket_endpoint
    COGNITO_USER_POOL_ID = var.cognito_user_pool_id
    COGNITO_APP_CLIENT_ID = var.cognito_app_client_id
    LOG_LEVEL           = "INFO"
  }
}

# --- Lambda Layer ---

resource "aws_s3_object" "lambda_layer" {
  bucket = var.lambda_packages_bucket
  key    = "layers/lambda-layer.zip"
  source = "${path.module}/../../../backend/dist/lambda-layer.zip"
  etag   = filemd5("${path.module}/../../../backend/dist/lambda-layer.zip")

}

resource "aws_lambda_layer_version" "common" {
  layer_name          = "${local.prefix}-common"
  s3_bucket           = var.lambda_packages_bucket
  s3_key              = aws_s3_object.lambda_layer.key
  s3_object_version   = aws_s3_object.lambda_layer.version_id
  compatible_runtimes = ["python3.12"]
  description         = "Shared code: common, models, services + dependencies"

}

# --- IAM Role for Chat Lambdas ---

resource "aws_iam_role" "chat_lambda" {
  name = "${local.prefix}-chat-lambda-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action = "sts:AssumeRole"
      Effect = "Allow"
      Principal = {
        Service = "lambda.amazonaws.com"
      }
    }]
  })

  tags = {
    Project     = var.project_name
    Environment = var.environment
  }
}

resource "aws_iam_role_policy" "chat_lambda" {
  name = "${local.prefix}-chat-lambda-policy"
  role = aws_iam_role.chat_lambda.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "dynamodb:GetItem",
          "dynamodb:PutItem",
          "dynamodb:UpdateItem",
          "dynamodb:DeleteItem",
          "dynamodb:Query",
          "dynamodb:BatchWriteItem",
        ]
        Resource = [
          var.conversations_table_arn,
          "${var.conversations_table_arn}/index/*",
          var.messages_table_arn,
          "${var.messages_table_arn}/index/*",
          var.connections_table_arn,
        ]
      },
      {
        Effect = "Allow"
        Action = [
          "bedrock:InvokeModel",
          "bedrock:InvokeModelWithResponseStream",
        ]
        Resource = [
          "arn:aws:bedrock:*::foundation-model/*",
          "arn:aws:bedrock:*:${data.aws_caller_identity.current.account_id}:inference-profile/*",
        ]
      },
      {
        Effect = "Allow"
        Action = [
          "bedrock:Retrieve",
          "bedrock:RetrieveAndGenerate",
        ]
        Resource = var.knowledge_base_id != "" ? [
          "arn:aws:bedrock:${data.aws_region.current.name}:${data.aws_caller_identity.current.account_id}:knowledge-base/${var.knowledge_base_id}"
        ] : ["*"]
      },
      {
        Effect = "Allow"
        Action = [
          "execute-api:ManageConnections",
        ]
        Resource = ["arn:aws:execute-api:${data.aws_region.current.name}:${data.aws_caller_identity.current.account_id}:*/@connections/*"]
      },
      {
        Effect = "Allow"
        Action = [
          "logs:CreateLogGroup",
          "logs:CreateLogStream",
          "logs:PutLogEvents",
        ]
        Resource = ["arn:aws:logs:${data.aws_region.current.name}:${data.aws_caller_identity.current.account_id}:*"]
      },
    ]
  })
}

# --- IAM Role for API Lambdas ---

resource "aws_iam_role" "api_lambda" {
  name = "${local.prefix}-api-lambda-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action = "sts:AssumeRole"
      Effect = "Allow"
      Principal = {
        Service = "lambda.amazonaws.com"
      }
    }]
  })

  tags = {
    Project     = var.project_name
    Environment = var.environment
  }
}

resource "aws_iam_role_policy" "api_lambda" {
  name = "${local.prefix}-api-lambda-policy"
  role = aws_iam_role.api_lambda.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "dynamodb:GetItem",
          "dynamodb:PutItem",
          "dynamodb:UpdateItem",
          "dynamodb:DeleteItem",
          "dynamodb:Query",
          "dynamodb:BatchWriteItem",
        ]
        Resource = [
          var.conversations_table_arn,
          "${var.conversations_table_arn}/index/*",
          var.messages_table_arn,
          "${var.messages_table_arn}/index/*",
          var.tasks_table_arn,
          "${var.tasks_table_arn}/index/*",
          var.documents_table_arn,
          "${var.documents_table_arn}/index/*",
        ]
      },
      {
        Effect = "Allow"
        Action = [
          "s3:PutObject",
          "s3:GetObject",
          "s3:DeleteObject",
          "s3:ListBucket",
        ]
        Resource = [
          var.documents_bucket_arn,
          "${var.documents_bucket_arn}/*",
        ]
      },
      {
        Effect = "Allow"
        Action = [
          "scheduler:CreateSchedule",
          "scheduler:DeleteSchedule",
          "scheduler:GetSchedule",
        ]
        Resource = ["arn:aws:scheduler:${data.aws_region.current.name}:${data.aws_caller_identity.current.account_id}:schedule/${local.prefix}-tasks/*"]
      },
      {
        Effect   = "Allow"
        Action   = ["iam:PassRole"]
        Resource = [aws_iam_role.scheduler.arn]
      },
      {
        Effect = "Allow"
        Action = [
          "logs:CreateLogGroup",
          "logs:CreateLogStream",
          "logs:PutLogEvents",
        ]
        Resource = ["arn:aws:logs:${data.aws_region.current.name}:${data.aws_caller_identity.current.account_id}:*"]
      },
    ]
  })
}

# --- IAM Role for Event Lambdas ---

resource "aws_iam_role" "event_lambda" {
  name = "${local.prefix}-event-lambda-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action = "sts:AssumeRole"
      Effect = "Allow"
      Principal = {
        Service = "lambda.amazonaws.com"
      }
    }]
  })

  tags = {
    Project     = var.project_name
    Environment = var.environment
  }
}

resource "aws_iam_role_policy" "event_lambda" {
  name = "${local.prefix}-event-lambda-policy"
  role = aws_iam_role.event_lambda.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "dynamodb:GetItem",
          "dynamodb:PutItem",
          "dynamodb:UpdateItem",
          "dynamodb:Query",
        ]
        Resource = [
          var.tasks_table_arn,
          "${var.tasks_table_arn}/index/*",
          var.documents_table_arn,
          "${var.documents_table_arn}/index/*",
        ]
      },
      {
        Effect = "Allow"
        Action = [
          "bedrock:InvokeModel",
        ]
        Resource = ["arn:aws:bedrock:${data.aws_region.current.name}::foundation-model/*"]
      },
      {
        Effect = "Allow"
        Action = [
          "bedrock:StartIngestionJob",
          "bedrock:ListDataSources",
        ]
        Resource = ["*"]
      },
      {
        Effect = "Allow"
        Action = [
          "ses:SendEmail",
          "ses:SendRawEmail",
        ]
        Resource = ["*"]
      },
      {
        Effect = "Allow"
        Action = [
          "sqs:ReceiveMessage",
          "sqs:DeleteMessage",
          "sqs:GetQueueAttributes",
        ]
        Resource = ["arn:aws:sqs:${data.aws_region.current.name}:${data.aws_caller_identity.current.account_id}:${local.prefix}-*"]
      },
      {
        Effect = "Allow"
        Action = [
          "dynamodb:PutItem",
          "dynamodb:Query",
          "dynamodb:GetItem",
        ]
        Resource = [
          var.events_table_arn,
          "${var.events_table_arn}/index/*",
        ]
      },
      {
        Effect = "Allow"
        Action = [
          "logs:CreateLogGroup",
          "logs:CreateLogStream",
          "logs:PutLogEvents",
        ]
        Resource = ["arn:aws:logs:${data.aws_region.current.name}:${data.aws_caller_identity.current.account_id}:*"]
      },
    ]
  })
}

# --- IAM Role for EventBridge Scheduler ---

resource "aws_iam_role" "scheduler" {
  name = "${local.prefix}-scheduler-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Action = "sts:AssumeRole"
      Effect = "Allow"
      Principal = {
        Service = "scheduler.amazonaws.com"
      }
    }]
  })
}

resource "aws_iam_role_policy" "scheduler" {
  name = "${local.prefix}-scheduler-policy"
  role = aws_iam_role.scheduler.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect   = "Allow"
      Action   = ["lambda:InvokeFunction"]
      Resource = [aws_lambda_function.task_executor.arn]
    }]
  })
}

# --- Lambda Functions: Chat ---

resource "aws_s3_object" "handler_chat" {
  bucket = var.lambda_packages_bucket
  key    = "handlers/handler-chat.zip"
  source = "${path.module}/../../../backend/dist/handler-chat.zip"
  etag   = filemd5("${path.module}/../../../backend/dist/handler-chat.zip")
}

resource "aws_lambda_function" "chat_connect" {
  function_name = "${local.prefix}-chat-connect"
  role          = aws_iam_role.chat_lambda.arn
  handler       = "connect.handler"
  runtime       = "python3.12"
  timeout       = 10
  memory_size   = 128

  s3_bucket         = var.lambda_packages_bucket
  s3_key            = aws_s3_object.handler_chat.key
  s3_object_version = aws_s3_object.handler_chat.version_id
  layers            = [aws_lambda_layer_version.common.arn]

  environment {
    variables = local.common_env
  }

  tags = {
    Project     = var.project_name
    Environment = var.environment
  }
}

resource "aws_lambda_function" "chat_disconnect" {
  function_name = "${local.prefix}-chat-disconnect"
  role          = aws_iam_role.chat_lambda.arn
  handler       = "disconnect.handler"
  runtime       = "python3.12"
  timeout       = 10
  memory_size   = 128

  s3_bucket         = var.lambda_packages_bucket
  s3_key            = aws_s3_object.handler_chat.key
  s3_object_version = aws_s3_object.handler_chat.version_id
  layers            = [aws_lambda_layer_version.common.arn]

  environment {
    variables = local.common_env
  }

  tags = {
    Project     = var.project_name
    Environment = var.environment
  }
}

resource "aws_lambda_function" "chat_message" {
  function_name = "${local.prefix}-chat-message"
  role          = aws_iam_role.chat_lambda.arn
  handler       = "message.handler"
  runtime       = "python3.12"
  timeout       = 120
  memory_size   = 256

  s3_bucket         = var.lambda_packages_bucket
  s3_key            = aws_s3_object.handler_chat.key
  s3_object_version = aws_s3_object.handler_chat.version_id
  layers            = [aws_lambda_layer_version.common.arn]

  environment {
    variables = local.common_env
  }

  tags = {
    Project     = var.project_name
    Environment = var.environment
  }
}

resource "aws_lambda_function" "authorizer" {
  function_name = "${local.prefix}-authorizer"
  role          = aws_iam_role.chat_lambda.arn
  handler       = "authorizer.handler"
  runtime       = "python3.12"
  timeout       = 10
  memory_size   = 128

  s3_bucket         = var.lambda_packages_bucket
  s3_key            = aws_s3_object.handler_chat.key
  s3_object_version = aws_s3_object.handler_chat.version_id
  layers            = [aws_lambda_layer_version.common.arn]

  environment {
    variables = local.common_env
  }

  tags = {
    Project     = var.project_name
    Environment = var.environment
  }
}

# --- Lambda Functions: API ---

resource "aws_s3_object" "handler_api" {
  bucket = var.lambda_packages_bucket
  key    = "handlers/handler-api.zip"
  source = "${path.module}/../../../backend/dist/handler-api.zip"
  etag   = filemd5("${path.module}/../../../backend/dist/handler-api.zip")
}

resource "aws_lambda_function" "api_conversations" {
  function_name = "${local.prefix}-api-conversations"
  role          = aws_iam_role.api_lambda.arn
  handler       = "conversations.handler"
  runtime       = "python3.12"
  timeout       = 30
  memory_size   = 128

  s3_bucket         = var.lambda_packages_bucket
  s3_key            = aws_s3_object.handler_api.key
  s3_object_version = aws_s3_object.handler_api.version_id
  layers            = [aws_lambda_layer_version.common.arn]

  environment {
    variables = merge(local.common_env, {
      TASK_EXECUTOR_LAMBDA_ARN = aws_lambda_function.task_executor.arn
      SCHEDULER_ROLE_ARN       = aws_iam_role.scheduler.arn
      SCHEDULER_GROUP_NAME     = "${local.prefix}-tasks"
    })
  }

  tags = {
    Project     = var.project_name
    Environment = var.environment
  }
}

resource "aws_lambda_function" "api_tasks" {
  function_name = "${local.prefix}-api-tasks"
  role          = aws_iam_role.api_lambda.arn
  handler       = "tasks.handler"
  runtime       = "python3.12"
  timeout       = 30
  memory_size   = 128

  s3_bucket         = var.lambda_packages_bucket
  s3_key            = aws_s3_object.handler_api.key
  s3_object_version = aws_s3_object.handler_api.version_id
  layers            = [aws_lambda_layer_version.common.arn]

  environment {
    variables = merge(local.common_env, {
      TASK_EXECUTOR_LAMBDA_ARN = aws_lambda_function.task_executor.arn
      SCHEDULER_ROLE_ARN       = aws_iam_role.scheduler.arn
      SCHEDULER_GROUP_NAME     = "${local.prefix}-tasks"
    })
  }

  tags = {
    Project     = var.project_name
    Environment = var.environment
  }
}

resource "aws_lambda_function" "api_documents" {
  function_name = "${local.prefix}-api-documents"
  role          = aws_iam_role.api_lambda.arn
  handler       = "documents.handler"
  runtime       = "python3.12"
  timeout       = 30
  memory_size   = 128

  s3_bucket         = var.lambda_packages_bucket
  s3_key            = aws_s3_object.handler_api.key
  s3_object_version = aws_s3_object.handler_api.version_id
  layers            = [aws_lambda_layer_version.common.arn]

  environment {
    variables = local.common_env
  }

  tags = {
    Project     = var.project_name
    Environment = var.environment
  }
}

resource "aws_lambda_function" "api_users" {
  function_name = "${local.prefix}-api-users"
  role          = aws_iam_role.api_lambda.arn
  handler       = "users.handler"
  runtime       = "python3.12"
  timeout       = 30
  memory_size   = 128

  s3_bucket         = var.lambda_packages_bucket
  s3_key            = aws_s3_object.handler_api.key
  s3_object_version = aws_s3_object.handler_api.version_id
  layers            = [aws_lambda_layer_version.common.arn]

  environment {
    variables = local.common_env
  }

  tags = {
    Project     = var.project_name
    Environment = var.environment
  }
}

# --- Lambda Functions: Events ---

resource "aws_s3_object" "handler_events" {
  bucket = var.lambda_packages_bucket
  key    = "handlers/handler-events.zip"
  source = "${path.module}/../../../backend/dist/handler-events.zip"
  etag   = filemd5("${path.module}/../../../backend/dist/handler-events.zip")
}

resource "aws_lambda_function" "task_executor" {
  function_name = "${local.prefix}-task-executor"
  role          = aws_iam_role.event_lambda.arn
  handler       = "task_executor.handler"
  runtime       = "python3.12"
  timeout       = 300
  memory_size   = 256

  s3_bucket         = var.lambda_packages_bucket
  s3_key            = aws_s3_object.handler_events.key
  s3_object_version = aws_s3_object.handler_events.version_id
  layers            = [aws_lambda_layer_version.common.arn]

  environment {
    variables = local.common_env
  }

  tags = {
    Project     = var.project_name
    Environment = var.environment
  }
}

resource "aws_lambda_function" "kb_sync" {
  function_name = "${local.prefix}-kb-sync"
  role          = aws_iam_role.event_lambda.arn
  handler       = "kb_sync.handler"
  runtime       = "python3.12"
  timeout       = 300
  memory_size   = 128

  s3_bucket         = var.lambda_packages_bucket
  s3_key            = aws_s3_object.handler_events.key
  s3_object_version = aws_s3_object.handler_events.version_id
  layers            = [aws_lambda_layer_version.common.arn]

  environment {
    variables = local.common_env
  }

  tags = {
    Project     = var.project_name
    Environment = var.environment
  }
}

resource "aws_lambda_function" "event_processor" {
  function_name = "${local.prefix}-event-processor"
  role          = aws_iam_role.event_lambda.arn
  handler       = "event_processor.handler"
  runtime       = "python3.12"
  timeout       = 30
  memory_size   = 128

  s3_bucket         = var.lambda_packages_bucket
  s3_key            = aws_s3_object.handler_events.key
  s3_object_version = aws_s3_object.handler_events.version_id
  layers            = [aws_lambda_layer_version.common.arn]

  environment {
    variables = merge(local.common_env, {
      EVENTS_TABLE = var.events_table_name
    })
  }

  tags = {
    Project     = var.project_name
    Environment = var.environment
  }
}

# --- EventBridge Scheduler Group ---

resource "aws_scheduler_schedule_group" "tasks" {
  name = "${local.prefix}-tasks"

  tags = {
    Project     = var.project_name
    Environment = var.environment
  }
}
