# Control mapping

Each control that runs in this repo, the evidence it produces, and the framework
items it supports. This is also the starting point for a customer security
questionnaire: every row points at something a reviewer can open.

OWASP IDs are from the OWASP Top 10 for LLM Applications (2025). ATLAS IDs are
from MITRE ATLAS v5.6.0. NIST AI RMF is cited at function level only. SOC 2 and
ISO references are at category level and have not been reviewed by an auditor.

| Control | Where | Evidence | OWASP LLM | MITRE ATLAS | NIST AI RMF | SOC 2 / ISO 27001 |
|---|---|---|---|---|---|---|
| Dataset manifest of hashes | `model/data/manifest.json` | Manifest in Git; hash repeated in the ML-BOM | LLM04 Data and Model Poisoning | AML.T0059 | MAP, MEASURE | CC8 change management; ISO 42001 data for AI systems |
| PII gate before training | `model/modelsec/intake.py` | CI job log; unit tests with seeded PII | LLM02 Sensitive Information Disclosure | AML.T0057 | MEASURE, MANAGE | CC6; GDPR and CCPA data minimisation |
| Poisoning heuristics | `model/modelsec/intake.py` | CI job log; unit tests per case | LLM04 | AML.T0020, AML.T0043.004 | MEASURE | CC7 |
| Safe model format and scan | `model/modelsec/artifact.py` | CI job log; test with a pickle payload | LLM03 Supply Chain | AML.T0011.000 | MANAGE | A.8.28 secure coding |
| Evaluation before promotion | `model/modelsec/evaluate.py` | `evaluation.json` stored in the model artifact | LLM04, LLM09 Misinformation | AML.T0031 | MEASURE | CC8 |
| Model signature and ML-BOM | `.github/workflows/release.yml` (`model` job) | Signature and CycloneDX attestation in ECR and the public transparency log | LLM03 | AML.T0010, AML.T0018 | GOVERN, MANAGE | A.8.24 use of cryptography |
| Verified model consumption | `scripts/bundle-model.py`, `app/model_runtime.py` | Packaging verification; startup rejection tests; authenticated loaded digest and PostSync inference check | LLM03, LLM04 | AML.T0010, AML.T0018 | MEASURE, MANAGE | CC8; A.8.24 |
| Image scan, SBOM, signature, provenance | `.github/workflows/release.yml` (`image` job) | Attestations in ECR; scan results in the Security tab | LLM03 | AML.T0010 | MANAGE | A.8.8 technical vulnerabilities; A.8.25 secure development |
| Promotion by digest through a reviewed PR | `scripts/promote-release.py`, `gitops/platform/release.json` | Merged pull requests; rollback is a revert | LLM03, LLM04 | AML.T0018 | GOVERN, MANAGE | CC8; A.8.32 change management |
| Signature enforced at admission | `policies/templates/verify-signed-images.yaml` | Kyverno policy reports; denied requests | LLM03 | AML.T0010 | MANAGE | CC6; CC7 |
| Tenant registry allowlist and Pod Security | `policies/`, `helm/fastapi/templates/tenant.yaml` | Admission denials | LLM06 Excessive Agency | — | MANAGE | CC6 |
| Tenant isolation | `helm/fastapi/templates/tenant.yaml`, `app/tests` | Namespace, quota, default-deny policy; isolation unit tests | LLM02 | AML.T0025 | MANAGE | CC6; A.5.15 access control |
| No stored cloud credentials | `terraform/environment/github-oidc.tf` | IAM trust policy with one exact subject | LLM03 | AML.T0010 | GOVERN | CC6; A.5.15 |
| SAST, secrets, IaC and config scanning | `.github/workflows/ci.yml` | CI results; SARIF in the Security tab | LLM03 | AML.T0010 | MEASURE | A.8.25; A.8.28 |
| Pinned actions and locked dependencies | `ci.yml` (`pinned-actions`), `uv.lock` files | CI job; lock files in Git | LLM03 | AML.T0010 | GOVERN | A.8.25 |

## Not covered by any control here

LLM01 Prompt Injection, LLM05 Improper Output Handling, LLM07 System Prompt
Leakage, LLM08 Vector and Embedding Weaknesses and LLM10 Unbounded Consumption
have no control in this repo, because it does not serve a language model.
