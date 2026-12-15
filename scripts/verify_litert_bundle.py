"""Verify local model files against a trusted SHA-256 manifest before inference.
Usage: python scripts/verify_litert_bundle.py ROOT MANIFEST
Manifest format: JSON object mapping relative file paths to SHA-256 hex strings.
Convert upstream manifests to this format explicitly; never trust an unverified manifest.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path

def verify(root, manifest):
    root = Path(root).resolve()
    entries = json.loads(Path(manifest).read_text())
    if not isinstance(entries, dict) or not entries:
        raise ValueError("Expected nonempty path-to-SHA256 mapping")
    total = 0
    for name, expected in sorted(entries.items()):
        if not isinstance(expected, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", expected):
            raise ValueError(f"Invalid digest: {name}")
        relative = Path(name)
        path = (root / relative).resolve()
        if relative.is_absolute() or not path.is_relative_to(root) or not path.is_file():
            raise ValueError(f"Missing or unsafe path: {name}")
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
        if digest.hexdigest() != expected.lower():
            raise ValueError(f"Checksum mismatch: {name}")
        total += path.stat().st_size
    return {"verified_files": len(entries), "bytes": total}

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root")
    parser.add_argument("manifest")
    args = parser.parse_args()
    print(json.dumps(verify(args.root, args.manifest)))
