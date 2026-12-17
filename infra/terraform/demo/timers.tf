resource "aws_scheduler_schedule_group" "demo" {
  name = local.stack
}

locals {
  targets = merge({
    warning = {
      time   = timeadd(var.started_at, "330m")
      arn    = local.topic
      input  = jsonencode({ demo = local.stack, notice = "実演の停止予定まで30分です。撤去確認を開始してください。", stop_utc = local.deadline })
      action = "sns:Publish"
      scope  = local.topic
    }
    ec2 = {
      time   = local.deadline
      arn    = "arn:aws:scheduler:::aws-sdk:ec2:stopInstances"
      input  = jsonencode({ InstanceIds = [aws_instance.web.id] })
      action = "ec2:StopInstances"
      scope  = aws_instance.web.arn
    }
    # Scheduler's universal target uses Db, while the RDS API uses DB.
    rds = {
      time   = local.deadline
      arn    = "arn:aws:scheduler:::aws-sdk:rds:stopDBInstance"
      input  = jsonencode({ DbInstanceIdentifier = aws_db_instance.db.identifier })
      action = "rds:StopDBInstance"
      scope  = aws_db_instance.db.arn
    }
    }, local.approved ? {
    release = {
      time   = local.release
      arn    = aws_lambda_function.release[0].arn
      input  = jsonencode({ demo = local.stack, release = local.release })
      action = "lambda:InvokeFunction"
      scope  = aws_lambda_function.release[0].arn
    }
  } : {})
}

resource "aws_iam_role" "timer" {
  for_each = local.targets
  name     = "${local.stack}-${each.key}-timer"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow", Principal = { Service = "scheduler.amazonaws.com" }, Action = "sts:AssumeRole"
      Condition = { StringEquals = {
        "aws:SourceAccount" = var.account_id
        "aws:SourceArn"     = aws_scheduler_schedule_group.demo.arn
      } }
    }]
  })
}

resource "aws_iam_role_policy" "timer" {
  for_each = local.targets
  role     = aws_iam_role.timer[each.key].id
  policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Action = each.value.action, Resource = each.value.scope }]
  })
}

resource "aws_scheduler_schedule" "timer" {
  for_each                     = local.targets
  name                         = "${local.stack}-${each.key}"
  group_name                   = aws_scheduler_schedule_group.demo.name
  schedule_expression          = "at(${formatdate("YYYY-MM-DD'T'hh:mm:ss", each.value.time)})"
  schedule_expression_timezone = "UTC"
  state                        = "ENABLED"
  flexible_time_window {
    mode = "OFF"
  }
  target {
    arn      = each.value.arn
    role_arn = aws_iam_role.timer[each.key].arn
    input    = each.value.input
    retry_policy {
      maximum_event_age_in_seconds = 300
      maximum_retry_attempts       = 2
    }
  }
  depends_on = [aws_iam_role_policy.timer, aws_lambda_function_event_invoke_config.release]
}

locals {
  alarms = merge({
    scheduler = {
      namespace  = "AWS/Scheduler", metric = "InvocationDroppedCount"
      dimensions = { ScheduleGroup = aws_scheduler_schedule_group.demo.name }
    }
    }, local.approved ? { for metric in ["Errors", "AsyncEventsDropped", "Throttles"] : metric => {
      namespace  = "AWS/Lambda", metric = metric
      dimensions = { FunctionName = aws_lambda_function.release[0].function_name }
    }
  } : {})
}

resource "aws_cloudwatch_metric_alarm" "failure" {
  for_each            = local.alarms
  alarm_name          = "${local.stack}-${each.key}"
  namespace           = each.value.namespace
  metric_name         = each.value.metric
  dimensions          = each.value.dimensions
  period              = 60
  statistic           = "Sum"
  evaluation_periods  = 1
  comparison_operator = "GreaterThanThreshold"
  threshold           = 0
  treat_missing_data  = "notBreaching"
  alarm_actions       = [local.topic]
}
