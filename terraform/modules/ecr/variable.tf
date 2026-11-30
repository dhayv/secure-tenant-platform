variable "ecr_name" {
  description = "Name assigned to the ECR repository"
  type        = string
}

variable "tags" {
  description = "Tags applied to ECR resources"
  type        = map(string)
  default     = {}
}

variable "force_delete" {
  description = "Delete the repository even if it still holds images. Only for throwaway environments."
  type        = bool
  default     = false
}

variable "enhanced_scanning" {
  description = "Use ECR enhanced scanning (operated by Amazon Inspector, billed per image) for this repository instead of basic scan on push."
  type        = bool
  default     = false
}
