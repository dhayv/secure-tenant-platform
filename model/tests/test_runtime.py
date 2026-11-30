"""Prove the served classifier implements the trained model's feature mapping."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys

import pytest

from modelsec import evaluate, intake, manifest, mlbom, pipeline, train

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('runtime', ROOT / 'app/model_runtime.py')
runtime = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runtime)


def test_runtime_matches_training_predictions(tmp_path):
    records = intake.load(manifest.DATA_DIR / 'tickets.jsonl')
    weight, bias = train.train(records)
    model = train.save(weight, bias, tmp_path / 'model', 'digest', 'test')
    (tmp_path / 'model/dataset-manifest.json').write_text(json.dumps(manifest.build()))
    result = evaluate.gate(model, records)
    (tmp_path / 'model/evaluation.json').write_text(json.dumps(result))
    (tmp_path / 'evidence').mkdir()
    bom = mlbom.build(model, manifest.build(), 'digest', result, 'test')
    (tmp_path / 'evidence/mlbom.cdx.json').write_text(json.dumps(bom))
    output = subprocess.check_output([sys.executable, str(ROOT / 'scripts/prepare-model-fixture.py'),
                                      str(tmp_path), str(tmp_path / 'bundle')], text=True)
    served = runtime.Model(tmp_path / 'bundle', output.strip().split('=', 1)[1])
    texts = [r['text'] for r in records] + ['refund invoice']
    assert [served.classify(t) for t in texts] == [train.LABELS[i] for i in train.predict(weight, bias, texts)]
    assert served.classify('refund invoice') == 'billing'


def test_failed_evaluation_stops_before_artifact_and_evidence(tmp_path, monkeypatch):
    monkeypatch.setattr(sys, 'argv', ['pipeline', '--out', str(tmp_path / 'model')])
    monkeypatch.setattr(intake, 'gate', lambda _: intake.load(manifest.DATA_DIR / 'tickets.jsonl'))
    def reject(*args):
        raise SystemExit('evaluation rejected')
    monkeypatch.setattr(evaluate, 'gate', reject)
    monkeypatch.setattr(pipeline.artifact, 'gate', lambda _: pytest.fail('artifact gate reached'))
    with pytest.raises(SystemExit, match='evaluation rejected'):
        pipeline.main()
    assert not (tmp_path / 'evidence/mlbom.cdx.json').exists()
