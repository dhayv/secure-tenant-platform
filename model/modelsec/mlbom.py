"""ML-BOM in CycloneDX 1.6: what the model is, what data shaped it, how it scored."""
import hashlib
import uuid
from pathlib import Path

from . import train as t


def build(artifact: Path, manifest: dict, manifest_digest: str, evaluation: dict, source: str) -> dict:
    model_hash = hashlib.sha256(artifact.read_bytes()).hexdigest()
    datasets = [{
        "type": "data",
        "bom-ref": f"dataset:{entry['path']}",
        "name": entry["path"],
        "hashes": [{"alg": "SHA-256", "content": entry["sha256"]}],
        "data": [{"type": "dataset", "name": entry["path"],
                  "classification": "synthetic, no customer data",
                  "contents": {"properties": [{"name": "records", "value": str(entry["records"])}]}}],
    } for entry in manifest["files"]]
    return {
        "bomFormat": "CycloneDX",
        "specVersion": "1.6",
        "serialNumber": f"urn:uuid:{uuid.uuid5(uuid.NAMESPACE_OID, model_hash)}",
        "version": 1,
        "metadata": {"component": {
            "type": "machine-learning-model",
            "bom-ref": "model",
            "name": "ticket-router-adapter",
            "version": source,
            "hashes": [{"alg": "SHA-256", "content": model_hash}],
            "modelCard": {
                "modelParameters": {
                    "task": "text-classification",
                    "architectureFamily": "linear",
                    "modelArchitecture": "hashed bag-of-words softmax regression",
                    "datasets": [{"ref": d["bom-ref"]} for d in datasets],
                    "inputs": [{"format": "text"}],
                    "outputs": [{"format": "label: " + ", ".join(t.LABELS)}],
                },
                "quantitativeAnalysis": {"performanceMetrics": [
                    {"type": "accuracy", "value": str(evaluation["accuracy"]), "slice": "holdout"},
                    {"type": "noise_flip_rate", "value": str(evaluation["noise_flip_rate"]), "slice": "holdout"},
                ]},
            },
            "properties": [
                {"name": "format", "value": "safetensors"},
                {"name": "dataset_manifest_sha256", "value": manifest_digest},
                {"name": "source_commit", "value": source},
                {"name": "evaluation_passed", "value": str(evaluation["passed"]).lower()},
            ],
        }},
        "components": datasets,
        "dependencies": [{"ref": "model", "dependsOn": [d["bom-ref"] for d in datasets]}],
    }
