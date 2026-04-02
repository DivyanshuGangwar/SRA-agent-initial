locals {
  prefix = "${var.project_name}-${var.environment}"
}

# Dead-letter queue
resource "aws_sqs_queue" "document_processing_dlq" {
  name = "${local.prefix}-doc-processing-dlq"

  message_retention_seconds = 1209600 # 14 days

  tags = {
    Project     = var.project_name
    Environment = var.environment
  }
}

# Main document processing queue
resource "aws_sqs_queue" "document_processing" {
  name = "${local.prefix}-doc-processing"

  visibility_timeout_seconds = 360 # 6 minutes (> Lambda timeout)
  message_retention_seconds  = 86400

  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.document_processing_dlq.arn
    maxReceiveCount     = 3
  })

  tags = {
    Project     = var.project_name
    Environment = var.environment
  }
}

# Allow S3 to send messages to SQS
resource "aws_sqs_queue_policy" "document_processing" {
  queue_url = aws_sqs_queue.document_processing.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Sid       = "AllowS3Notification"
      Effect    = "Allow"
      Principal = { Service = "s3.amazonaws.com" }
      Action    = "sqs:SendMessage"
      Resource  = aws_sqs_queue.document_processing.arn
      Condition = {
        ArnEquals = {
          "aws:SourceArn" = var.documents_bucket_arn
        }
      }
    }]
  })
}

# S3 event notification -> SQS
resource "aws_s3_bucket_notification" "documents" {
  bucket = var.documents_bucket_name

  queue {
    queue_arn     = aws_sqs_queue.document_processing.arn
    events        = ["s3:ObjectCreated:*"]
    filter_prefix = "documents/"
  }

  depends_on = [aws_sqs_queue_policy.document_processing]
}

# Lambda event source mapping (SQS -> Lambda)
resource "aws_lambda_event_source_mapping" "kb_sync" {
  event_source_arn = aws_sqs_queue.document_processing.arn
  function_name    = var.kb_sync_lambda_arn
  batch_size       = 10
  enabled          = true
}
