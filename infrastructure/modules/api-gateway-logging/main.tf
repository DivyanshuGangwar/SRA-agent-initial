locals {
  prefix = "${var.project_name}-${var.environment}"
}

resource "aws_iam_role" "apigw_logs" {
  name = "${local.prefix}-apigw-logs-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Principal = {
          Service = "apigateway.amazonaws.com"
        }
        Action = "sts:AssumeRole"
      }
    ]
  })

  tags = {
    Project     = var.project_name
    Environment = var.environment
  }
}

resource "aws_iam_role_policy" "apigw_logs" {
  name = "${local.prefix}-apigw-logs-policy"
  role = aws_iam_role.apigw_logs.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = [
          "logs:CreateLogGroup",
          "logs:CreateLogStream",
          "logs:DescribeLogGroups",
          "logs:DescribeLogStreams",
          "logs:PutLogEvents"
        ]
        Resource = "*"
      }
    ]
  })
}

# REST API (v1) account-level logging role
resource "aws_api_gateway_account" "main" {
  cloudwatch_role_arn = aws_iam_role.apigw_logs.arn
}

 # Note: API Gateway v2 (WebSocket/HTTP) uses the same CloudWatch Logs role
 # set via aws_api_gateway_account. There is no aws_apigatewayv2_account
 # resource in this provider.
