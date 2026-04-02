output "frontend_bucket_name" {
  description = "Name of the frontend S3 bucket"
  value       = aws_s3_bucket.frontend.id
}

output "frontend_bucket_arn" {
  description = "ARN of the frontend S3 bucket"
  value       = aws_s3_bucket.frontend.arn
}

output "frontend_bucket_regional_domain" {
  description = "Regional domain name of the frontend S3 bucket"
  value       = aws_s3_bucket.frontend.bucket_regional_domain_name
}

output "documents_bucket_name" {
  description = "Name of the documents S3 bucket"
  value       = aws_s3_bucket.documents.id
}

output "documents_bucket_arn" {
  description = "ARN of the documents S3 bucket"
  value       = aws_s3_bucket.documents.arn
}

output "lambda_packages_bucket_name" {
  description = "Name of the Lambda packages S3 bucket"
  value       = aws_s3_bucket.lambda_packages.id
}

output "lambda_packages_bucket_arn" {
  description = "ARN of the Lambda packages S3 bucket"
  value       = aws_s3_bucket.lambda_packages.arn
}
