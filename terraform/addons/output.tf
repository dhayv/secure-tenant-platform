output "argocd_namespace" {
  description = "Namespace Argo CD runs in"
  value       = helm_release.argocd.namespace
}

output "argocd_port_forward" {
  description = "Command to reach the Argo CD UI without exposing it"
  value       = "kubectl -n argocd port-forward svc/argocd-server 8080:443"
}
