mock_provider "aws" {
  override_during = plan
  mock_resource "aws_sns_topic" {
    defaults = { arn = "arn:aws:sns:ap-northeast-1:000000000000:mhw-craftbook-notice" }
  }
}

variables {
  account_id = "000000000000"
}

run "private_state_and_budget" {
  command = plan
  assert {
    condition = (
      aws_s3_bucket_versioning.state.versioning_configuration[0].status == "Enabled" &&
      aws_s3_bucket_public_access_block.state.block_public_acls &&
      aws_s3_bucket_public_access_block.state.restrict_public_buckets &&
      one(aws_s3_bucket_server_side_encryption_configuration.state.rule).apply_server_side_encryption_by_default[0].sse_algorithm == "AES256"
    )
    error_message = "State protection missing"
  }
  assert {
    condition = (
      aws_budgets_budget.monthly.limit_amount == "12" &&
      aws_budgets_budget.monthly.time_unit == "MONTHLY" &&
      toset([for n in aws_budgets_budget.monthly.notification : n.threshold]) == toset([3, 6, 9, 12]) &&
      alltrue([for n in aws_budgets_budget.monthly.notification : n.notification_type == "ACTUAL" && n.threshold_type == "ABSOLUTE_VALUE"])
    )
    error_message = "Check budget and actual thresholds"
  }
}
