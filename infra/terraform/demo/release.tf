resource "aws_iam_role" "release" {
  count = local.approved ? 1 : 0
  name  = "${local.stack}-return-ip"
  assume_role_policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Principal = { Service = "lambda.amazonaws.com" }, Action = "sts:AssumeRole" }]
  })
}

resource "aws_iam_role_policy" "release" {
  count = local.approved ? 1 : 0
  role  = aws_iam_role.release[0].id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      { Effect = "Allow", Action = ["ec2:DescribeInstances", "ec2:DescribeAddresses"], Resource = "*",
      Condition = { StringEquals = { "aws:RequestedRegion" = "ap-northeast-1" } } },
      { Effect = "Allow", Action = "ec2:DisassociateAddress", Resource = [
        aws_eip.demo.arn,
        "arn:aws:ec2:ap-northeast-1:${var.account_id}:network-interface/${aws_instance.web.primary_network_interface_id}"
      ] },
      { Effect = "Allow", Action = "ec2:ReleaseAddress", Resource = aws_eip.demo.arn,
      Condition = { StringEquals = { "ec2:ResourceTag/OwnerInstance" = var.release_approval.instance_id, "ec2:ResourceTag/Stack" = local.stack } } },
      { Effect = "Allow", Action = "sns:Publish", Resource = local.topic }
    ]
  })
}

resource "aws_lambda_function" "release" {
  count            = local.approved ? 1 : 0
  function_name    = "${local.stack}-return-ip"
  role             = aws_iam_role.release[0].arn
  filename         = "${path.module}/build/release.zip"
  source_code_hash = filebase64sha256("${path.module}/build/release.zip")
  runtime          = "python3.13"
  architectures    = ["arm64"]
  handler          = "release_ip.handler"
  memory_size      = 128
  timeout          = 120
  environment {
    variables = {
      STACK         = local.stack
      INSTANCE_ID   = var.release_approval.instance_id
      ALLOCATION_ID = var.release_approval.allocation_id
      ENI_ID        = aws_instance.web.primary_network_interface_id
      NOT_BEFORE    = local.release
      TOPIC         = local.topic
    }
  }
  lifecycle {
    precondition {
      condition = (var.release_approval.instance_id == aws_instance.web.id &&
        var.release_approval.allocation_id == aws_eip.demo.id &&
        var.release_approval.demo_id == var.demo_id &&
      var.release_approval.started_at == var.started_at)
      error_message = "承認済みの実演、開始時刻、EC2、割り当てIDと一致しません。"
    }
  }
  depends_on = [aws_eip_association.demo, aws_iam_role_policy.release]
}

# Scheduler retries delivery. The function itself makes at most three attempts.
resource "aws_lambda_function_event_invoke_config" "release" {
  count                        = local.approved ? 1 : 0
  function_name                = aws_lambda_function.release[0].function_name
  maximum_retry_attempts       = 0
  maximum_event_age_in_seconds = 300
}
