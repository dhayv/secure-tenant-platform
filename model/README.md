# Model lane

Security gates for the path from reviewed synthetic data to a deployed model. The model is
deliberately trivial (a small text classifier trained in NumPy on synthetic
support tickets). The controls around it are the point.

| Stage | What runs | Blocks |
|---|---|---|
| 1. Data is what was reviewed | `modelsec/manifest.py` compares `data/` to the committed `data/manifest.json` | Data changed without its manifest |
| 2. Intake gate | `modelsec/intake.py`: Presidio PII scan, then poisoning heuristics | Emails, phone numbers, card numbers and similar; hidden characters, label flips, duplicate floods, unknown labels, label skew |
| 3. Adaptation job | `modelsec/train.py` | — |
| 4. Evaluation gate | `modelsec/evaluate.py`: held-out accuracy, per-class recall, stability under noise tokens | A model that underperforms or is unstable |
| 5. Artifact gate | `modelsec/artifact.py`: safetensors-only allowlist, then ModelScan | Pickle and other code-capable formats |
| 6. Evidence | `modelsec/mlbom.py`: CycloneDX 1.6 ML-BOM naming the dataset hashes and evaluation result | — |

The release workflow then pushes the model to ECR as an OCI artifact, signs it
with the same keyless identity as the container image, attaches the ML-BOM as an
attestation, and records the model digest in the promotion pull request.

```console
uv sync --locked
uv run pytest                                   # each gate rejects its bad case
uv run python -m modelsec.pipeline --out /tmp/model-out/model
uv run python -m modelsec.manifest              # after an intentional data change
```

## What is a stand-in

- **Training** runs on a CI runner, not on GPU infrastructure or a cluster job.
- **Poisoning checks** are simple heuristics. A statistical detector (for example
  cleanlab) belongs on top of them for real data.
- **Evaluation** is a scripted check on a classifier. For a served LLM, this gate
  position would run prompt-injection and leakage suites (garak, promptfoo).
- **ModelScan does not parse safetensors**; it exits 3 (no scannable files) on a
  clean build. Its job here is to catch a code-capable file if one ever appears.
- **Model consumption:** the image job verifies the model signature and ML-BOM
  against the release workflow's exact identity, checks source and content hashes,
  and bundles the files into the application image before signing that image.
  The app checks file hashes and the approved model digest at startup, then serves
  the classifier through authenticated `/classify` and reports loaded identity at
  `/model`. Pods need no registry credentials or external connectivity.
- **Trust boundary:** model signatures are verified during packaging, not by the
  application. Runtime trust depends on signed-image admission in Deny mode,
  protected release configuration and the read-only container filesystem. A
  receipt alone is not a signature and must not be accepted from an arbitrary image.
- **Tests:** the Kind job uses an explicitly unsigned synthetic fixture, tests
  inference, rejects a mismatched digest and restores the previous Helm revision.
  Production packaging has no unsigned mode. Local unit tests simulate Cosign
  failures; actual keyless verification runs in the release workflow.
