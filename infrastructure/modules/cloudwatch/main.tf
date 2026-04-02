locals {
  prefix = "${var.project_name}-${var.environment}"
  error_metric_namespace = var.error_metric_namespace != "" ? var.error_metric_namespace : "${local.prefix}/Errors"

  lambda_log_group_names = {
    for k, v in var.lambda_function_names :
    k => "/aws/lambda/${v}"
  }

  api_gateway_log_groups = merge(
    var.api_gateway_rest_api_id != "" ? {
      apigw_rest = "API-Gateway-Execution-Logs_${var.api_gateway_rest_api_id}/${var.environment}"
    } : {},
    var.api_gateway_websocket_api_id != "" ? {
      apigw_ws = "API-Gateway-Execution-Logs_${var.api_gateway_websocket_api_id}/${var.environment}"
    } : {}
  )
}

# =============================================================================
# 1. CloudWatch Log Groups — explicit lifecycle management
# =============================================================================

resource "aws_cloudwatch_log_group" "lambda" {
  for_each = var.create_log_groups ? var.lambda_function_names : {}

  name              = local.lambda_log_group_names[each.key]
  retention_in_days = var.log_retention_days

  tags = {
    Project     = var.project_name
    Environment = var.environment
    Function    = each.key
  }
}

# =============================================================================
# 1b. Metric Filters — generic error filter for all log groups
# =============================================================================

locals {
  error_log_groups = merge(
    {
      for k, v in var.lambda_function_names :
      "lambda_${k}" => {
        name    = local.lambda_log_group_names[k]
        service = "lambda/${k}"
      }
    },
    {
      for k, v in local.api_gateway_log_groups :
      k => {
        name    = v
        service = k
      }
    },
    {
      for k, v in var.additional_log_groups :
      "extra_${k}" => {
        name    = v
        service = k
      }
    }
  )
}

resource "aws_cloudwatch_log_metric_filter" "all_errors" {
  for_each = local.error_log_groups

  name           = "${local.prefix}-${each.key}-errors"
  log_group_name = each.value.name
  pattern        = var.error_pattern

  metric_transformation {
    name      = "${each.key}-errors"
    namespace = local.error_metric_namespace
    value     = "1"
  }
}

# =============================================================================
# 2. Metric Filters — extract error counts from structured JSON logs
# =============================================================================

# --- Filter: Application-level ERROR logs (from Python logging) ---
resource "aws_cloudwatch_log_metric_filter" "app_errors" {
  for_each = var.lambda_function_names

  name           = "${local.prefix}-${each.key}-app-errors"
  log_group_name = local.lambda_log_group_names[each.key]
  pattern        = "{ $.level = \"ERROR\" }"

  metric_transformation {
    name          = "${each.key}-app-errors"
    namespace     = "${local.prefix}/Lambda"
    value         = "1"
  }
}

# --- Filter: Lambda runtime/invocation errors (unhandled exceptions, timeouts) ---
resource "aws_cloudwatch_log_metric_filter" "runtime_errors" {
  for_each = var.lambda_function_names

  name           = "${local.prefix}-${each.key}-runtime-errors"
  log_group_name = local.lambda_log_group_names[each.key]
  pattern        = "?\"Task timed out\" ?\"Runtime.HandlerNotFound\" ?\"Runtime.ImportModuleError\" ?\"Runtime.ExitError\" ?\"Traceback (most recent call last)\""

  metric_transformation {
    name          = "${each.key}-runtime-errors"
    namespace     = "${local.prefix}/Lambda"
    value         = "1"
  }
}

# --- Filter: WARNING logs ---
resource "aws_cloudwatch_log_metric_filter" "warnings" {
  for_each = var.lambda_function_names

  name           = "${local.prefix}-${each.key}-warnings"
  log_group_name = local.lambda_log_group_names[each.key]
  pattern        = "{ $.level = \"WARNING\" }"

  metric_transformation {
    name          = "${each.key}-warnings"
    namespace     = "${local.prefix}/Lambda"
    value         = "1"
  }
}

# --- Filter: Cold starts (INIT_START in Lambda runtime logs) ---
resource "aws_cloudwatch_log_metric_filter" "cold_starts" {
  for_each = var.lambda_function_names

  name           = "${local.prefix}-${each.key}-cold-starts"
  log_group_name = local.lambda_log_group_names[each.key]
  pattern        = "INIT_START"

  metric_transformation {
    name          = "${each.key}-cold-starts"
    namespace     = "${local.prefix}/Lambda"
    value         = "1"
  }
}

# --- Filter: Bedrock throttling (for chat-message, task-executor) ---
resource "aws_cloudwatch_log_metric_filter" "bedrock_throttles" {
  for_each = {
    for k, v in var.lambda_function_names : k => v
    if contains(["chat_message", "task_executor"], k)
  }

  name           = "${local.prefix}-${each.key}-bedrock-throttles"
  log_group_name = local.lambda_log_group_names[each.key]
  pattern        = "?\"ThrottlingException\" ?\"ModelStreamErrorException\" ?\"ServiceQuotaExceededException\""

  metric_transformation {
    name          = "${each.key}-bedrock-throttles"
    namespace     = "${local.prefix}/Lambda"
    value         = "1"
  }
}

