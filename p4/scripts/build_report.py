"""Rebuild only the charts and PDF from the frozen evidence."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import run  # noqa: E402
from marketlab import charts, report  # noqa: E402


def main() -> None:
    evidence = run.build_evidence()
    figures = ROOT / "output" / "figures"
    charts.build_all(evidence, figures)
    report.build(evidence, ROOT / "output" / "research_report_p4.pdf")
    print("rebuilt:", ROOT / "output" / "research_report_p4.pdf")


if __name__ == "__main__":
    main()
