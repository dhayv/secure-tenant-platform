locals {
  name_prefix = "${var.project_name}-${var.environment}"

  tags = {
    Project     = var.project_name
    Environment = var.environment
    ManagedBy   = "Terraform"
    Owner       = var.owner
    Repository  = "aws-eks-devsecops"
    Purpose     = "Dev Sec Ops POC"
  }
}


module "vpc" {
  source = "../modules/vpc"

  name = "${local.name_prefix}-vpc"
  cidr = "10.0.0.0/16"

  azs             = ["us-east-1a", "us-east-1b"]
  private_subnets = ["10.0.1.0/24", "10.0.2.0/24"]
  public_subnets  = ["10.0.101.0/24", "10.0.102.0/24"]

  tags = local.tags

}


module "eks" {
  source   = "../modules/eks"
  eks_name = local.name_prefix
  vpc_id   = module.vpc.vpc_id

  control_plane_subnet_ids = module.vpc.private_subnets
  subnet_ids               = module.vpc.private_subnets

  endpoint_public_access_cidrs = var.endpoint_public_access_cidrs

  access_entries = {
    # One access entry with an associated policy
    example = {
      principal_arn = var.cluster_admin_role_arn

      policy_associations = {
        example = {
          policy_arn = "arn:aws:eks::aws:cluster-access-policy/AmazonEKSClusterAdminPolicy"
          access_scope = {
            type = "cluster"
          }
        }
      }
    }
  }
  tags = local.tags
}

module "ecr" {
  source = "../modules/ecr"

  ecr_name          = "${local.name_prefix}-ecr"
  force_delete      = var.ecr_force_delete
  enhanced_scanning = var.ecr_enhanced_scanning

  tags = local.tags
}
