"""Dataset manifest: the hashes that tie a model back to the data that shaped it."""
import hashlib
import json
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
MANIFEST = DATA_DIR / "manifest.json"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(data_dir: Path = DATA_DIR) -> dict:
    files = []
    for path in sorted(data_dir.glob("*.jsonl")):
        files.append({
            "path": path.name,
            "sha256": sha256(path),
            "bytes": path.stat().st_size,
            "records": sum(1 for line in path.read_text().splitlines() if line.strip()),
        })
    return {"schema": "dataset-manifest/v1", "files": files}


def digest(manifest: dict) -> str:
    """Stable hash of the manifest itself; recorded in the model and the ML-BOM."""
    return hashlib.sha256(json.dumps(manifest, sort_keys=True).encode()).hexdigest()


def verify(data_dir: Path = DATA_DIR, manifest_path: Path = MANIFEST) -> dict:
    """Fail if the data on disk is not exactly what the committed manifest describes."""
    recorded = json.loads(manifest_path.read_text())
    actual = build(data_dir)
    if recorded != actual:
        raise SystemExit("Dataset does not match data/manifest.json. "
                         "Review the change, then run: python -m modelsec.manifest")
    return recorded


if __name__ == "__main__":
    MANIFEST.write_text(json.dumps(build(), indent=2) + "\n")
    print(f"wrote {MANIFEST}")
