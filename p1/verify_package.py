"""Verify the SHA-256 inventory of an extracted submission package."""

import hashlib
import json
from pathlib import Path


def main() -> None:
    root = Path(__file__).resolve().parent
    manifest = json.loads((root / "MANIFEST.json").read_text(encoding="utf-8"))
    for entry in manifest["files"]:
        path = root / entry["path"]
        content = path.read_bytes()
        actual = hashlib.sha256(content).hexdigest()
        if actual != entry["sha256"] or len(content) != entry["bytes"]:
            raise SystemExit(f"Mismatch: {entry['path']}")
    print(f"Verified {len(manifest['files'])} files.")


if __name__ == "__main__":
    main()
