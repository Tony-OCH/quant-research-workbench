"""Create a minimal offline submission, excluding secrets and mutable raw caches."""

import hashlib
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = [
    "README.md", "SUBMISSION.md", "DATA_DICTIONARY.md", "ARCHITECTURE.md", "USER_GUIDE.md",
    "requirements.txt", "runtime.txt", "packages.txt", "app.py", "run.py",
    "verify_package.py", "scripts/build_submission.py", "quantlab/__init__.py", "quantlab/auth.py",
    "quantlab/data.py", "quantlab/research.py", "quantlab/report.py",
    "tests/test_pipeline.py", "data/seed/metadata.json", "data/seed/tushare_daily.csv",
    "output/research_report.pdf", "output/summary.json", "output/nav.csv",
    "output/trades.csv", "output/positions.csv", "output/ic.csv", "output/groups.csv",
]


def main() -> None:
    archive = ROOT / "output" / "quant_project1_submission.zip"
    entries = []
    for name in FILES:
        content = (ROOT / name).read_bytes()
        entries.append({"path": name, "bytes": len(content),
                        "sha256": hashlib.sha256(content).hexdigest()})
    manifest = json.dumps({"version": 1, "files": entries}, ensure_ascii=False, indent=2).encode("utf-8")
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
        for name in FILES:
            bundle.write(ROOT / name, name)
        bundle.writestr("MANIFEST.json", manifest)
    print(f"Created {archive} with {len(FILES)} files")


if __name__ == "__main__":
    main()
