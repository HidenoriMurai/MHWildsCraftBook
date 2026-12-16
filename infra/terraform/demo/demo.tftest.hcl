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
      aws_instance.web.instance_type == "t4g.micro" && !aws_instance.web.associate_public_ip_address &&
      aws_instance.web.root_block_device[0].encrypted && !aws_instance.web.root_block_device[0].delete_on_termination &&
      length(aws_vpc_security_group_ingress_rule.web) == 0 &&
      aws_vpc_security_group_ingress_rule.mysql.referenced_security_group_id == aws_security_group.web.id &&
      aws_vpc_security_group_ingress_rule.mysql.from_port == 3306 && length(aws_secretsmanager_secret.db) == 3
    )
    error_message = "Check privacy, storage and roles"
  }
  assert {
    condition = (
      length(aws_lambda_function.release) == 0 && length(aws_scheduler_schedule.timer) == 3 &&
      aws_scheduler_schedule.timer["warning"].schedule_expression == "at(2026-12-17T01:30:00)" &&
      alltrue([for name in ["ec2", "rds"] : aws_scheduler_schedule.timer[name].schedule_expression == "at(2026-12-17T02:00:00)"]) &&
      jsondecode(aws_scheduler_schedule.timer["ec2"].target[0].input).InstanceIds[0] == aws_instance.web.id &&
      jsondecode(aws_scheduler_schedule.timer["rds"].target[0].input).DBInstanceIdentifier == "mhw-abc123" &&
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
