# A mock EC2 read after attaching the separately managed Elastic IP.
resource "aws_instance" "web" {
  ami                         = "ami-00000000000000000"
  instance_type               = "t4g.micro"
  associate_public_ip_address = true
}
