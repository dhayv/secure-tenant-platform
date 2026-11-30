"""Fail-closed packaging tests; Cosign cryptography is exercised by the release job."""
import base64
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location('bundle_model', Path(__file__).parents[1] / 'bundle-model.py')
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)
SOURCE = 'a' * 40
DIGEST = 'sha256:' + 'b' * 64
IDENTITY = 'https://github.com/example/repo/.github/workflows/release.yml@refs/heads/main'


class BundleTests(unittest.TestCase):
    def execute(self, reject=None, tamper=False, passed=True, source=SOURCE):
        calls = []
        manifest = {'schema': 'dataset-manifest/v1', 'files': []}
        bom = {'metadata': {'component': {
            'hashes': [{'alg': 'SHA-256', 'content': hashlib.sha256(b'weights').hexdigest()}],
            'properties': [
                {'name': 'source_commit', 'value': source},
                {'name': 'evaluation_passed', 'value': str(passed).lower()},
                {'name': 'dataset_manifest_sha256', 'value': hashlib.sha256(
                    json.dumps(manifest, sort_keys=True).encode()).hexdigest()},
            ]}}}
        statement = {'subject': [{'digest': {'sha256': DIGEST[7:]}}], 'predicate': bom}

        def command(*args):
            calls.append(args)
            if args[1] == reject:
                raise subprocess.CalledProcessError(1, args)
            if args[:2] == ('cosign', 'verify-attestation'):
                return json.dumps({'payload': base64.b64encode(json.dumps(statement).encode()).decode()})
            if args[0] == 'oras':
                directory = Path(args[-1])
                (directory / 'adapter.safetensors').write_bytes(b'tampered' if tamper else b'weights')
                (directory / 'dataset-manifest.json').write_text(json.dumps(manifest))
                (directory / 'evaluation.json').write_text(json.dumps({'passed': passed}))
            return '{}'

        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / 'bundle'
            with patch.object(MODULE, 'command', command):
                try:
                    MODULE.bundle('registry/model@' + DIGEST, SOURCE, IDENTITY, destination)
                except (ValueError, subprocess.CalledProcessError):
                    self.assertFalse(destination.exists())
                    return calls, None
            return calls, json.loads((destination / 'receipt.json').read_text())

    def test_unsigned_or_wrong_signer_stops_before_download(self):
        calls, receipt = self.execute(reject='verify')
        self.assertIsNone(receipt)
        self.assertEqual(len(calls), 1)
        self.assertIn(IDENTITY, calls[0])
        self.assertIn('--certificate-oidc-issuer', calls[0])

    def test_missing_attestation_stops_before_download(self):
        calls, receipt = self.execute(reject='verify-attestation')
        self.assertIsNone(receipt)
        self.assertFalse(any(c[0] == 'oras' for c in calls))

    def test_failed_evaluation_is_not_packaged(self):
        self.assertIsNone(self.execute(passed=False)[1])

    def test_wrong_source_is_not_packaged(self):
        self.assertIsNone(self.execute(source='c' * 40)[1])

    def test_tampered_weights_are_not_packaged(self):
        self.assertIsNone(self.execute(tamper=True)[1])

    def test_verified_artifact_is_bound_to_receipt(self):
        calls, receipt = self.execute()
        self.assertEqual(receipt['model_digest'], DIGEST)
        self.assertEqual(receipt['source_commit'], SOURCE)
        self.assertEqual(len(receipt['files']), 4)
        self.assertTrue(all('registry/model@' + DIGEST in c for c in calls))
