"""Adaptation job stand-in: a tiny, deterministic text classifier.

The model is deliberately trivial (hashed bag-of-words softmax regression in
NumPy). It exists so that the controls around a trained artifact are real:
it is trained from gated data, saved in a safe format, and stamped with the
hash of the data that produced it.
"""
import hashlib
import json
from pathlib import Path

import numpy as np
from safetensors.numpy import save_file

LABELS = ["account", "billing", "technical"]
FEATURES = 512
ARTIFACT_NAME = "adapter.safetensors"


def _bucket(token: str) -> int:
    return int.from_bytes(hashlib.sha256(token.encode()).digest()[:4], "big") % FEATURES


def featurise(texts: list[str]) -> np.ndarray:
    matrix = np.zeros((len(texts), FEATURES), dtype=np.float32)
    for row, text in enumerate(texts):
        for token in "".join(c.lower() if c.isalnum() else " " for c in text).split():
            matrix[row, _bucket(token)] += 1.0
    return matrix


def is_holdout(text: str) -> bool:
    """Stable split by content hash, so the held-out set never depends on file order."""
    return hashlib.sha256(text.encode()).digest()[0] % 5 == 0


def predict(weight: np.ndarray, bias: np.ndarray, texts: list[str]) -> np.ndarray:
    return (featurise(texts) @ weight.T + bias).argmax(axis=1)


def train(records: list[dict], epochs: int = 300, rate: float = 0.5) -> tuple[np.ndarray, np.ndarray]:
    rows = [r for r in records if not is_holdout(r["text"])]
    x = featurise([r["text"] for r in rows])
    y = np.eye(len(LABELS), dtype=np.float32)[[LABELS.index(r["label"]) for r in rows]]
    weight = np.zeros((len(LABELS), FEATURES), dtype=np.float32)
    bias = np.zeros(len(LABELS), dtype=np.float32)
    for _ in range(epochs):
        logits = x @ weight.T + bias
        logits -= logits.max(axis=1, keepdims=True)
        probs = np.exp(logits)
        probs /= probs.sum(axis=1, keepdims=True)
        grad = (probs - y) / len(rows)
        weight -= rate * (grad.T @ x)
        bias -= rate * grad.sum(axis=0)
    return weight, bias


def save(weight: np.ndarray, bias: np.ndarray, out_dir: Path, dataset_digest: str, source: str) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / ARTIFACT_NAME
    # safetensors stores tensors and string metadata only; loading it cannot run code.
    # A single metadata key keeps the file byte-for-byte reproducible.
    save_file({"weight": weight, "bias": bias}, str(path), metadata={"provenance": json.dumps({
        "labels": LABELS,
        "features": FEATURES,
        "dataset_manifest_sha256": dataset_digest,
        "source_commit": source,
    }, sort_keys=True)})
    return path
