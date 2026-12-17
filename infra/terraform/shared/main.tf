locals {
  stack = "shared"
}

resource "aws_s3_bucket" "state" {
  bucket_prefix = "mhw-craftbook-state-"
  force_destroy = false
  lifecycle {
    prevent_destroy = true
  }
}

resource "aws_s3_bucket_public_access_block" "state" {
  bucket                  = aws_s3_bucket.state.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_versioning" "state" {
  bucket = aws_s3_bucket.state.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "state" {
  bucket = aws_s3_bucket.state.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_policy" "state" {
  bucket = aws_s3_bucket.state.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Deny", Principal = "*", Action = "s3:*"
      Resource  = [aws_s3_bucket.state.arn, "${aws_s3_bucket.state.arn}/*"]
      Condition = { Bool = { "aws:SecureTransport" = "false" } }
    }]
  })
  depends_on = [aws_s3_bucket_public_access_block.state]
}

resource "aws_sns_topic" "notice" {
  name = "mhw-craftbook-notice"
}

# No subscription or address in state. The owner confirms the subscription separately.
resource "aws_sns_topic_policy" "notice" {
  arn = aws_sns_topic.notice.arn
  policy = jsonencode({
    Id      = "MhwCraftbookNoticePolicy"
    Version = "2012-10-17"
    Statement = [for sid, source in {
      AllowBudgetNotifications = {
        service = "budgets.amazonaws.com"
        arn     = "arn:aws:budgets::${var.account_id}:budget/mhw-craftbook-monthly"
      }
      AllowCloudWatchAlarms = {
        service = "cloudwatch.amazonaws.com"
        arn     = "arn:aws:cloudwatch:ap-northeast-1:${var.account_id}:alarm:mhw-*"
      }
      } : {
      Sid       = sid
      Effect    = "Allow"
      Principal = { Service = source.service }
      Action    = "sns:Publish"
      Resource  = aws_sns_topic.notice.arn
      Condition = {
        StringEquals = { "aws:SourceAccount" = var.account_id }
        ArnLike      = { "aws:SourceArn" = source.arn }
      }
    }]
  })
}

resource "aws_budgets_budget" "monthly" {
  name         = "mhw-craftbook-monthly"
  budget_type  = "COST"
  limit_amount = "12"
  limit_unit   = "USD"
  time_unit    = "MONTHLY"
  cost_types {
    include_credit   = false
    include_discount = false
    include_refund   = false
    include_tax      = true
  }
  dynamic "notification" {
    for_each = [3, 6, 9, 12]
    content {
      comparison_operator       = "GREATER_THAN"
      threshold                 = notification.value
      threshold_type            = "ABSOLUTE_VALUE"
      notification_type         = "ACTUAL"
      subscriber_sns_topic_arns = [aws_sns_topic.notice.arn]
    }
  }
  depends_on = [aws_sns_topic_policy.notice]
}

output "state_bucket" {
  value     = aws_s3_bucket.state.id
  sensitive = true
}

output "notice_topic" {
  value     = aws_sns_topic.notice.arn
  sensitive = true
}
