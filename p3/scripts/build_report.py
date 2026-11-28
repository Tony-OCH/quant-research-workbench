"""Regenerate the Project 3 PDF report from saved output artifacts.

    python scripts/build_report.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from quantlab.report import build  # noqa: E402


def main() -> None:
    output = ROOT / "output"
    summary = json.loads((output / "summary.json").read_text(encoding="utf-8"))
    path = build(summary, output / "research_report_p3.pdf")
    print(f"报告已生成：{path}")


if __name__ == "__main__":
    main()
