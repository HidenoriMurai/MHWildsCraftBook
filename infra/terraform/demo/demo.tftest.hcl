mock_provider "aws" {
  override_during = plan
  mock_data "aws_ami" {
    defaults = { id = "ami-00000000000000000" }
  }
  mock_resource "aws_security_group" {
    defaults = { id = "sg-00000000000000000" }
  }
  mock_resource "aws_instance" {
    defaults = { id = "i-00000000000000000", primary_network_interface_id = "eni-00000000000000000" }
  }
  mock_resource "aws_lambda_function" {
    defaults = { arn = "arn:aws:lambda:ap-northeast-1:000000000000:function:mhw-abc123-return-ip" }
  }
  mock_resource "aws_eip" {
    defaults = { id = "eipalloc-00000000000000000" }
  }
}

variables {
  account_id = "000000000000"
  demo_id    = "abc123"
  started_at = "2026-12-16T20:00:00Z"
  ami_id     = "ami-00000000000000000"
  zones      = ["ap-northeast-1a", "ap-northeast-1c"]
}

override_resource {
  target          = aws_security_group.db
  override_during = plan
  values          = { id = "sg-11111111111111111" }
}

run "closed" {
  command = plan
  assert {
    condition = (
      length(aws_subnet.private) == 2 && !aws_db_instance.db.publicly_accessible &&
      aws_db_instance.db.storage_encrypted && aws_db_instance.db.deletion_protection &&
      aws_db_instance.db.manage_master_user_password && !aws_db_instance.db.multi_az &&
      aws_db_instance.db.engine_version == "9.7.4" && aws_db_instance.db.instance_class == "db.t3.micro" &&
      aws_instance.web.instance_type == "t4g.micro" &&
      aws_instance.web.root_block_device[0].encrypted && !aws_instance.web.root_block_device[0].delete_on_termination &&
      length(aws_vpc_security_group_ingress_rule.web) == 0 &&
      aws_vpc_security_group_ingress_rule.mysql.referenced_security_group_id == aws_security_group.web.id &&
      aws_vpc_security_group_ingress_rule.mysql.from_port == 3306 && length(aws_secretsmanager_secret.db) == 3
    )
    error_message = "Check privacy, storage and roles"
  }
  assert {
    condition = (
      !aws_subnet.web.map_public_ip_on_launch && !aws_instance.web.associate_public_ip_address &&
      aws_eip.demo.tags["OwnerInstance"] == aws_instance.web.id &&
      aws_eip_association.demo.instance_id == aws_instance.web.id &&
      aws_eip_association.demo.allocation_id == aws_eip.demo.id &&
      !aws_eip_association.demo.allow_reassociation
    )
    error_message = "起動時の自動IP割り当てを無効にし、今回の固定IPだけを対象のEC2に関連付けてください。"
  }
  assert {
    condition = (
      { for p in aws_db_parameter_group.db.parameter : p.name => [p.value, p.apply_method] } == {
        require_secure_transport = ["1", "pending-reboot"]
        character_set_server     = ["utf8mb4", "immediate"]
        collation_server         = ["utf8mb4_0900_bin", "immediate"]
      }
    )
    error_message = "TLS必須の値と適用方法をMySQL 9.7の既定に合わせ、文字セットと照合順序は即時適用を維持してください。"
  }
  assert {
    condition = (
      length(aws_lambda_function.release) == 0 && length(aws_scheduler_schedule.timer) == 3 &&
      aws_scheduler_schedule.timer["warning"].schedule_expression == "at(2026-12-17T01:30:00)" &&
      alltrue([for name in ["ec2", "rds"] : aws_scheduler_schedule.timer[name].schedule_expression == "at(2026-12-17T02:00:00)"]) &&
      jsondecode(aws_scheduler_schedule.timer["ec2"].target[0].input).InstanceIds[0] == aws_instance.web.id &&
      aws_scheduler_schedule.timer["rds"].target[0].arn == "arn:aws:scheduler:::aws-sdk:rds:stopDBInstance" &&
      jsondecode(aws_scheduler_schedule.timer["rds"].target[0].input) == { DbInstanceIdentifier = "mhw-abc123" } &&
      length(aws_cloudwatch_metric_alarm.failure) == 1 &&
      aws_cloudwatch_metric_alarm.failure["scheduler"].metric_name == "InvocationDroppedCount"
    )
    error_message = "Verify scoped timers before approval"
  }
}

run "no_public_without_approval" {
  command = plan
  variables {
    exposure = "https"
  }
  expect_failures = [terraform_data.run]
}

run "mismatched_id" {
  command = plan
  variables {
    release_approval = {
      instance_id = "i-00000000000000000", allocation_id = "eipalloc-11111111111111111"
      demo_id     = "abc123", started_at = "2026-12-16T20:00:00Z"
    }
  }
  expect_failures = [aws_lambda_function.release[0]]
}

