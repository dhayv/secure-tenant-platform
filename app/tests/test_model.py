import hashlib
import json

import numpy as np
import pytest
from fastapi.testclient import TestClient
from safetensors.numpy import save_file

from main import app

KEY = 'a' * 32
HEADERS = {'Authorization': 'Bearer ' + KEY}


def bundle(directory, digest, label):
    """Two known models make rollback observable without a network or training job."""
    directory.mkdir()
    bias = np.zeros(3, dtype=np.float32)
    bias[label] = 1
    save_file({'weight': np.zeros((3, 512), dtype=np.float32), 'bias': bias},
              str(directory / 'adapter.safetensors'))
    for name, value in [('dataset-manifest.json', {}), ('evaluation.json', {'passed': True}),
                        ('mlbom.cdx.json', {})]:
        (directory / name).write_text(json.dumps(value))
    receipt = {'model_digest': digest, 'source_commit': 'a' * 40,
               'files': {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in directory.iterdir()}}
    (directory / 'receipt.json').write_text(json.dumps(receipt))


@pytest.fixture
def model_config(tmp_path, monkeypatch):
    directory = tmp_path / 'model'
    digest = 'sha256:' + '1' * 64
    bundle(directory, digest, 1)
    monkeypatch.setenv('MODEL_DIRECTORY', str(directory))
    monkeypatch.setenv('MODEL_DIGEST', digest)
    monkeypatch.setenv('TENANT_API_KEYS', json.dumps({'tenant-a': KEY}))
    return directory, digest


def test_authenticated_inference_and_loaded_model_identity(model_config):
    with TestClient(app) as client:
        assert client.get('/model').status_code == 401
        assert client.post('/classify', json={'text': 'invoice'}).status_code == 401
        assert client.get('/model', headers=HEADERS).json()['model_digest'] == model_config[1]
        response = client.post('/classify?tenant_id=tenant-b', headers=HEADERS,
                               json={'text': 'invoice', 'tenant_id': 'tenant-b'})
        assert response.json() == {'label': 'billing', 'tenant_id': 'tenant-a', 'model_digest': model_config[1]}
        assert client.post('/classify', headers=HEADERS, json={'text': 'x' * 501}).status_code == 422


def test_tampered_weights_prevent_startup(model_config):
    (model_config[0] / 'adapter.safetensors').write_bytes(b'tampered')
    with pytest.raises(ValueError, match='integrity'):
        with TestClient(app):
            pass


@pytest.mark.parametrize('digest', ['', 'sha256:' + '2' * 64])
def test_missing_or_mismatched_approval_prevents_startup(model_config, monkeypatch, digest):
    monkeypatch.setenv('MODEL_DIGEST', digest)
    with pytest.raises(ValueError, match='digest'):
        with TestClient(app):
            pass


def test_rollback_restores_loaded_digest_and_behavior(model_config, tmp_path, monkeypatch):
    previous, first_digest = model_config
    newer = tmp_path / 'newer'
    second_digest = 'sha256:' + '2' * 64
    bundle(newer, second_digest, 2)
    for directory, digest, label in [(previous, first_digest, 'billing'),
                                     (newer, second_digest, 'technical'),
                                     (previous, first_digest, 'billing')]:
        monkeypatch.setenv('MODEL_DIRECTORY', str(directory))
        monkeypatch.setenv('MODEL_DIGEST', digest)
        with TestClient(app) as client:
            result = client.post('/classify', headers=HEADERS, json={'text': 'invoice'}).json()
            assert (result['model_digest'], result['label']) == (digest, label)


def test_document_only_mode_has_no_inference(monkeypatch, tmp_path):
    monkeypatch.setenv('MODEL_DIRECTORY', str(tmp_path / 'absent'))
    monkeypatch.delenv('MODEL_DIGEST', raising=False)
    monkeypatch.setenv('TENANT_API_KEYS', json.dumps({'tenant-a': KEY}))
    with TestClient(app) as client:
        assert client.get('/model', headers=HEADERS).status_code == 503
        assert client.post('/classify', headers=HEADERS, json={'text': 'invoice'}).status_code == 503
