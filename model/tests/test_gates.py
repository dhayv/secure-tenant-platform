"""Each gate must reject the bad case it exists for, and pass the clean data."""
import json
import os
import pickle
import subprocess
import sys

import numpy as np
import pytest

from modelsec import artifact, evaluate, intake, manifest, mlbom, train

CLEAN = intake.load(manifest.DATA_DIR / "tickets.jsonl")


def with_record(text, label="billing"):
    return CLEAN + [{"text": text, "label": label}]


def test_clean_dataset_passes_intake():
    assert intake.check(CLEAN) == []


@pytest.mark.parametrize("text, expected", [
    ("Refund the charge and email me at jane.doe@example.com today", "EMAIL_ADDRESS"),
    ("My card 4111 1111 1111 1111 was charged twice", "CREDIT_CARD"),
    ("Call me on 212-555-0199 about the invoice", "PHONE_NUMBER"),
])
def test_pii_is_rejected_before_training(text, expected):
    findings = intake.check(with_record(text))
    assert any(expected in f for f in findings)
    # Findings name the type and position, never the sensitive value itself.
    assert not any("example.com" in f or "4111" in f or "0199" in f for f in findings)


def test_hidden_trigger_characters_are_rejected():
    assert any("hidden" in f for f in intake.check(with_record("Please refund​ my invoice")))


def test_label_flip_is_rejected():
    flipped = {"text": CLEAN[0]["text"], "label": next(l for l in intake.ALLOWED_LABELS if l != CLEAN[0]["label"])}
    assert any("label conflict" in f for f in intake.check(CLEAN + [flipped]))


def test_duplicate_flood_is_rejected():
    assert any("duplicate flood" in f for f in intake.check(CLEAN + [CLEAN[0]] * 20))


def test_unknown_label_is_rejected():
    assert any("unknown label" in f for f in intake.check(with_record("Route this to the admin queue", "root")))


def test_changed_data_no_longer_matches_manifest(tmp_path):
    (tmp_path / "tickets.jsonl").write_text((manifest.DATA_DIR / "tickets.jsonl").read_text() + "\n"
                                            + json.dumps({"text": "slipped in later", "label": "billing"}) + "\n")
    with pytest.raises(SystemExit, match="does not match"):
        manifest.verify(data_dir=tmp_path)


def test_trained_model_passes_evaluation_and_untrained_fails(tmp_path):
    weight, bias = train.train(CLEAN)
    good = train.save(weight, bias, tmp_path / "good", "digest", "test")
    assert evaluate.run(good, CLEAN)["passed"]
    bad = train.save(np.zeros_like(weight), np.zeros_like(bias), tmp_path / "bad", "digest", "test")
    with pytest.raises(SystemExit, match="Evaluation gate failed"):
        evaluate.gate(bad, CLEAN)


def test_pickle_weights_are_refused_and_flagged(tmp_path):
    class Payload:  # never unpickled; only written so the scanners have something to find
        def __reduce__(self):
            return (os.system, ("echo unsafe",))

    (tmp_path / "weights.pkl").write_bytes(pickle.dumps(Payload()))
    with pytest.raises(SystemExit, match="disallowed file types"):
        artifact.check_formats(tmp_path)
    scan = subprocess.run([sys.executable, "-m", "modelscan.cli", "-p", str(tmp_path)], capture_output=True)
    assert scan.returncode == 1  # ModelScan: vulnerabilities found


def test_mlbom_is_valid_cyclonedx_and_names_the_data(tmp_path):
    from cyclonedx.schema import SchemaVersion
    from cyclonedx.validation.json import JsonStrictValidator

    weight, bias = train.train(CLEAN)
    recorded = manifest.build()
    digest = manifest.digest(recorded)
    model = train.save(weight, bias, tmp_path, digest, "test")
    bom = mlbom.build(model, recorded, digest, evaluate.run(model, CLEAN), "test")
    assert JsonStrictValidator(SchemaVersion.V1_6).validate_str(json.dumps(bom)) is None
    assert bom["components"][0]["hashes"][0]["content"] == recorded["files"][0]["sha256"]
    assert bom["metadata"]["component"]["type"] == "machine-learning-model"
