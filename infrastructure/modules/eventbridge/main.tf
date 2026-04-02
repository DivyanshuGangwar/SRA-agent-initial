locals {
  prefix = "${var.project_name}-${var.environment}"
}

# =============================================================================
# EventBridge Rule — capture CloudWatch alarm state changes
# =============================================================================

# CloudWatch alarms automatically publish state changes to the default event bus.
# This rule captures those events for our project's alarms and routes them to
# the event-processor Lambda.

resource "aws_cloudwatch_event_rule" "alarm_state_change" {
  name        = "${local.prefix}-alarm-state-change"
  description = "Routes CloudWatch alarm state changes to event-processor Lambda"

  event_pattern = jsonencode({
    source      = ["aws.cloudwatch"]
    detail-type = ["CloudWatch Alarm State Change"]
    detail = {
      alarmName = [{ prefix = local.prefix }]
    }
  })

  tags = {
    Project     = var.project_name
    Environment = var.environment
  }
}

resource "aws_cloudwatch_event_target" "alarm_to_processor" {
  rule = aws_cloudwatch_event_rule.alarm_state_change.name
  arn  = var.event_processor_lambda_arn
}

# Allow EventBridge to invoke the event-processor Lambda
resource "aws_lambda_permission" "eventbridge_invoke" {
  statement_id  = "AllowEventBridgeInvoke"
  action        = "lambda:InvokeFunction"
  function_name = var.event_processor_function_name
  principal     = "events.amazonaws.com"
  source_arn    = aws_cloudwatch_event_rule.alarm_state_change.arn
}
