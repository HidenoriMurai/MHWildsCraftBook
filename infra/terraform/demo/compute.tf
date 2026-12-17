data "aws_ami" "ubuntu" {
  owners = ["099720109477"]
  filter {
    name   = "image-id"
    values = [var.ami_id]
  }
  filter {
    name   = "architecture"
    values = ["arm64"]
  }
  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd-gp3/ubuntu-*-26.04-arm64-server-*"]
  }
}

resource "aws_instance" "web" {
  ami                         = data.aws_ami.ubuntu.id
  instance_type               = "t4g.micro"
  subnet_id                   = aws_subnet.web.id
  associate_public_ip_address = false
  vpc_security_group_ids      = [aws_security_group.web.id]
  iam_instance_profile        = aws_iam_instance_profile.web.name
  volume_tags                 = { Stack = local.stack, Project = "mhw-craftbook" }
  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
  }
  credit_specification {
    cpu_credits = "standard"
  }
  root_block_device {
    encrypted             = true
    volume_type           = "gp3"
    volume_size           = 20
    delete_on_termination = false
  }

  lifecycle {
    # EC2 reports a public IP after the separately managed EIP is attached.
    # Keep auto-assignment off at launch without replacing the instance on refresh.
    ignore_changes = [associate_public_ip_address]
  }
}

resource "aws_eip" "demo" {
  domain     = "vpc"
  tags       = { OwnerInstance = aws_instance.web.id }
  depends_on = [aws_internet_gateway.demo]
}

resource "aws_eip_association" "demo" {
  instance_id         = aws_instance.web.id
  allocation_id       = aws_eip.demo.id
  allow_reassociation = false
}

resource "aws_db_subnet_group" "db" {
  name       = local.stack
  subnet_ids = aws_subnet.private[*].id
}

resource "aws_db_parameter_group" "db" {
  name   = local.stack
  family = "mysql9.7"
  # MySQL 9.7 returns pending-reboot for the already enabled engine default.
  parameter {
    name         = "require_secure_transport"
    value        = "1"
    apply_method = "pending-reboot"
  }
  dynamic "parameter" {
    for_each = { character_set_server = "utf8mb4", collation_server = "utf8mb4_0900_bin" }
    content {
      name         = parameter.key
      value        = parameter.value
      apply_method = "immediate"
    }
  }
}

resource "aws_db_instance" "db" {
  identifier                  = local.stack
  engine                      = "mysql"
  engine_version              = "9.7.4"
  auto_minor_version_upgrade  = false
  instance_class              = "db.t3.micro"
  multi_az                    = false
  availability_zone           = var.zones[0]
  publicly_accessible         = false
  db_subnet_group_name        = aws_db_subnet_group.db.name
  parameter_group_name        = aws_db_parameter_group.db.name
  vpc_security_group_ids      = [aws_security_group.db.id]
  storage_type                = "gp3"
  allocated_storage           = 20
  storage_encrypted           = true
  db_name                     = "mhw_demo"
  username                    = "mhwadmin"
  manage_master_user_password = true
  backup_retention_period     = 1
  deletion_protection         = true
  skip_final_snapshot         = false
  final_snapshot_identifier   = "${local.stack}-final"
  copy_tags_to_snapshot       = true
}

resource "aws_secretsmanager_secret" "db" {
  for_each                = toset(["api", "migrate", "account"])
  name                    = "${local.stack}/${each.key}"
  recovery_window_in_days = 7
}

resource "aws_s3_bucket" "bundle" {
  bucket_prefix = "${local.stack}-bundle-"
  force_destroy = false
}

resource "aws_s3_bucket_public_access_block" "bundle" {
  bucket                  = aws_s3_bucket.bundle.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "bundle" {
  bucket = aws_s3_bucket.bundle.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_iam_role" "web" {
  name = "${local.stack}-web"
  assume_role_policy = jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Principal = { Service = "ec2.amazonaws.com" }, Action = "sts:AssumeRole" }]
  })
}

resource "aws_iam_role_policy_attachment" "session" {
  role       = aws_iam_role.web.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

resource "aws_iam_role_policy" "web" {
  role = aws_iam_role.web.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      { Effect = "Allow", Action = "s3:GetObject", Resource = "${aws_s3_bucket.bundle.arn}/release/*" },
      { Effect = "Allow", Action = "secretsmanager:GetSecretValue", Resource = aws_secretsmanager_secret.db["api"].arn }
    ]
  })
}

resource "aws_iam_instance_profile" "web" {
  name = local.stack
  role = aws_iam_role.web.name
}
