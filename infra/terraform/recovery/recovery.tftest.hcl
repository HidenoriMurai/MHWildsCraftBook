mock_provider "aws" {
  override_during = plan
  mock_data "aws_db_instance" {
    defaults = {
      db_instance_arn         = "arn:aws:rds:ap-northeast-1:000000000000:db:mhw-abc123"
      resource_id             = "db-ABCDEFGHIJKLMNOPQRSTUVWXYZ"
      engine                  = "mysql"
      engine_version          = "9.7.4"
      db_instance_class       = "db.t3.micro"
      availability_zone       = "ap-northeast-1a"
      allocated_storage       = 20
      storage_encrypted       = true
      publicly_accessible     = false
      db_subnet_group         = "mhw-abc123"
      db_parameter_groups     = ["mhw-abc123"]
      vpc_security_groups     = ["sg-11111111111111111"]
      backup_retention_period = 1
    }
  }
}

variables {
  account_id   = "000000000000"
  demo_id      = "abc123"
  started_at   = "2026-12-16T20:00:00Z"
  restore_time = "2026-12-16T21:02:03Z"
}

run "private_copy" {
  command = plan
  assert {
    condition = (
      !aws_db_instance.drill.publicly_accessible && aws_db_instance.drill.storage_encrypted &&
      aws_db_instance.drill.deletion_protection && aws_db_instance.drill.manage_master_user_password &&
      aws_db_instance.drill.db_subnet_group_name == "mhw-abc123" && aws_db_instance.drill.parameter_group_name == "mhw-abc123" &&
      one(aws_db_instance.drill.vpc_security_group_ids) == "sg-11111111111111111" &&
      aws_db_instance.drill.restore_to_point_in_time[0].source_dbi_resource_id == "db-ABCDEFGHIJKLMNOPQRSTUVWXYZ" &&
      aws_db_instance.drill.restore_to_point_in_time[0].restore_time == var.restore_time
    )
    error_message = "復元時点、非公開設定、認証管理に不一致があります。"
  }
  assert {
    condition = (
      aws_db_instance.drill.identifier != "mhw-abc123" &&
      aws_scheduler_schedule.stop.schedule_expression == "at(2026-12-17T02:00:00)" &&
      aws_scheduler_schedule.stop.state == "ENABLED" && aws_scheduler_schedule.stop.group_name == "mhw-abc123" &&
      aws_scheduler_schedule.stop.schedule_expression_timezone == "UTC" && aws_scheduler_schedule.stop.flexible_time_window[0].mode == "OFF" &&
      aws_scheduler_schedule.stop.target[0].arn == "arn:aws:scheduler:::aws-sdk:rds:stopDBInstance" &&
      jsondecode(aws_scheduler_schedule.stop.target[0].input) == { DbInstanceIdentifier = aws_db_instance.drill.identifier } &&
      jsondecode(aws_iam_role_policy.stop.policy).Statement == [{
        Effect   = "Allow"
        Action   = "rds:StopDBInstance"
        Resource = "arn:aws:rds:ap-northeast-1:000000000000:db:${aws_db_instance.drill.identifier}"
      }]
    )
    error_message = "停止対象または権限が訓練用のDBに限定されていません。"
  }
}

run "outside_window" {
  command = plan
  variables {
    restore_time = "2026-12-17T02:00:00Z"
  }
  expect_failures = [aws_db_instance.drill]
}

run "untrusted_source" {
  command = plan
  override_data {
    target = data.aws_db_instance.source
    values = { publicly_accessible = true }
  }
  expect_failures = [aws_db_instance.drill]
}
