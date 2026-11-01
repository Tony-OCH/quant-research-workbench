from __future__ import annotations

import hashlib
import json
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "output" / "CF2026_Project2_Submission.zip"
PACKAGE_ROOT = "CF2026_Project2_Submission"

FILES = [
    ".streamlit/config.toml",
    "acquire_data.py",
    "app.py",
    "ARCHITECTURE.md",
    "CF2026_Project2.pdf",
    "DATA_DICTIONARY.md",
    "packages.txt",
    "README.md",
    "REPLICATION_PROTOCOL.md",
    "reproduce.py",
    "requirements.txt",
    "runtime.txt",
    "SUBMISSION.md",
    "SUBMISSION_PACKAGE_README.md",
    "the-hedging-cost-of-forgetting-the-exchange-rate.pdf",
    "USER_GUIDE.md",
    "fxhedge/__init__.py",
    "fxhedge/data.py",
    "fxhedge/model.py",
    "scripts/build_report.py",
    "scripts/build_submission.py",
    "tests/test_fxhedge.py",
    "data/raw/equity_local.csv",
    "data/raw/eurusd_dbnomics.json",
    "data/raw/gold_usd.csv",
    "data/seed/market_daily.csv",
    "data/seed/metadata.json",
    "output/pdf/CF2026_Project2_Replication_Report.pdf",
    "results/controlled_extension.csv",
    "results/core_comparison.csv",
    "results/core_comparison.png",
    "results/data_quality.csv",
    "results/optimal_weights.csv",
    "results/rolling_backtest.csv",
    "results/rolling_wealth.png",
    "results/rolling_weights_104w.csv",
    "results/rolling_weights_156w.csv",
    "results/summary.json",
    "results/weekly_prices.csv",
    "results/weekly_returns.csv",
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def build() -> Path:
    paths = [ROOT / relative for relative in FILES]
    missing = [str(path.relative_to(ROOT)) for path in paths if not path.is_file()]
    if missing:
        raise FileNotFoundError("Missing required submission files: " + ", ".join(missing))

    manifest = {
        "package": PACKAGE_ROOT,
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "file_count": len(paths),
        "files": [
            {
                "path": path.relative_to(ROOT).as_posix(),
                "bytes": path.stat().st_size,
                "sha256": sha256(path),
            }
            for path in paths
        ],
    }

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=OUTPUT.parent, suffix=".zip", delete=False) as temp:
        temporary_output = Path(temp.name)
    try:
        with zipfile.ZipFile(temporary_output, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
            for path in paths:
                relative = path.relative_to(ROOT).as_posix()
                archive.write(path, f"{PACKAGE_ROOT}/{relative}")
            archive.writestr(
                f"{PACKAGE_ROOT}/MANIFEST.json",
                json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8"),
            )
        temporary_output.replace(OUTPUT)
    finally:
        temporary_output.unlink(missing_ok=True)
    return OUTPUT


if __name__ == "__main__":
    result = build()
    print(f"Submission package: {result}")
    print(f"Size: {result.stat().st_size:,} bytes")
