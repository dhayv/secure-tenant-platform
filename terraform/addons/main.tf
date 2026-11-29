# Installs Argo CD and its root application. Argo CD manages downstream workloads.
# Terraform needs cluster access for later changes or destruction of these releases.

locals {
  argo_helm_repo = "https://argoproj.github.io/argo-helm"
  kyverno_repo   = "https://kyverno.github.io/kyverno/"
}

resource "helm_release" "argocd" {
  name             = "argocd"
  namespace        = "argocd"
  create_namespace = true

  repository = local.argo_helm_repo
  chart      = "argo-cd"
  version    = var.argocd_chart_version

  timeout = 600

  values = [yamlencode({
    # No public exposure: the UI and API stay ClusterIP and are reached with
    # `kubectl port-forward` by someone already allowed on the EKS endpoint.
    server = {
      service = { type = "ClusterIP" }
    }
    # Not used in this POC; fewer pods and less attack surface.
    dex           = { enabled = false }
    notifications = { enabled = false }
  })]
}

resource "helm_release" "root" {
  name      = "platform-root"
  namespace = helm_release.argocd.namespace

  repository = local.argo_helm_repo
  chart      = "argocd-apps"
  version    = var.argocd_apps_chart_version

  values = [yamlencode({
    projects = {
      # Platform components may create cluster-scoped objects (CRDs,
      # namespaces, admission policies). Tenants get a much narrower project,
      # defined in Git under gitops/platform.
      platform = {
        namespace   = "argocd"
        description = "Cluster add-ons and policies managed by the platform team"
        sourceRepos = [var.gitops_repo_url, local.kyverno_repo]
        destinations = [{
          server    = "https://kubernetes.default.svc"
          namespace = "*"
        }]
        clusterResourceWhitelist = [{ group = "*", kind = "*" }]
      }
    }

    applications = {
      platform = {
        namespace  = "argocd"
        project    = "platform"
        finalizers = ["resources-finalizer.argocd.argoproj.io"]
        source = {
          repoURL        = var.gitops_repo_url
          targetRevision = var.gitops_revision
          path           = "gitops/platform"
        }
        destination = {
          server    = "https://kubernetes.default.svc"
          namespace = "argocd"
        }
        syncPolicy = {
          automated = {
            prune    = true
            selfHeal = true
          }
        }
      }
    }
  })]
}

# Kyverno must read image signatures from the private ECR repository to verify
# them. EKS Pod Identity gives its admission controller a read-only role scoped
# to that one repository; no registry password is stored in the cluster.
data "aws_ecr_repository" "app" {
  name = var.ecr_repository_name
}

data "aws_iam_policy_document" "pod_identity_trust" {
  statement {
    actions = ["sts:AssumeRole", "sts:TagSession"]

    principals {
      type        = "Service"
      identifiers = ["pods.eks.amazonaws.com"]
    }
  }
}

data "aws_iam_policy_document" "kyverno_ecr_read" {
  statement {
    sid       = "EcrLogin"
    actions   = ["ecr:GetAuthorizationToken"]
    resources = ["*"] # this action does not support resource scoping
  }

  statement {
    sid = "ReadSignaturesFromOneRepository"
    actions = [
      "ecr:BatchCheckLayerAvailability",
      "ecr:BatchGetImage",
      "ecr:DescribeImages",
      "ecr:GetDownloadUrlForLayer",
    ]
    resources = [data.aws_ecr_repository.app.arn]
  }
}

resource "aws_iam_role" "kyverno" {
  name               = "${var.cluster_name}-kyverno-ecr-read"
  assume_role_policy = data.aws_iam_policy_document.pod_identity_trust.json
}

resource "aws_iam_role_policy" "kyverno" {
  name   = "read-image-signatures"
  role   = aws_iam_role.kyverno.id
  policy = data.aws_iam_policy_document.kyverno_ecr_read.json
}

resource "aws_eks_pod_identity_association" "kyverno" {
  cluster_name    = var.cluster_name
  namespace       = "kyverno"
  service_account = "kyverno-admission-controller"
  role_arn        = aws_iam_role.kyverno.arn
}
