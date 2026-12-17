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

run "notice_policy" {
  command = plan

  assert {
    condition     = try(trimspace(jsondecode(aws_sns_topic_policy.notice.policy).Id) != "", false)
    error_message = "The SNS topic policy needs an Id."
  }

  assert {
    condition = (
      length(jsondecode(aws_sns_topic_policy.notice.policy).Statement) == 2 &&
      length(toset(compact([
        for statement in jsondecode(aws_sns_topic_policy.notice.policy).Statement :
        try(trimspace(statement.Sid), "")
      ]))) == 2
    )
    error_message = "Both SNS statements need distinct, non-empty Sids."
  }

  assert {
    condition = (
      alltrue([for statement in jsondecode(aws_sns_topic_policy.notice.policy).Statement :
        statement.Effect == "Allow" && statement.Action == "sns:Publish" &&
        statement.Resource == aws_sns_topic.notice.arn &&
        statement.Condition.StringEquals["aws:SourceAccount"] == var.account_id
      ]) &&
      { for statement in jsondecode(aws_sns_topic_policy.notice.policy).Statement :
        statement.Principal.Service => statement.Condition.ArnLike["aws:SourceArn"]
        } == {
        "budgets.amazonaws.com"    = "arn:aws:budgets::${var.account_id}:budget/mhw-craftbook-monthly"
        "cloudwatch.amazonaws.com" = "arn:aws:cloudwatch:ap-northeast-1:${var.account_id}:alarm:mhw-*"
      }
    )
    error_message = "Only the project budget and CloudWatch alarms may publish to the notification topic."
  }
}
