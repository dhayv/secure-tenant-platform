#!/usr/bin/env bash
# Run after a reviewed Terraform apply, using an authorized local AWS identity.
set -euo pipefail
repo="${1:?Usage: bash scripts/configure-release.sh OWNER/REPO}"
root="$(cd "$(dirname "$0")/.." && pwd)"
role=$(terraform -chdir="$root/terraform/environment" output -raw github_release_role_arn)
region=$(terraform -chdir="$root/terraform/environment" output -raw aws_region)
ecr=$(terraform -chdir="$root/terraform/environment" output -raw ecr_repository_name)
for value in "$role" "$region" "$ecr"; do test -n "$value"; done
# Only these non-secret outputs are published; Terraform state stays local.
gh variable set AWS_ROLE_ARN --repo "$repo" --env production --body "$role"
gh variable set AWS_REGION --repo "$repo" --env production --body "$region"
gh variable set ECR_REPO --repo "$repo" --env production --body "$ecr"
