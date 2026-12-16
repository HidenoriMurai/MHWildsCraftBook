terraform {
  required_version = "= 1.17.3"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "= 6.75.0"
    }
  }
  # Start with an operator-controlled local state, then migrate to S3.
}

provider "aws" {
  region              = "ap-northeast-1"
  allowed_account_ids = [var.account_id]
  default_tags {
    tags = { Project = "mhw-craftbook", Stack = local.stack }
  }
}

variable "account_id" {
  type      = string
  sensitive = true
  validation {
    condition     = can(regex("^[0-9]{12}$", var.account_id))
    error_message = "対象アカウントの照合が必要です。"
  }
}
