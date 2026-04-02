output "chat_connect_function_name" {
  value = aws_lambda_function.chat_connect.function_name
}

output "chat_connect_arn" {
  value = aws_lambda_function.chat_connect.arn
}

output "chat_connect_invoke_arn" {
  value = aws_lambda_function.chat_connect.invoke_arn
}

output "chat_disconnect_function_name" {
  value = aws_lambda_function.chat_disconnect.function_name
}

output "chat_disconnect_arn" {
  value = aws_lambda_function.chat_disconnect.arn
}

output "chat_disconnect_invoke_arn" {
  value = aws_lambda_function.chat_disconnect.invoke_arn
}

output "chat_message_function_name" {
  value = aws_lambda_function.chat_message.function_name
}

output "chat_message_arn" {
  value = aws_lambda_function.chat_message.arn
}

output "chat_message_invoke_arn" {
  value = aws_lambda_function.chat_message.invoke_arn
}

output "authorizer_function_name" {
  value = aws_lambda_function.authorizer.function_name
}

output "authorizer_arn" {
  value = aws_lambda_function.authorizer.arn
}

output "authorizer_invoke_arn" {
  value = aws_lambda_function.authorizer.invoke_arn
}

output "api_conversations_invoke_arn" {
  value = aws_lambda_function.api_conversations.invoke_arn
}

output "api_conversations_function_name" {
  value = aws_lambda_function.api_conversations.function_name
}

output "api_tasks_invoke_arn" {
  value = aws_lambda_function.api_tasks.invoke_arn
}

output "api_tasks_function_name" {
  value = aws_lambda_function.api_tasks.function_name
}

output "api_documents_invoke_arn" {
  value = aws_lambda_function.api_documents.invoke_arn
}

output "api_documents_function_name" {
  value = aws_lambda_function.api_documents.function_name
}

output "api_users_invoke_arn" {
  value = aws_lambda_function.api_users.invoke_arn
}

output "api_users_function_name" {
  value = aws_lambda_function.api_users.function_name
}

output "task_executor_arn" {
  value = aws_lambda_function.task_executor.arn
}

output "task_executor_function_name" {
  value = aws_lambda_function.task_executor.function_name
}

output "kb_sync_arn" {
  value = aws_lambda_function.kb_sync.arn
}

output "kb_sync_function_name" {
  value = aws_lambda_function.kb_sync.function_name
}

output "scheduler_role_arn" {
  value = aws_iam_role.scheduler.arn
}

output "event_processor_arn" {
  value = aws_lambda_function.event_processor.arn
}

output "event_processor_function_name" {
  value = aws_lambda_function.event_processor.function_name
}
