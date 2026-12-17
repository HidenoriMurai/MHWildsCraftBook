# One temporary point-in-time restore. Use a dedicated S3 key, never the demo state.
variable "demo_id" {
  type = string
  validation {
    condition     = can(regex("^[a-z0-9]{6,20}$", var.demo_id))
    error_message = "実演IDを確認してください。"
  }
}

variable "started_at" {
  type = string
  validation {
    condition     = can(formatdate("YYYY", var.started_at)) && can(regex(":00Z$", var.started_at))
    error_message = "元の実演開始時刻をUTCの分境界で指定してください。"
  }
}

variable "restore_time" {
  type = string
  validation {
    condition     = can(formatdate("YYYY", var.restore_time)) && endswith(var.restore_time, "Z")
    error_message = "照合した復元時刻をUTCで指定してください。"
  }
}

locals {
  source   = "mhw-${var.demo_id}"
  stack    = "mhw-r${substr(sha256(var.demo_id), 0, 16)}"
  deadline = timeadd(var.started_at, "6h")
  prefix   = "arn:aws:rds:ap-northeast-1:${var.account_id}:db:"
}

data "aws_db_instance" "source" {
  db_instance_identifier = local.source
}

resource "aws_iam_role" "stop" {
  name = "${local.stack}-drill-stop"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow", Principal = { Service = "scheduler.amazonaws.com" }, Action = "sts:AssumeRole"
      Condition = { StringEquals = {
        "aws:SourceAccount" = var.account_id
        "aws:SourceArn"     = "arn:aws:scheduler:ap-northeast-1:${var.account_id}:schedule-group/${local.source}"
      } }
    }]
  })
}

resource "aws_iam_role_policy" "stop" {
  role = aws_iam_role.stop.id
  name = "stop-drill-db"
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow", Action = "rds:StopDBInstance", Resource = "${local.prefix}${local.stack}"
    }]
  })
}

# Build the deadline first. The demo group's existing delivery alarm also covers this target.
resource "aws_scheduler_schedule" "stop" {
  name                         = "${local.stack}-drill-stop"
  group_name                   = local.source
  schedule_expression          = "at(${formatdate("YYYY-MM-DD'T'hh:mm:ss", local.deadline)})"
  schedule_expression_timezone = "UTC"
  state                        = "ENABLED"
  flexible_time_window {
    mode = "OFF"
  }
  target {
    arn      = "arn:aws:scheduler:::aws-sdk:rds:stopDBInstance"
    role_arn = aws_iam_role.stop.arn
    input    = jsonencode({ DbInstanceIdentifier = local.stack })
    retry_policy {
      maximum_event_age_in_seconds = 300
      maximum_retry_attempts       = 2
    }
  }
  depends_on = [aws_iam_role_policy.stop]
}

resource "aws_db_instance" "drill" {
  identifier                  = local.stack
  instance_class              = "db.t3.micro"
  auto_minor_version_upgrade  = false
  multi_az                    = false
  publicly_accessible         = false
  availability_zone           = data.aws_db_instance.source.availability_zone
  db_subnet_group_name        = local.source
  parameter_group_name        = local.source
  vpc_security_group_ids      = data.aws_db_instance.source.vpc_security_groups
  storage_encrypted           = true
  storage_type                = "gp3"
  allocated_storage           = 20
  manage_master_user_password = true
  backup_retention_period     = 1
  deletion_protection         = true
  skip_final_snapshot         = true
  delete_automated_backups    = true
  tags                        = { Purpose = "recovery-drill" }

  restore_to_point_in_time {
    source_dbi_resource_id = data.aws_db_instance.source.resource_id
    restore_time           = var.restore_time
  }

  lifecycle {
    precondition {
      condition = (
        local.stack != local.source && data.aws_db_instance.source.db_instance_arn == "${local.prefix}${local.source}" &&
        data.aws_db_instance.source.engine == "mysql" && data.aws_db_instance.source.engine_version == "9.7.4" &&
        data.aws_db_instance.source.db_instance_class == "db.t3.micro" && data.aws_db_instance.source.allocated_storage == 20 &&
        data.aws_db_instance.source.storage_encrypted && !data.aws_db_instance.source.publicly_accessible &&
        data.aws_db_instance.source.db_subnet_group == local.source && length(data.aws_db_instance.source.vpc_security_groups) == 1 &&
        contains(data.aws_db_instance.source.db_parameter_groups, local.source) && data.aws_db_instance.source.backup_retention_period > 0
      )
      error_message = "元の実演DB、暗号化、接続制限、バックアップ設定を確認してください。"
    }
    precondition {
      condition     = timecmp(var.restore_time, var.started_at) > 0 && timecmp(var.restore_time, local.deadline) < 0
      error_message = "復元時点は実演期間の内側に限定してください。"
    }
  }
  depends_on = [aws_scheduler_schedule.stop]
}