run "approved_closed" {
  command = plan
  variables {
    exposure = "closed"
    release_approval = {
      instance_id = "i-00000000000000000", allocation_id = "eipalloc-00000000000000000"
      demo_id     = "abc123", started_at = "2026-12-16T20:00:00Z"
    }
  }
  assert {
    condition = (
      output.approval_candidates == var.release_approval &&
      length(aws_vpc_security_group_ingress_rule.web) == 0 &&
      !aws_db_instance.db.publicly_accessible &&
      aws_vpc_security_group_ingress_rule.mysql.referenced_security_group_id == aws_security_group.web.id &&
      aws_vpc_security_group_ingress_rule.mysql.from_port == 3306 &&
      aws_vpc_security_group_ingress_rule.mysql.to_port == 3306
    )
    error_message = "IP返却の承認後も外部受信を閉じ、DB接続元を今回のEC2に限定してください。"
  }
  assert {
    condition = (
      { for name, timer in aws_scheduler_schedule.timer : name => timer.schedule_expression } == {
        warning = "at(2026-12-17T01:30:00)"
        ec2     = "at(2026-12-17T02:00:00)"
        rds     = "at(2026-12-17T02:00:00)"
        release = "at(2026-12-17T02:05:00)"
      } &&
      alltrue([for t in aws_scheduler_schedule.timer :
        t.state == "ENABLED" && t.schedule_expression_timezone == "UTC" && t.flexible_time_window[0].mode == "OFF"
      ]) &&
      aws_scheduler_schedule.timer["warning"].target[0].arn == "arn:aws:sns:ap-northeast-1:000000000000:mhw-craftbook-notice" &&
      aws_scheduler_schedule.timer["ec2"].target[0].arn == "arn:aws:scheduler:::aws-sdk:ec2:stopInstances" &&
      aws_scheduler_schedule.timer["rds"].target[0].arn == "arn:aws:scheduler:::aws-sdk:rds:stopDBInstance" &&
      jsondecode(aws_scheduler_schedule.timer["ec2"].target[0].input).InstanceIds == [aws_instance.web.id] &&
      jsondecode(aws_scheduler_schedule.timer["rds"].target[0].input) == { DbInstanceIdentifier = aws_db_instance.db.identifier } &&
      aws_scheduler_schedule.timer["release"].target[0].arn == aws_lambda_function.release[0].arn &&
      aws_lambda_function.release[0].environment[0].variables["INSTANCE_ID"] == aws_instance.web.id &&
      aws_lambda_function.release[0].environment[0].variables["ALLOCATION_ID"] == aws_eip.demo.id
    )
    error_message = "予告・停止2件の時刻と対象を保ち、承認したIPの返却を停止の5分後に予約してください。"
  }
  assert {
    condition = (
      length(aws_cloudwatch_metric_alarm.failure) == 4 &&
      toset([for alarm in aws_cloudwatch_metric_alarm.failure : alarm.metric_name]) == toset([
        "InvocationDroppedCount", "Errors", "AsyncEventsDropped", "Throttles"
      ]) &&
      alltrue([for alarm in aws_cloudwatch_metric_alarm.failure :
        one(alarm.alarm_actions) == aws_scheduler_schedule.timer["warning"].target[0].arn
      ])
    )
    error_message = "予約の配信失敗と返却関数の異常を4つのアラームで予告と同じSNSに通知してください。"
  }
}

run "approved" {
  command = plan
  variables {
    exposure = "https"
    release_approval = {
      instance_id = "i-00000000000000000", allocation_id = "eipalloc-00000000000000000"
      demo_id     = "abc123", started_at = "2026-12-16T20:00:00Z"
    }
  }
  assert {
    condition = (
      length(aws_scheduler_schedule.timer) == 4 && length(aws_cloudwatch_metric_alarm.failure) == 4 &&
      aws_scheduler_schedule.timer["release"].schedule_expression == "at(2026-12-17T02:05:00)" &&
      alltrue([for t in aws_scheduler_schedule.timer : t.target[0].retry_policy[0].maximum_retry_attempts == 2 && t.schedule_expression_timezone == "UTC"]) &&
      aws_lambda_function_event_invoke_config.release[0].maximum_retry_attempts == 0 &&
      aws_lambda_function.release[0].environment[0].variables["ALLOCATION_ID"] == aws_eip.demo.id &&
      length(aws_vpc_security_group_ingress_rule.web) == 1 &&
      aws_vpc_security_group_ingress_rule.web[0].from_port == 443 && aws_vpc_security_group_ingress_rule.web[0].to_port == 443
    )
    error_message = "Verify release, retries and HTTPS"
  }
}

# Use apply-time mocks only when seeding state so computed fields stay stable.
mock_provider "aws" {
  alias = "readback"
}

run "fixed_ip_attached" {
  command   = apply
  state_key = "fixed_ip"
  providers = { aws = aws.readback }
  module {
    source = "./tests/fixed_ip"
  }
}

run "keep_fixed_ip_on_replan" {
  command   = plan
  state_key = "fixed_ip"
  plan_options {
    refresh = false
  }
  assert {
    condition     = aws_instance.web.associate_public_ip_address && !aws_subnet.web.map_public_ip_on_launch
    error_message = "固定IP関連付け後に読み戻した値を維持し、EC2の再作成を防いでください。"
  }
}
