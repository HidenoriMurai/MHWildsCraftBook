resource "aws_vpc" "demo" {
  cidr_block           = "10.81.0.0/16"
  enable_dns_hostnames = true
  enable_dns_support   = true
  depends_on           = [terraform_data.run]
}

resource "aws_subnet" "web" {
  vpc_id                  = aws_vpc.demo.id
  cidr_block              = "10.81.0.0/24"
  availability_zone       = var.zones[0]
  map_public_ip_on_launch = false
}

resource "aws_subnet" "private" {
  count                   = 2
  vpc_id                  = aws_vpc.demo.id
  cidr_block              = cidrsubnet(aws_vpc.demo.cidr_block, 8, count.index + 1)
  availability_zone       = var.zones[count.index]
  map_public_ip_on_launch = false
}

resource "aws_internet_gateway" "demo" {
  vpc_id = aws_vpc.demo.id
}

resource "aws_route_table" "web" {
  vpc_id = aws_vpc.demo.id
  route {
    cidr_block = "0.0.0.0/0"
    gateway_id = aws_internet_gateway.demo.id
  }
}

resource "aws_route_table_association" "web" {
  subnet_id      = aws_subnet.web.id
  route_table_id = aws_route_table.web.id
}

resource "aws_security_group" "web" {
  vpc_id = aws_vpc.demo.id
  name   = "${local.stack}-web"
}

resource "aws_security_group" "db" {
  vpc_id = aws_vpc.demo.id
  name   = "${local.stack}-database"
}

resource "aws_vpc_security_group_ingress_rule" "web" {
  count             = var.exposure == "closed" ? 0 : 1
  security_group_id = aws_security_group.web.id
  cidr_ipv4         = "0.0.0.0/0"
  ip_protocol       = "tcp"
  from_port         = var.exposure == "https" ? 443 : 80
  to_port           = var.exposure == "https" ? 443 : 80
  depends_on        = [aws_scheduler_schedule.timer, aws_cloudwatch_metric_alarm.failure]
}

resource "aws_vpc_security_group_egress_rule" "https" {
  security_group_id = aws_security_group.web.id
  cidr_ipv4         = "0.0.0.0/0"
  ip_protocol       = "tcp"
  from_port         = 443
  to_port           = 443
}

resource "aws_vpc_security_group_egress_rule" "mysql" {
  security_group_id            = aws_security_group.web.id
  referenced_security_group_id = aws_security_group.db.id
  ip_protocol                  = "tcp"
  from_port                    = 3306
  to_port                      = 3306
}

resource "aws_vpc_security_group_ingress_rule" "mysql" {
  security_group_id            = aws_security_group.db.id
  referenced_security_group_id = aws_security_group.web.id
  ip_protocol                  = "tcp"
  from_port                    = 3306
  to_port                      = 3306
}
