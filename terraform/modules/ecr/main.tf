# https://github.com/terraform-aws-modules/terraform-aws-ecr/blob/master/examples/complete/main.tf
module "this" {
  source  = "terraform-aws-modules/ecr/aws"
  version = "3.2.0"

  repository_name                 = var.ecr_name
  repository_image_tag_mutability = "IMMUTABLE"
  repository_image_scan_on_push   = true
  repository_force_delete         = var.force_delete
  # Registry Scanning Configuration
  manage_registry_scanning_configuration = true
  repository_encryption_type             = "AES256"
  # Enhanced scanning is registry-wide and is run by Amazon Inspector. The rule
  # limits it to this repository; other repositories in the account are not scanned.
  registry_scan_type = var.enhanced_scanning ? "ENHANCED" : "BASIC"
  registry_scan_rules = var.enhanced_scanning ? [{
    scan_frequency = "CONTINUOUS_SCAN"
    filter         = [{ filter = var.ecr_name, filter_type = "WILDCARD" }]
  }] : null

  repository_lifecycle_policy = jsonencode({
    rules = [
      {
        rulePriority = 1
        description  = "Keep the last 30 tagged images"
        selection = {
          tagStatus      = "tagged"
          tagPatternList = ["*"]
          countType      = "imageCountMoreThan"
          countNumber    = 30
        }
        action = {
          type = "expire"
        }
      },
      {
        rulePriority = 2
        description  = "Remove untagged images after seven days"
        selection = {
          tagStatus   = "untagged"
          countType   = "sinceImagePushed"
          countUnit   = "days"
          countNumber = 7
        }
        action = {
          type = "expire"
        }
      }
    ]
  })


  tags = var.tags
}
