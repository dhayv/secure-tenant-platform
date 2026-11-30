variable "aws_region" {
  description = "AWS region for the EKS infrastructure"
  type        = string
}

variable "project_name" {
  description = "Name used to identify project resources"
  type        = string
}

variable "environment" {
  description = "Deployment environment"
  type        = string
  validation {
    condition     = contains(["dev", "test", "staging", "prod"], var.environment)
    error_message = "Environment must be dev, test, staging, or prod."
  }
}


variable "owner" {
  description = "Responsible for infrastructure"
  type        = string
}

variable "cluster_admin_role_arn" {
  description = "Iam role granted administrator access to the EKS cluster"
  type        = string

  validation {
    condition     = startswith(var.cluster_admin_role_arn, "arn:aws:iam::")
    error_message = "The cluster administrator must be an IAM role or user ARN."
  }
}

variable "endpoint_public_access_cidrs" {
  description = "Trusted public egress CIDRs allowed to reach the EKS API endpoint"
  type        = list(string)
  sensitive   = true
}

variable "github_oidc_subjects" {
  description = <<-EOT
    Exact GitHub OIDC `sub` claims allowed to assume the release role.
    The release workflow runs in the `production` environment, so the claim is
    `repo:<owner>/<repo>:environment:production`. Repositories created after
    15 July 2026 use immutable IDs: `repo:<owner>@<owner_id>/<repo>@<repo_id>:environment:production`.
  EOT
  type        = list(string)

  validation {
    condition     = length(var.github_oidc_subjects) > 0 && alltrue([for s in var.github_oidc_subjects : startswith(s, "repo:") && !strcontains(s, "*")])
    error_message = "Each subject must start with \"repo:\" and contain no wildcards."
  }
}

variable "ecr_force_delete" {
  description = "Let terraform destroy remove the ECR repository while it still holds images. Keep false outside throwaway environments."
  type        = bool
  default     = false
}

variable "ecr_enhanced_scanning" {
  description = "Turn on ECR enhanced scanning for the platform repository. This enables Amazon Inspector for ECR in the account and changes the registry-wide scan type."
  type        = bool
  default     = false
}
