# Threat model

Scoped to the five assets the platform has to protect: training data, model
weights, knowledge stores, inference endpoints, and the pipelines between them.
Technique IDs are MITRE ATLAS v5.6.0.

| Asset | Threat | ATLAS | Control in this repo | Status |
|---|---|---|---|---|
| Training data | Poisoned or mislabelled records reach training | AML.T0020 Poison Training Data; AML.T0043.004 Insert Backdoor Trigger | Intake gate rejects hidden characters, label flips, duplicate floods, label skew (`model/modelsec/intake.py`) | Built, heuristic |
| Training data | Sensitive data is trained into a model | AML.T0057 LLM Data Leakage | Presidio scan before training; findings never echo the value | Selected PII recognizers tested; general PHI detection not established |
| Training data | Data changes without review | AML.T0059 Erode Dataset Integrity | Committed manifest of hashes; the lane fails if data and manifest differ | Built |
| Model weights | Malicious code in a model file | AML.T0011.000 Unsafe AI Artifacts | safetensors-only allowlist; ModelScan on anything else | Built |
| Model weights | Weights swapped or tampered after build | AML.T0018 Manipulate AI Model; AML.T0010 AI Supply Chain Compromise | Verify model signature and ML-BOM before packaging; signed-image admission; startup checks weights and approved model digest | Implemented; local rejection tests. Live release verification still required |
| Model weights | A degraded model is promoted silently | AML.T0031 Erode AI Model Integrity | Evaluation gate before signing; every promotion is a reviewed, revertible pull request | Built, scripted evaluation |
| Model weights | Weights stolen from the registry | AML.T0025 Exfiltration via Cyber Means | Push role limited to one repository and one GitHub environment; no stored cloud keys | Partly: no pull-side access logging or alerting |
| Knowledge stores | Cross-tenant read of embeddings or graph data | — | Tenant namespaces, default-deny network policy, quotas, isolation tests in `app/tests` | Pattern only: no data store exists in this repo |
| Inference endpoints | Untrusted or unsigned workload runs in a tenant | AML.T0010 AI Supply Chain Compromise | Three admission gates: Pod Security `restricted`, registry allowlist, signature verification in Deny mode | Built and tested |
| Inference endpoints | Prompt injection, jailbreak, data extraction | AML.T0051; AML.T0054; AML.T0024 | — | Not built: no served model |
| Pipelines | Compromised CI action or dependency | AML.T0010 AI Supply Chain Compromise | Actions pinned to commit SHAs and enforced; locked dependencies; image, config and secret scans | Built |
| Pipelines | A pipeline credential is stolen | — | GitHub OIDC to a role that trusts one environment on `main`; the pipeline has no cluster access | Built; one stored read-only Docker token remains |

## Known gaps

- Nothing here monitors a running model for abuse, exfiltration or drift.
- Data connectors, GPU infrastructure and notebooks are out of scope of this repo.
- The continuous-learning loop is represented only by the promotion gate: a new
  synthetic classifier passes evaluation and promotion before serving. There is
  no live customer-data ingestion or automatic adaptation loop.
- Runtime model integrity relies on the verified bundle being sealed in an
  admitted image. The app does not independently verify a Cosign signature.
