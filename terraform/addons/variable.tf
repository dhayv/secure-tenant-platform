variable "aws_region" {
  description = "AWS region of the EKS cluster"
  type        = string
}

variable "project_name" {
  description = "Name used to identify project resources"
  type        = string
}

variable "cluster_name" {
  description = "Name of the EKS cluster created by terraform/environment (output cluster_name)"
  type        = string
}

variable "ecr_repository_name" {
  description = "ECR repository holding the signed application image (output ecr_repository_name)"
  type        = string
}

variable "gitops_repo_url" {
  description = "HTTPS URL of the Git repository Argo CD reads the platform from"
  type        = string

  validation {
    condition     = startswith(var.gitops_repo_url, "https://")
    error_message = "Use the HTTPS clone URL of the repository."
  }
}

variable "gitops_revision" {
  description = "Branch, tag or commit Argo CD tracks"
  type        = string
  default     = "main"
}

variable "argocd_chart_version" {
  description = "Pinned version of the argo-cd Helm chart"
  type        = string
  default     = "10.20.0"
}

variable "argocd_apps_chart_version" {
  description = "Pinned version of the argocd-apps Helm chart"
  type        = string
  default     = "2.0.10"
}
