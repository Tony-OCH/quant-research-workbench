"""Build the offline Project 3 submission zip with a SHA-256 manifest."""
from __future__ import annotations

import hashlib
import json
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "output"
ARCHIVE = OUTPUT / "p3_submission.zip"

INCLUDE = [
    "README.md", "SUBMISSION.md", "INTEGRATION.md", "USER_GUIDE.md",
    "ARCHITECTURE.md", "requirements.txt", "runtime.txt", "packages.txt",
    "run.py", "app.py", "acquire_turnover.py", "verify_package.py",
    ".gitignore", ".streamlit/config.toml",
]
INCLUDE_DIRS = ["quantlab", "scripts", "tests", "config", "docs", "data/seed", "output"]
EXCLUDE_DIRS = {"__pycache__", ".venv", "raw", "processed"}
EXCLUDE_SUFFIX = {".pyc", ".tmp", ".log"}
EXCLUDE_NAMES = {"p3_submission.zip", "run_full.log", "dev_screening.json"}
EXCLUDE_PATTERNS = ("_eda_",)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def iter_files():
    for name in INCLUDE:
        path = ROOT / name
        if path.exists():
            yield path
    for directory in INCLUDE_DIRS:
        base = ROOT / directory
        if not base.exists():
            continue
        for path in sorted(base.rglob("*")):
            if not path.is_file():
                continue
            relative = path.relative_to(ROOT)
            if any(part in EXCLUDE_DIRS for part in relative.parts):
                continue
            if path.suffix in EXCLUDE_SUFFIX or path.name in EXCLUDE_NAMES:
                continue
            if any(pattern in path.name for pattern in EXCLUDE_PATTERNS):
                continue
            yield path


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    files = sorted(set(iter_files()))
    manifest = {
        "package": "CF2026 Project 3 submission",
        "built_at_utc": datetime.now(timezone.utc).isoformat(),
        "python": "3.12+",
        "entry": "python run.py",
        "files": [],
    }
    with zipfile.ZipFile(ARCHIVE, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in files:
            relative = path.relative_to(ROOT).as_posix()
            archive.write(path, relative)
            manifest["files"].append({"path": relative, "bytes": path.stat().st_size,
                                      "sha256": sha256(path)})
        archive.writestr("MANIFEST.json", json.dumps(manifest, ensure_ascii=False, indent=2))
    print(f"已生成 {ARCHIVE}（{len(manifest['files'])} 个文件，"
          f"{ARCHIVE.stat().st_size / 1024 / 1024:.1f} MB）")


if __name__ == "__main__":
    main()
