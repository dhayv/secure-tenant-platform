# Release and rollback

Argo CD owns application deployment. GitHub Actions publishes images and proposes
changes to `gitops/platform/release.json`; it does not connect to the EKS API.

## One-time setup

1. Apply the reviewed foundation and add-ons plans. Configure the `production`
   GitHub environment and restrict it to `main`; its name must match the existing
   IAM OIDC trust. Configure required reviewers if release approval is required.
2. Run `bash scripts/configure-release.sh OWNER/REPO` after applying Terraform.
   This copies only the release role ARN, AWS region, and ECR repository name into
   environment variables. It requires an initialized backend and access to state.
3. Enable “Allow GitHub Actions to create and approve pull requests” in repository
   Actions settings. The workflow creates PRs but never approves or merges them.
4. Protect `main`: require reviews, current CI checks, and an up-to-date branch.
   Apply those rules to promotion PRs too. Configure code scanning merge rules
   separately if findings must block merging.
5. Provision `fastapi-auth` in each tenant namespace outside Git. The current
   fixture checks expect tenant-a/doc-1 and tenant-b/doc-2. Each namespace should
   receive only its intended tenant's key. Keys must satisfy the API's validation.

## Release flow

A successful `ci` push run on main triggers `release`. Forks, PR runs, failed CI,
and manually dispatched promotion checks cannot publish. The workflow checks out
the exact tested commit. CI records the push before/after SHAs in a short-lived
artifact; the release validates that metadata and diffs the entire push range.
Missing artifacts, mismatched commits, and non-ancestor force-push bases fail closed.
Application/chart/release changes publish a new image;
GitOps-only promotion and rollback changes do not create another release.

The model build runs first without cloud or signing credentials. Publishing signs
the gated model and attests its ML-BOM. The image job verifies both with the exact
release workflow identity and GitHub OIDC issuer, checks the source commit,
evaluation approval, weights hash and dataset-manifest hash, and bundles those
files into the image. A failed verification stops the image build and promotion.
The image is then scanned and signed as before. No model download happens in EKS.

Every build attempt gets a unique commit/run/attempt tag to accommodate immutable
ECR tags. Trivy must pass before signing. The SBOM, signature, and provenance use
the built digest. A separate job opens a promotion PR containing the repository,
digest, and source commit. A delayed run fails promotion if main has moved.

The bot explicitly dispatches CI on its promotion branch because a PR created
with GITHUB_TOKEN does not trigger pull_request workflows. If dispatch fails,
run `gh workflow run ci.yml --ref promote/SOURCE_SHA`; do not merge without checks.
A rerun does not replace an existing promotion PR or its image.

Review and merge the PR. Argo CD reads the release record, pins each tenant's
chart to the tested source commit, and deploys the digest. Until the first
promotion, the existing values.yaml image and revision remain the fallback.

Argo's PostSync Job uses the same image and Secret to verify health, unauthenticated
rejection, own-document access, and rejection of other-tenant and nonexistent IDs.
It has restricted pod permissions, resource limits, and scoped network egress.
For model releases it also checks authenticated `/model` against the approved
digest and calls `/classify` with a known billing example. The API reports the
model loaded into memory, not the pod annotation. A missing bundle, mismatched
digest or changed bundled file prevents application startup.
A failed check marks synchronization failed; it does not automatically roll back.
Do a full sync rather than a selective sync, which does not execute hooks.

## Verify a deployment

From an authorized workstation with cluster access:

```sh
kubectl -n argocd get applications tenant-a tenant-b
kubectl -n tenant-a rollout status deployment/api-fastapi --timeout=180s
kubectl -n tenant-b rollout status deployment/api-fastapi --timeout=180s
kubectl -n tenant-a get deployment api-fastapi -o jsonpath='{.spec.template.spec.containers[0].image}'
```

Both Applications must be Synced and Healthy, with successful sync operations
including the PostSync check, and run the reviewed digest. Successful hooks are
deleted. Failed hooks remain for diagnosis:

```sh
kubectl -n tenant-a logs job/api-fastapi-verify
```

## Rollback

Open a PR restoring `gitops/platform/release.json` from the previous successful
promotion. Restore the whole record so the chart source, image and model digest
stay paired. The previous image contains the previous model; changing only the
model digest deliberately fails startup:

```sh
git switch -c rollback/previous-release
git restore --source=PREVIOUS_GOOD_PROMOTION_COMMIT -- gitops/platform/release.json
git add gitops/platform/release.json
git commit -m 'Restore previous release'
git push -u origin HEAD
gh pr create --base main --title 'Restore previous release' --body 'Restore the last verified image and chart revision.'
```

After review and merge, Argo reconciles and runs verification again. Do not use
`helm rollback` or `kubectl set image`: Argo would overwrite that change. Keep
previous images available in ECR. Rolling back the first promotion returns to
legacy tag-based configuration, so record a verified digest baseline first.
Database migration rollback is outside this in-memory sample's scope.

The disposable Kind CI test uses `helm rollback` because Argo does not own that
test cluster. It checks a failed model-digest rollout and successful recovery.
Application tests also replace one known classifier with another and restore it,
asserting the loaded digest and prediction at each step. These are local/CI
demonstrations, not evidence of a completed production rollback.

## Disconnected deployment

Zarf can later transport the signed application image (including its verified
model), charts and dependencies. It does not replace these security gates.
Before claiming air-gap support, package and test admission-policy dependencies,
image signatures, verification trust material and the GitOps source in a network
with external access disabled. Mirroring the image alone is insufficient.
See [Zarf packages](https://docs.zarf.dev/ref/packages/).

## Scope

This lab has one deployment environment and two tenant namespaces, not separate
staging and production environments. The same promotion record can later be
promoted between environment directories without rebuilding. Kubernetes and
GitHub settings require live verification; local tests alone do not establish
successful EKS deployment, Argo reconciliation, or admission enforcement.
