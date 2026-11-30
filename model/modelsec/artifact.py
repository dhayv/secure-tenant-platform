"""Artifact gate: only safe formats leave the build, and anything else is scanned."""
import subprocess
import sys
from pathlib import Path

from safetensors import safe_open

# Weights must be safetensors. Pickle-based formats can execute code on load.
ALLOWED_SUFFIXES = {".safetensors", ".json"}


def check_formats(directory: Path) -> None:
    rejected = [p.name for p in directory.rglob("*") if p.is_file() and p.suffix not in ALLOWED_SUFFIXES]
    if rejected:
        raise SystemExit(f"Artifact gate: disallowed file types {rejected}; weights must be .safetensors")
    for path in directory.rglob("*.safetensors"):
        with safe_open(str(path), framework="np") as handle:  # parses the header only
            if not list(handle.keys()):
                raise SystemExit(f"Artifact gate: {path.name} contains no tensors")


def modelscan(directory: Path) -> int:
    """Run ModelScan. Exit 0 is clean; 3 means nothing in a format it scans (it
    scans code-capable formats such as pickle and HDF5, not safetensors)."""
    code = subprocess.run([sys.executable, "-m", "modelscan.cli", "-p", str(directory)],
                          capture_output=True, text=True).returncode
    if code == 1:
        raise SystemExit("Artifact gate: ModelScan found unsafe operators in a model file")
    if code not in (0, 3):
        raise SystemExit(f"Artifact gate: ModelScan failed with exit code {code}")
    return code


def gate(directory: Path) -> int:
    check_formats(directory)
    return modelscan(directory)
