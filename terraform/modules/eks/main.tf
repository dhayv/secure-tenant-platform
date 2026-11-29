# https://github.com/terraform-aws-modules/terraform-aws-eks/tree/master
module "this" {
  source  = "terraform-aws-modules/eks/aws"
  version = "21.25.0"

  # Review version support and add-on compatibility before upgrades.
  name               = var.eks_name
  kubernetes_version = "1.37"

  addons = {
    coredns = {}
    eks-pod-identity-agent = {
      before_compute = true
    }
    kube-proxy = {}
    vpc-cni = {
      before_compute = true
      configuration_values = jsonencode({
        enableNetworkPolicy = "true"
      })
    }

    aws-ebs-csi-driver = {
      pod_identity_association = [{
        role_arn        = aws_iam_role.ebs_csi.arn
        service_account = "ebs-csi-controller-sa"
      }]
    }
  }


  endpoint_private_access = true

  endpoint_public_access = true

  endpoint_public_access_cidrs = var.endpoint_public_access_cidrs

  authentication_mode = "API"

  enable_cluster_creator_admin_permissions = false

  access_entries = var.access_entries

  vpc_id                   = var.vpc_id
  subnet_ids               = var.subnet_ids
  control_plane_subnet_ids = var.control_plane_subnet_ids

  # https://docs.aws.amazon.com/eks/latest/userguide/control-plane-logs.html
  enabled_log_types = [
    "api",
    "audit",
    "authenticator",
    "controllerManager",
    "scheduler"
  ]

  eks_managed_node_groups = {
    example = {
      ami_type       = "AL2023_x86_64_STANDARD"
      instance_types = ["t3.medium"]
      capacity_type  = "ON_DEMAND"

      min_size     = 2
      max_size     = 5
      desired_size = 2
    }
  }



  tags = var.tags
}
