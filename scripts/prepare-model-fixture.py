"""Prepare an UNSIGNED fixture for the throwaway Kind test, never a release."""
import hashlib
import json
import shutil
import sys
from pathlib import Path

source, destination = map(Path, sys.argv[1:])
shutil.copytree(source / 'model', destination)
shutil.copyfile(source / 'evidence/mlbom.cdx.json', destination / 'mlbom.cdx.json')
files = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in destination.iterdir()}
digest = 'sha256:' + files['adapter.safetensors']
(destination / 'receipt.json').write_text(json.dumps({
    'model_digest': digest, 'source_commit': 'local-test-fixture',
    'signer': 'UNSIGNED-TEST-FIXTURE', 'files': files,
}))
print('MODEL_DIGEST=' + digest)
