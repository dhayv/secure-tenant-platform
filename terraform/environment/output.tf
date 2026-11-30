output "cluster_name" {
  description = "The name of the EKS cluster"
  value       = module.eks.cluster_name
}

output "cluster_status" {
  description = "Status of the EKS cluster. One of `CREATING`, `ACTIVE`, `DELETING`, `FAILED`"
  value       = module.eks.cluster_status
}

output "vpc_id" {
  description = "The ID of the VPC"
  value       = try(module.vpc.vpc_id, null)
}

output "private_subnets" {
  description = "List of IDs of private subnets"
  value       = module.vpc.private_subnets
}

output "public_subnets" {
  description = "List of IDs of public subnets"
  value       = module.vpc.public_subnets
}

output "ecr_repository_url" {
  description = "URL of the platform ECR repository"
  value       = module.ecr.repository_url
}

output "github_release_role_arn" {
  description = "Role ARN to set as the AWS_ROLE_ARN variable in the GitHub production environment"
  value       = aws_iam_role.github_release.arn
}

output "ecr_repository_name" {
  description = "Repository name to set as the ECR_REPO variable in GitHub"
  value       = module.ecr.repository_name
}

output "aws_region" {
  description = "AWS region for release configuration"
  value       = var.aws_region
}
