output "rest_api_id" {
  description = "REST API Gateway ID"
  value       = aws_api_gateway_rest_api.main.id
}

output "rest_api_url" {
  description = "REST API base URL"
  value       = "${aws_api_gateway_stage.main.invoke_url}/v1"
}

output "execution_arn" {
  description = "Execution ARN of the REST API"
  value       = aws_api_gateway_rest_api.main.execution_arn
}
