"""Load the model sealed into the signed application image. No network access."""
import hashlib
import json
import re
from pathlib import Path

import numpy as np
from safetensors.numpy import load

LABELS = ("account", "billing", "technical")
FEATURES = 512


class Model:
    def __init__(self, directory: Path, expected_digest: str):
        if not re.fullmatch(r"sha256:[0-9a-f]{64}", expected_digest):
            raise ValueError("Invalid approved model digest")
        receipt = json.loads((directory / "receipt.json").read_text())
        if receipt["model_digest"] != expected_digest:
            raise ValueError("Bundled model does not match approved model digest")
        blobs = {}
        required = {"adapter.safetensors", "dataset-manifest.json", "evaluation.json", "mlbom.cdx.json"}
        if set(receipt["files"]) != required:
            raise ValueError("Incomplete model receipt")
        for name in required:
            blobs[name] = (directory / name).read_bytes()
            if hashlib.sha256(blobs[name]).hexdigest() != receipt["files"][name]:
                raise ValueError("Model bundle integrity check failed")
        if json.loads(blobs["evaluation.json"])["passed"] is not True:
            raise ValueError("Model evaluation did not pass")
        # Parse the same bytes that were hashed, not a second read of the file.
        tensors = load(blobs["adapter.safetensors"])
        self.weight, self.bias = tensors["weight"], tensors["bias"]
        if (self.weight.shape != (len(LABELS), FEATURES) or self.bias.shape != (len(LABELS),)
                or not np.isfinite(self.weight).all() or not np.isfinite(self.bias).all()):
            raise ValueError("Invalid classifier tensors")
        self.digest = expected_digest
        self.source_commit = receipt["source_commit"]
        self.weights_sha256 = receipt["files"]["adapter.safetensors"]

    def info(self):
        return {"model_digest": self.digest, "weights_sha256": self.weights_sha256,
                "source_commit": self.source_commit}

    def classify(self, text: str) -> str:
        features = np.zeros(FEATURES, dtype=np.float32)
        for token in "".join(c.lower() if c.isalnum() else " " for c in text).split():
            bucket = int.from_bytes(hashlib.sha256(token.encode()).digest()[:4], "big") % FEATURES
            features[bucket] += 1
        return LABELS[int((features @ self.weight.T + self.bias).argmax())]
