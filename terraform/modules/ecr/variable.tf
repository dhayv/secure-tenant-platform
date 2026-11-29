variable "ecr_name" {
  description = "Name assigned to the ECR repository"
  type        = string
}

variable "tags" {
  description = "Tags applied to ECR resources"
  type        = map(string)
  default     = {}
}
