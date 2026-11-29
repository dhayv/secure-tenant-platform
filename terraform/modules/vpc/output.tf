output "vpc_id" {
  description = "The ID of the VPC"
  value       = try(module.this.vpc_id, null)
}

output "private_subnets" {
  description = "List of IDs of private subnets"
  value       = module.this.private_subnets
}

output "public_subnets" {
  description = "List of IDs of public subnets"
  value       = module.this.public_subnets
}
