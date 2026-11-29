variable "tags" {
  description = "Tags applied to the VPC"
  type        = map(string)
  default     = {}
}

variable "name" {
  description = "Name of the VPC"
  type        = string
}

variable "cidr" {
  description = "CIDR block assigned to vpc"
  type        = string
}

variable "azs" {
  description = "Availability zones assigned to the VPC"
  type        = list(string)
}

variable "private_subnets" {
  description = "CIDR blocks for the private subnets"
  type        = list(string)
}

variable "public_subnets" {
  description = "CIDR blocks for the public subnets"
  type        = list(string)
}
