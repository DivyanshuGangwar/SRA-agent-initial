terraform {
  backend "s3" {
    bucket         = "personal-assistant-tf-state-dev"
    key            = "dev/terraform.tfstate"
    region         = "us-east-1"
    dynamodb_table = "personal-assistant-tf-lock"
    encrypt        = true
  }
}
