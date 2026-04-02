output "log_group_names" {
  description = "Map of logical name => CloudWatch log group name"
  value       = { for k, v in aws_cloudwatch_log_group.lambda : k => v.name }
}

output "log_group_arns" {
  description = "Map of logical name => CloudWatch log group ARN"
  value       = { for k, v in aws_cloudwatch_log_group.lambda : k => v.arn }
}

output "metric_namespace" {
  description = "CloudWatch custom metric namespace"
  value       = "${var.project_name}-${var.environment}/Lambda"
}

output "sns_topic_arn" {
  description = "SNS topic ARN for alarm notifications (empty if no email configured)"
  value       = length(aws_sns_topic.alarms) > 0 ? aws_sns_topic.alarms[0].arn : ""
}

output "alarm_names" {
  description = "List of all CloudWatch alarm names"
  value = concat(
    [for k, v in aws_cloudwatch_metric_alarm.app_errors : v.alarm_name],
    [for k, v in aws_cloudwatch_metric_alarm.runtime_errors : v.alarm_name],
    [for k, v in aws_cloudwatch_metric_alarm.app_errors_anomaly : v.alarm_name],
  )
}
