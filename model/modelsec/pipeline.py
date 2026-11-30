"""Run the model lane in order. Any gate that fails stops everything after it."""
import argparse
import hashlib
import json
from pathlib import Path

from . import artifact, evaluate, intake, manifest, mlbom, train


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="directory for the model artifact")
    parser.add_argument("--evidence", type=Path, help="directory for the ML-BOM (default: next to --out)")
    parser.add_argument("--source-sha", default="local", help="commit the model is built from")
    args = parser.parse_args()
    evidence = args.evidence or args.out.parent / "evidence"
    evidence.mkdir(parents=True, exist_ok=True)

    recorded = manifest.verify()                                   # 1. data is what was reviewed
    digest = manifest.digest(recorded)
    records = []
    for entry in recorded["files"]:
        records += intake.gate(manifest.DATA_DIR / entry["path"])   # 2. no PII, no obvious poisoning
    weight, bias = train.train(records)                             # 3. adaptation job
    model = train.save(weight, bias, args.out, digest, args.source_sha)
    (args.out / "dataset-manifest.json").write_text(json.dumps(recorded, indent=2) + "\n")
    result = evaluate.gate(model, records)                          # 4. evaluation before promotion
    (args.out / "evaluation.json").write_text(json.dumps(result, indent=2) + "\n")
    scan_code = artifact.gate(args.out)                             # 5. safe formats only
    bom = mlbom.build(model, recorded, digest, result, args.source_sha)
    (evidence / "mlbom.cdx.json").write_text(json.dumps(bom, indent=2) + "\n")

    print(json.dumps({
        "model_sha256": hashlib.sha256(model.read_bytes()).hexdigest(),
        "dataset_manifest_sha256": digest,
        "records": len(records),
        "evaluation": {k: result[k] for k in ("accuracy", "noise_flip_rate", "passed")},
        "modelscan_exit_code": scan_code,
    }, indent=2))


if __name__ == "__main__":
    main()
