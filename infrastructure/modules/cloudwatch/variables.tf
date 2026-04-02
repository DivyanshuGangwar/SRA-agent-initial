variable "project_name" {
  description = "Name of the project"
  type        = string
}

variable "environment" {
  description = "Deployment environment"
  type        = string
}

variable "lambda_function_names" {
  description = "Map of logical name => Lambda function name for log groups and metric filters"
  type        = map(string)
}

variable "create_log_groups" {
  description = "Whether to create/manage Lambda log groups (set false if they already exist)"
  type        = bool
  default     = false
}

variable "api_gateway_rest_api_id" {
  description = "Optional REST API ID for execution log group filters"
  type        = string
  default     = ""
}

variable "api_gateway_websocket_api_id" {
  description = "Optional WebSocket API ID for execution log group filters"
  type        = string
  default     = ""
}

variable "additional_log_groups" {
  description = "Optional extra log groups to include (map of service name => log group name)"
  type        = map(string)
  default     = {}
}

variable "error_metric_namespace" {
  description = "CloudWatch metric namespace for error metrics (optional)"
  type        = string
  default     = ""
}

variable "error_pattern" {
  description = "CloudWatch Logs filter pattern to match errors"
  type        = string
  default     = "?ERROR ?Error ?Exception ?Traceback ?\"Task timed out\" ?\"Runtime\""
}

variable "log_retention_days" {
  description = "CloudWatch log retention in days"
  type        = number
  default     = 14
}

variable "alarm_email" {
  description = "Email address for CloudWatch alarm notifications (optional)"
  type        = string
  default     = ""
}

variable "error_threshold" {
  description = "Number of errors in evaluation period to trigger alarm"
  type        = number
  default     = 5
}

variable "error_evaluation_periods" {
  description = "Number of evaluation periods for error alarm"
  type        = number
  default     = 1
}

variable "error_period_seconds" {
  description = "Length of each evaluation period in seconds"
  type        = number
  default     = 300
}

# --- Anomaly Detection ---

variable "anomaly_evaluation_periods" {
  description = "Number of evaluation periods for anomaly detection alarm"
  type        = number
  default     = 2
}

variable "anomaly_period_seconds" {
  description = "Period for anomaly detection metric evaluation"
  type        = number
  default     = 300
}

variable "anomaly_band_stddev" {
  description = "Standard deviations for anomaly detection band (higher = less sensitive)"
  type        = number
  default     = 2
}
