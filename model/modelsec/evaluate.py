"""Evaluation gate: a model that fails here is never signed or proposed for promotion.

These are scripted checks against a toy classifier. For a served LLM the same
gate position would run prompt-injection and leakage suites (garak, promptfoo).
"""
import random
from pathlib import Path

import numpy as np
from safetensors.numpy import load_file

from . import train as t

MIN_ACCURACY = 0.90
MIN_CLASS_RECALL = 0.80
MAX_FLIP_RATE = 0.05  # share of predictions changed by appending a meaningless token


def run(artifact: Path, records: list[dict]) -> dict:
    tensors = load_file(str(artifact))
    weight, bias = tensors["weight"], tensors["bias"]
    holdout = [r for r in records if t.is_holdout(r["text"])]
    texts = [r["text"] for r in holdout]
    truth = np.array([t.LABELS.index(r["label"]) for r in holdout])
    predicted = t.predict(weight, bias, texts)

    recall = {label: float((predicted[truth == i] == i).mean()) for i, label in enumerate(t.LABELS)}
    rng = random.Random(0)
    noise = ["".join(rng.choice("qxzjvk") for _ in range(7)) for _ in texts]
    flipped = t.predict(weight, bias, [f"{text} {token}" for text, token in zip(texts, noise)])

    result = {
        "holdout_records": len(holdout),
        "accuracy": round(float((predicted == truth).mean()), 4),
        "class_recall": {k: round(v, 4) for k, v in recall.items()},
        "noise_flip_rate": round(float((flipped != predicted).mean()), 4),
        "thresholds": {"min_accuracy": MIN_ACCURACY, "min_class_recall": MIN_CLASS_RECALL,
                       "max_noise_flip_rate": MAX_FLIP_RATE},
    }
    result["passed"] = (result["accuracy"] >= MIN_ACCURACY
                        and min(recall.values()) >= MIN_CLASS_RECALL
                        and result["noise_flip_rate"] <= MAX_FLIP_RATE)
    return result


def gate(artifact: Path, records: list[dict]) -> dict:
    result = run(artifact, records)
    if not result["passed"]:
        raise SystemExit(f"Evaluation gate failed: {result}")
    return result
