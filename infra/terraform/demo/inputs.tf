variable "demo_id" {
  type = string
  validation {
    condition     = can(regex("^[a-z0-9]{6,20}$", var.demo_id))
    error_message = "実演ごとに未使用の英小文字と数字6〜20文字を指定してください。"
  }
}

variable "started_at" {
  type        = string
  description = "Fixed construction start, UTC minute. Never recompute on a second plan."
  validation {
    condition     = can(formatdate("YYYY", var.started_at)) && can(regex("^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:00Z$", var.started_at))
    error_message = "開始時刻はUTCの分単位、秒00のRFC3339で固定してください。"
  }
}

variable "ami_id" {
  type = string
  validation {
    condition     = can(regex("^ami-[0-9a-f]{17}$", var.ami_id))
    error_message = "確認した公式AMIを固定してください。"
  }
}

variable "zones" {
  type = list(string)
  validation {
    condition     = length(distinct(var.zones)) == 2 && length(var.zones) == 2 && alltrue([for zone in var.zones : can(regex("^ap-northeast-1[a-z]$", zone))])
    error_message = "東京の異なる2つのAZを指定してください。"
  }
}

variable "release_approval" {
  type = object({
    instance_id   = string
    allocation_id = string
    demo_id       = string
    started_at    = string
  })
  default = null
}

variable "exposure" {
  type    = string
  default = "closed"
  validation {
    condition     = contains(["closed", "challenge", "https"], var.exposure)
    error_message = "閉鎖、証明書取得、HTTPSのいずれかを選択してください。"
  }
}

locals {
  stack    = "mhw-${var.demo_id}"
  topic    = "arn:aws:sns:ap-northeast-1:${var.account_id}:mhw-craftbook-notice"
  approved = var.release_approval != null
  deadline = timeadd(var.started_at, "6h")
  release  = timeadd(var.started_at, "365m")
}

# Reject reuse of a state with a different start time or demo ID, even before approval.
resource "terraform_data" "run" {
  input = { demo_id = var.demo_id, started_at = var.started_at }
  lifecycle {
    ignore_changes = [input]
    postcondition {
      condition     = self.input.demo_id == var.demo_id && self.input.started_at == var.started_at
      error_message = "実演IDまたは開始時刻が保存した値と一致しません。"
    }
    precondition {
      condition     = var.exposure == "closed" || local.approved
      error_message = "自動解放の承認前は公開できません。"
    }
  }
}

output "approval_candidates" {
  sensitive = true
  value = {
    instance_id   = aws_instance.web.id
    allocation_id = aws_eip.demo.id
    demo_id       = var.demo_id
    started_at    = var.started_at
  }
}

output "deadline_utc" {
  value = local.deadline
}
