# Secure tenant platform

A DevSecOps lab for a tenant-scoped FastAPI service on Amazon EKS. Terraform provisions the infrastructure, GitHub Actions builds and signs images, and Argo CD deploys Helm charts. Admission policies check image sources and signatures.

The application uses in-memory documents and static tenant API keys. A synthetic
ticket classifier exercises data screening, evaluation, signed model publishing
and authenticated inference. See [the model lane](model/README.md) for its limits.
Air-gapped packaging is not implemented.

## Repository layout

| Path | Purpose |
| --- | --- |
| `app/` | API, container image, and tenant authorization tests |
| `helm/fastapi/` | Workload, Service, Secret reference, network rules, and optional tenant namespace/quota |
| `policies/` | Registry allowlist and image-signature admission policies |
| `gitops/platform/` | Argo CD Applications and tenant ApplicationSet |
| `terraform/bootstrap/` | S3 state bucket; separate root with local state |
| `terraform/environment/` | VPC, EKS, ECR, and GitHub release IAM role |
| `terraform/addons/` | Argo CD bootstrap and Kyverno Pod Identity role |
| `.github/workflows/` | CI checks and image release workflow |

## Local checks

Use Python 3.13, uv, Terraform 1.14.x, and Helm. Docker is needed for container tests; AWS CLI and kubectl are needed for deployment.

```sh
cd app
uv sync --locked
uv run python -m pytest -q
cd ..
helm lint helm/fastapi gitops/platform policies
make fmt-check init-validate validate
```

Terraform initialization here disables backend access and preserves provider lockfiles. Run `make fmt` to format Terraform. See the [API guide](app/README.md) for local requests and the [chart guide](helm/fastapi/README.md) for Kubernetes deployment.

## Infrastructure

The environment configures one VPC in `us-east-1`, two availability zones, one NAT gateway, and an EKS 1.37 cluster with two desired `t3.small` On-Demand workers. Private nodes use the NAT gateway for outbound access. The public API endpoint is restricted to configured CIDRs; private endpoint access is also enabled.

The cluster enables control-plane logging, KMS encryption, Pod Identity, EBS CSI, and VPC CNI NetworkPolicy support. ECR uses immutable tags, scanning, encryption, and lifecycle rules. Review registry-wide scanning settings before sharing the AWS account with other projects.

The S3 backend names and resource naming defaults come from the original foundation. Review `terraform/bootstrap/main.tf` and both `backend.tf` files before deploying into another account. Preserve state and resource addresses when reusing an existing environment; do not create a replacement state bucket or rename live resources as part of repository cleanup.

Copy each root's `terraform.tfvars.example` to an ignored local variables file and supply the actual account, role, CIDRs, repository, and cluster settings. The GitHub OIDC provider must already exist in the account. Preserve the bootstrap root's local state.

Review infrastructure changes before applying:

```sh
aws sts get-caller-identity
terraform -chdir=terraform/environment init -input=false -lockfile=readonly
terraform -chdir=terraform/environment plan -out=foundation.tfplan
terraform -chdir=terraform/environment show foundation.tfplan
```

Plan files can contain sensitive values. Investigate unexpected deletions or replacements. For an existing cluster, check its version and upgrade readiness before changing the Kubernetes version. The [EKS version calendar](https://docs.aws.amazon.com/eks/latest/userguide/kubernetes-versions.html) lists support dates.

## Release and deployment

CI runs tenant tests, secret scanning, CodeQL analysis of Python, Terraform validation, Helm linting, configuration scanning, and a container build/scan/install check in Kind. CodeQL and Trivy configuration findings are uploaded to GitHub code scanning as separate analyses. After successful main-branch CI, the release workflow publishes an image to ECR, scans its digest, signs it, attaches an SBOM and provenance, and opens a GitOps promotion PR. Merging the PR lets Argo CD deploy the exact digest and tested chart revision.

Configure the GitHub `production` environment, deployment-branch restrictions, and the `AWS_ROLE_ARN`, `AWS_REGION`, and `ECR_REPO` variables before enabling releases. An environment-based OIDC subject does not itself restrict which branches can use that environment.

After provisioning the foundation, configure and review `terraform/addons` to bootstrap Argo CD. Replace the repository, image, and signer placeholders in `gitops/platform/values.yaml`. Each tenant namespace needs its own authentication Secret. Secret values are supplied outside Git.

See [release setup, verification, and rollback](docs/release.md) for the output handoff, required repository settings, and deployment checks.

## Current limitations

- Production deployment and rollback require a running Argo CD installation and reviewed promotion PRs. The lab has one deployment environment; separate staging is not provisioned.
- The `policies` chart defaults to `Audit`. The platform overrides it with `policyMode: Deny` in `gitops/platform/values.yaml`; installing the chart on its own reports violations without rejecting them.
- CodeQL reports findings to GitHub code scanning; merge blocking requires repository rules for code scanning results. Image scans exclude vulnerabilities without fixes. Exceptions in `.trivyignore` have manual review dates.
- The Kind job checks rollout, live API authorization, model inference, rejected model-digest changes and rollback. It does not test the full GitOps platform, signature admission rejection, or network isolation.
- API tests cover authorization against sample data. They do not establish database isolation or AI security.

Before treating a release as deployment-ready, verify its signature and provenance, test rejected images in Deny mode, and exercise allowed and blocked network traffic. Passing lint or rendering checks does not establish runtime enforcement.

## Cost and teardown

The control plane, worker instances, NAT gateway, storage, logs, and KMS incur charges. A single NAT gateway reduces fixed cost but adds an availability dependency. Scaling workers down does not stop control-plane or NAT charges. Check current [AWS pricing](https://aws.amazon.com/eks/pricing/) before leaving the lab running.

Back up workload data before teardown. Argo CD applications use automated pruning and finalizers; deleting a tenant application can remove its namespace and contents. Remove managed applications and add-ons while the cluster API is available, then review the environment destroy plan. ECR blocks deletion of a nonempty repository. Keep the state bucket and state records until teardown is complete, and check for retained volumes or load balancers afterward.
