"""Verify an OCI model and its attested ML-BOM before adding it to the image."""
import argparse
import base64
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path


def command(*args):
    return subprocess.check_output(args, text=True)


def envelopes(output):
    # Cosign versions emit either a JSON array or one envelope per line.
    try:
        value = json.loads(output)
        return value if isinstance(value, list) else [value]
    except json.JSONDecodeError:
        return [json.loads(line) for line in output.splitlines() if line.strip()]


def bundle(reference, source, identity, destination):
    repository, separator, digest = reference.partition("@")
    if not separator or not re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
        raise ValueError("Model reference must use a digest")
    if not re.fullmatch(r"[0-9a-f]{40}", source):
        raise ValueError("Source must be a full Git commit")
    if destination.exists():
        raise ValueError("Bundle destination must not already exist")
    trust = ("--certificate-identity", identity, "--certificate-oidc-issuer",
             "https://token.actions.githubusercontent.com")
    # Never accept an unsigned artifact, a different signer, or missing attestation.
    signature = command("cosign", "verify", *trust, reference)
    verified = command("cosign", "verify-attestation", *trust, "--type", "cyclonedx", reference)
    candidates = []
    for envelope in envelopes(verified):
        statement = json.loads(base64.b64decode(envelope["payload"], validate=True))
        if not any(s.get("digest", {}).get("sha256") == digest.removeprefix("sha256:")
                   for s in statement["subject"]):
            continue
        bom = statement["predicate"]
        properties = {p["name"]: p["value"] for p in bom["metadata"]["component"]["properties"]}
        if properties.get("source_commit") == source and properties.get("evaluation_passed") == "true":
            candidates.append((bom, properties))
    if len(candidates) != 1:
        raise ValueError("Expected one approved ML-BOM for this source and model")
    bom, properties = candidates[0]
    with tempfile.TemporaryDirectory() as temporary:
        directory = Path(temporary)
        command("oras", "pull", reference, "--output", str(directory))
        required = {"adapter.safetensors", "dataset-manifest.json", "evaluation.json"}
        if {p.name for p in directory.iterdir()} != required or any(
                not p.is_file() or p.is_symlink() for p in directory.iterdir()):
            raise ValueError("Unexpected model artifact contents")
        model_hash = hashlib.sha256((directory / "adapter.safetensors").read_bytes()).hexdigest()
        hashes = bom["metadata"]["component"]["hashes"]
        if {"alg": "SHA-256", "content": model_hash} not in hashes:
            raise ValueError("Weights do not match the attested ML-BOM")
        manifest = json.loads((directory / "dataset-manifest.json").read_text())
        manifest_hash = hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()
        if manifest_hash != properties["dataset_manifest_sha256"]:
            raise ValueError("Dataset manifest does not match the attested ML-BOM")
        if json.loads((directory / "evaluation.json").read_text())["passed"] is not True:
            raise ValueError("Evaluation did not pass")
        (directory / "mlbom.cdx.json").write_text(json.dumps(bom, indent=2) + "\n")
        receipt = {"model_digest": digest, "source_commit": source, "signer": identity,
                   "files": {name: hashlib.sha256((directory / name).read_bytes()).hexdigest()
                             for name in sorted(required | {"mlbom.cdx.json"})}}
        (directory / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
        # Preserve verifier output for inspection; runtime trust comes from image admission.
        (directory / "signature.json").write_text(signature)
        (directory / "attestation.json").write_text(verified)
        shutil.copytree(directory, destination)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", required=True)
    parser.add_argument("--source", required=True)
    parser.add_argument("--identity", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    bundle(args.reference, args.source, args.identity, args.out)
