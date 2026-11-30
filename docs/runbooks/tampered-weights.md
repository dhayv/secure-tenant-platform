# Runbook: tampered or untrusted model weights

Use when a model artifact in the registry, or the model a tenant is running, may
not be the one the release workflow produced.

## Triggers

- A model digest in `gitops/platform/release.json` has no valid signature.
- The ML-BOM names a dataset hash that is not in the Git history of `model/data/manifest.json`.
- A model artifact appears in ECR that no release run produced.
- A report of unexpected model behaviour following a promotion.

## 1. Establish what is deployed (5 minutes)

```console
# Model digest each tenant was promoted with
kubectl get pods -A -l app.kubernetes.io/name=fastapi \
  -o jsonpath='{range .items[*]}{.metadata.namespace}{"\t"}{.metadata.annotations.release\.platform/model-digest}{"\n"}{end}'

# The promotion record and the pull request that set it
git log -p --follow -- gitops/platform/release.json
```

## 2. Verify the artifact

```console
REPO=<account>.dkr.ecr.<region>.amazonaws.com/<repository>
ID='https://github.com/dhayv/secure-tenant-platform/.github/workflows/release.yml@refs/heads/main'
ISSUER='https://token.actions.githubusercontent.com'

cosign verify "$REPO@<model-digest>" \
  --certificate-identity "$ID" --certificate-oidc-issuer "$ISSUER"

cosign verify-attestation "$REPO@<model-digest>" --type cyclonedx \
  --certificate-identity "$ID" --certificate-oidc-issuer "$ISSUER" \
  | jq -r '.payload | @base64d | fromjson | .predicate.metadata.component.properties'
```

A failure of either command means the artifact is untrusted. Go to step 3.
If both pass, compare `dataset_manifest_sha256` and `source_commit` from the
ML-BOM with Git. A mismatch means the model was built from data nobody reviewed.

## 3. Contain

1. Revert the promotion pull request that introduced the digest. Argo CD returns
   tenants to the previous signed release. Do not use `helm rollback`.
2. Do not delete the suspect artifact. ECR tags are immutable; keep it as evidence.
3. If the release pipeline may be involved, stop further releases with
   `gh workflow disable release.yml`, then review CloudTrail for `ecr:PutImage`
   on the repository.

## 4. Eradicate and recover

1. Identify how the artifact got there: a release run (check the run and its
   commit), or a direct push (check CloudTrail for the principal).
2. Fix the cause, then rebuild from a reviewed commit so a new signed model and
   ML-BOM are produced. Promote through the normal pull request.
3. Confirm tenants report the new digest (step 1).

## 5. Customer communication

Record which tenants ran the digest and for how long (promotion merge time to
revert time). That window, the verification output from step 2 and the root
cause are what a customer security team will ask for.

## Limits of this runbook

The cluster does not verify model signatures at admission, and nothing alerts on
an unsigned model automatically. Detection today depends on someone running step 2.