# --- Filter: DynamoDB errors ---
resource "aws_cloudwatch_log_metric_filter" "dynamodb_errors" {
  for_each = var.lambda_function_names

  name           = "${local.prefix}-${each.key}-dynamodb-errors"
  log_group_name = local.lambda_log_group_names[each.key]
  pattern        = "?\"ProvisionedThroughputExceededException\" ?\"ConditionalCheckFailedException\" ?\"ValidationException\" ?\"ResourceNotFoundException\""

  metric_transformation {
    name          = "${each.key}-dynamodb-errors"
    namespace     = "${local.prefix}/Lambda"
    value         = "1"
  }
}

# =============================================================================
# 3. SNS Topic for Alarms (only if alarm_email is provided)
# =============================================================================

resource "aws_sns_topic" "alarms" {
  count = var.alarm_email != "" ? 1 : 0

  name = "${local.prefix}-lambda-alarms"

  tags = {
    Project     = var.project_name
    Environment = var.environment
  }
}

resource "aws_sns_topic_subscription" "alarm_email" {
  count = var.alarm_email != "" ? 1 : 0

  topic_arn = aws_sns_topic.alarms[0].arn
  protocol  = "email"
  endpoint  = var.alarm_email
}

# =============================================================================
# 4. CloudWatch Alarms — triggers on error thresholds
# =============================================================================

# --- Per-function application error alarm ---
resource "aws_cloudwatch_metric_alarm" "app_errors" {
  for_each = var.lambda_function_names

  alarm_name          = "${local.prefix}-${each.key}-app-errors"
  alarm_description   = "Application errors in ${each.value} Lambda (${var.error_threshold}+ errors in ${var.error_period_seconds}s)"
  comparison_operator = "GreaterThanOrEqualToThreshold"
  evaluation_periods  = var.error_evaluation_periods
  metric_name         = "${each.key}-app-errors"
  namespace           = "${local.prefix}/Lambda"
  period              = var.error_period_seconds
  statistic           = "Sum"
  threshold           = var.error_threshold
  treat_missing_data  = "notBreaching"

  alarm_actions = var.alarm_email != "" ? [aws_sns_topic.alarms[0].arn] : []
  ok_actions    = var.alarm_email != "" ? [aws_sns_topic.alarms[0].arn] : []

  tags = {
    Project     = var.project_name
    Environment = var.environment
    Function    = each.key
  }
}

# --- Per-function runtime error alarm (lower threshold — these are critical) ---
resource "aws_cloudwatch_metric_alarm" "runtime_errors" {
  for_each = var.lambda_function_names

  alarm_name          = "${local.prefix}-${each.key}-runtime-errors"
  alarm_description   = "Runtime/crash errors in ${each.value} Lambda (1+ errors in ${var.error_period_seconds}s)"
  comparison_operator = "GreaterThanOrEqualToThreshold"
  evaluation_periods  = var.error_evaluation_periods
  metric_name         = "${each.key}-runtime-errors"
  namespace           = "${local.prefix}/Lambda"
  period              = var.error_period_seconds
  statistic           = "Sum"
  threshold           = 1
  treat_missing_data  = "notBreaching"

  alarm_actions = var.alarm_email != "" ? [aws_sns_topic.alarms[0].arn] : []
  ok_actions    = var.alarm_email != "" ? [aws_sns_topic.alarms[0].arn] : []

  tags = {
    Project     = var.project_name
    Environment = var.environment
    Function    = each.key
  }
}

# =============================================================================
# 5. Anomaly Detection Alarms — detect unusual error spikes per function
# =============================================================================

# CloudWatch anomaly detection uses machine learning to model expected
# error patterns, then alarms when actual values breach the band.
# This catches gradual regressions that stay below static thresholds.

resource "aws_cloudwatch_metric_alarm" "app_errors_anomaly" {
  for_each = var.lambda_function_names

  alarm_name          = "${local.prefix}-${each.key}-app-errors-anomaly"
  alarm_description   = "Anomalous error rate in ${each.value} Lambda (ML-based)"
  comparison_operator = "GreaterThanUpperThreshold"
  evaluation_periods  = var.anomaly_evaluation_periods
  threshold_metric_id = "anomaly_band"
  treat_missing_data  = "notBreaching"

  metric_query {
    id          = "error_count"
    return_data = true

    metric {
      metric_name = "${each.key}-app-errors"
      namespace   = "${local.prefix}/Lambda"
      period      = var.anomaly_period_seconds
      stat        = "Sum"
    }
  }

  metric_query {
    id          = "anomaly_band"
    expression  = "ANOMALY_DETECTION_BAND(error_count, ${var.anomaly_band_stddev})"
    label       = "Anomaly band (${var.anomaly_band_stddev} std dev)"
    return_data = true
  }

  alarm_actions = var.alarm_email != "" ? [aws_sns_topic.alarms[0].arn] : []
  ok_actions    = var.alarm_email != "" ? [aws_sns_topic.alarms[0].arn] : []

  tags = {
    Project     = var.project_name
    Environment = var.environment
    Function    = each.key
    AlarmType   = "anomaly-detection"
  }
}
