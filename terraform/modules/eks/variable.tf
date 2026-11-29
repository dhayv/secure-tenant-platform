variable "tags" {
  description = "Tags applied to the EKS cluster"
  type        = map(string)
  default     = {}

}

variable "vpc_id" {
  description = "Vpc id applied to the EKS cluster"
  type        = string
}

variable "eks_name" {
  description = "Name of eks"
  type        = string
}

variable "subnet_ids" {
  description = "Subnet ids to the EKS cluster"
  type        = list(string)
}

variable "control_plane_subnet_ids" {
  description = "Control plane subnet ids to the EKS cluster"
  type        = list(string)
}

variable "access_entries" {
  description = "IAM principals granted access to the EKS cluster"
  type        = any
  default     = {}
}

variable "endpoint_public_access_cidrs" {
  description = "Trusted public egress CIDRs allowed to reach the EKS API endpoint"
  type        = list(string)
  sensitive   = true
}