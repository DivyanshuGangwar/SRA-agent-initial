output "document_processing_queue_url" {
  value = aws_sqs_queue.document_processing.url
}

output "document_processing_queue_arn" {
  value = aws_sqs_queue.document_processing.arn
}

output "dlq_url" {
  value = aws_sqs_queue.document_processing_dlq.url
}
