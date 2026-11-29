module "state_bucket" {
  source  = "terraform-aws-modules/s3-bucket/aws"
  version = "5.15.4"

  bucket = "aws-eks-ops-foundation-82526-tfstate"

  control_object_ownership = true
  object_ownership         = "ObjectWriter"



  versioning = {
    enabled = true
  }


  server_side_encryption_configuration = {
    rule = {
      apply_server_side_encryption_by_default = {
        sse_algorithm = "AES256"
      }
    }
  }

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true

  tags = {
    Environment = "dev"
    ManagedBy   = "Terraform"
    Owner       = "dhayv"
    Purpose     = "Platform engineering POC"
  }
}
