output "cluster_name" {
  description = "The name of the EKS cluster"
  value       = module.this.cluster_name
}

output "cluster_status" {
  description = "Status of the EKS cluster. One of `CREATING`, `ACTIVE`, `DELETING`, `FAILED`"
  value       = module.this.cluster_status
}
