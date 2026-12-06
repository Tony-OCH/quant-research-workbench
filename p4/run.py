"""Project 4 pipeline: freeze the evidence, then build charts and the PDF.

    python run.py            # analysis + charts + report
    python run.py --no-report

Only the committed snapshots in ``data/seed`` are read; refresh them with
``python scripts/acquire_market.py`` when a new trading week is published.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from marketlab import data as D          # noqa: E402
from marketlab import research as R      # noqa: E402

OUTPUT = ROOT / "output"
FIGURES = OUTPUT / "figures"


def _write(frame, name: str) -> None:
    path = OUTPUT / name
    frame.to_csv(path, index=False, encoding="utf-8-sig")
    print(f"  wrote {name}: {len(frame)} rows")


def build_evidence() -> dict:
    config = D.load_config()
    index = D.load_index()
    breadth = D.load_breadth()
    sector_daily = D.load_sector_daily()

    print("[1/6] index performance")
    performance = R.index_performance(index)
    paths = R.index_paths(index)
    weekly = R.weekly_returns(index)

    print("[2/6] breadth and cross-section")
    breadth_stats = R.breadth_summary(breadth)
    start_snap = D.load_snapshot(config["snapshot_dates"][0])
    end_snap = D.load_snapshot(config["snapshot_dates"][-1])
    damage = R.stock_damage(start_snap, end_snap)
    sectors = R.sector_performance(sector_daily)

    print("[3/6] valuation, flows, global")
    valuation = R.valuation_summary(D.load_index_valuation())
    flows = R.flow_summary(D.load_margin(), D.load_northbound(), D.load_etf_shares(),
                           D.load_us_yields(), D.load_shibor(), D.load_fx())
    global_table = R.global_summary(D.load_global(), index)

    print("[4/6] event study")
    events = D.load_events()
    event_table = R.event_study(index, sector_daily, events)

    print("[5/6] SDE inference")
    sde = R.sde_analysis(index)

    print("[6/6] Q3 case study")
    case = R.case_study(D.load_case_stocks(), config)
    checks = R.integrity_checks(index, breadth, case, config)

    OUTPUT.mkdir(exist_ok=True)
    FIGURES.mkdir(exist_ok=True)
    _write(performance, "index_performance.csv")
    _write(paths, "index_paths.csv")
    _write(weekly, "weekly_returns.csv")
    _write(damage["returns"], "stock_returns.csv")
    _write(damage["buckets"], "cap_buckets.csv")
    _write(damage["sectors"], "sector_contribution.csv")
    _write(sectors, "sector_performance.csv")
    _write(valuation, "valuation_summary.csv")
    _write(global_table, "global_summary.csv")
    _write(event_table, "event_study.csv")
    _write(sde["estimates"], "sde_estimates.csv")
    _write(sde["rolling"], "sde_rolling.csv")
    _write(sde["windows"], "sde_windows.csv")
    _write(case["strategies"], "case_strategies.csv")
    _write(case["curve"], "case_curve.csv")

    summary = {
        "meta": {
            "project": config["project"],
            "as_of": config["as_of"],
            "window_start": config["window_start"],
            "data_source": D.load_metadata().get("source", "Tushare Pro"),
            "n_sources": len(D.load_sources()),
            "events": int(len(events)),
        },
        "q1": {
            "indices": performance.to_dict(orient="records"),
            "breadth": breadth_stats,
            "damage": damage["overall"],
            "cap_buckets": damage["buckets"].to_dict(orient="records"),
            "sector_contribution": damage["sectors"].to_dict(orient="records"),
            "sectors": sectors.to_dict(orient="records"),
            "valuation": valuation.to_dict(orient="records"),
            "flows": flows,
            "global": global_table.to_dict(orient="records"),
            "events": event_table.to_dict(orient="records"),
        },
        "q2": {
            "estimates": sde["estimates"].to_dict(orient="records"),
            "windows": sde["windows"].to_dict(orient="records"),
            "simulation": sde["simulation"],
        },
        "q3": {
            "trade": case["trade"],
            "strategies": case["strategies"].to_dict(orient="records"),
            "peak_equity": case["peak_equity"],
            "peak_gain": case["peak_gain"],
        },
        "checks": checks,
    }
    payload = json.loads(json.dumps(R._jsonable(summary), ensure_ascii=False, default=str))
    (OUTPUT / "summary.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUTPUT / "checks.json").write_text(json.dumps(R._jsonable(checks), ensure_ascii=False, indent=2),
                                        encoding="utf-8")
    print("  wrote summary.json / checks.json:",
          "checks passed" if checks["passed"] else "CHECKS FAILED")
    return {"summary": payload, "performance": performance, "paths": paths, "sectors": sectors,
            "valuation": valuation, "events": event_table, "sde": sde, "case": case,
            "breadth": breadth_stats, "breadth_daily": breadth, "global": global_table,
            "flows": flows, "damage": damage}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-report", action="store_true")
    parser.add_argument("--no-charts", action="store_true")
    args = parser.parse_args()

    evidence = build_evidence()
    if not args.no_charts:
        from marketlab import charts
        charts.build_all(evidence, FIGURES)
        print(f"  charts -> {FIGURES}")
    if not args.no_report:
        from marketlab import report
        report.build(evidence, OUTPUT / "research_report_p4.pdf")
        print(f"  report -> {OUTPUT / 'research_report_p4.pdf'}")


if __name__ == "__main__":
    main()
