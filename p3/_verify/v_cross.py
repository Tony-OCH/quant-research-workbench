"""Cross-artifact consistency: summary.json vs CSVs vs checks.json."""
from __future__ import annotations
import json
from pathlib import Path

import numpy as np
import pandas as pd

P3 = Path(__file__).resolve().parents[1]
OUT = P3 / "output"
res = {}


def chk(tag, expected, observed, tol):
    ok = expected is not None and observed is not None and abs(float(expected) - float(observed)) <= tol
    res[tag] = {"summary": expected, "csv": observed, "tol": tol, "pass": bool(ok)}
    print(f"{'PASS' if ok else 'FAIL'} {tag:52s} summary={expected!r:>22} csv={observed!r:>22}")
    return ok


summary = json.loads((OUT / "summary.json").read_text(encoding="utf-8"))
abc = pd.read_csv(OUT / "abc_metrics.csv").set_index("variant")
ic = pd.read_csv(OUT / "ic_daily.csv")
groups = pd.read_csv(OUT / "groups.csv")
fm = pd.read_csv(OUT / "fama_macbeth.csv")
checks = json.loads((OUT / "checks.json").read_text(encoding="utf-8"))

# summary abc vs abc_metrics.csv
for v in ["reversal5", "tol20", "combo_ab"]:
    m = summary["abc"][v]["metrics"]
    for col in ["total_return", "annual_return", "annual_volatility", "sharpe",
                "max_drawdown", "avg_daily_turnover", "total_cost"]:
        chk(f"summary_abc.{v}.{col}", m[col], abc.loc[v, col], 1e-9)

# summary abc ic/quintiles vs ic_daily/groups
for v in ["reversal5", "tol20", "combo_ab"]:
    s = summary["abc"][v]
    chk(f"summary_ic.{v}.rank_ic_mean", s["ic"]["rank_ic_mean"],
        ic[ic["variant"] == v]["rank_ic"].mean(), 1e-12)
    chk(f"summary_ic.{v}.ic_mean", s["ic"]["ic_mean"], ic[ic["variant"] == v]["ic"].mean(), 1e-12)
    piv = groups[groups["variant"] == v].pivot_table(index="date", columns="group",
                                                     values="return").dropna()
    chk(f"summary_quint.{v}.q5_minus_q1", s["quintiles"]["q5_minus_q1"],
        (piv[5] - piv[1]).mean(), 1e-12)
    for g in range(1, 6):
        chk(f"summary_quint.{v}.g{g}", s["quintiles"]["group_returns"][str(g)],
            groups[groups["variant"] == v].groupby("group")["return"].mean()[g], 1e-12)

# summary fama_macbeth vs fama_macbeth.csv
for spec, blk in summary["fama_macbeth"].items():
    sub = fm[fm["spec"] == spec]
    for term in blk["terms"]:
        row = sub[sub["term"] == term["term"]]
        if row.empty:
            res[f"summary_fm.{spec}.{term['term']}"] = {"pass": False, "note": "missing in csv"}
            print("FAIL summary_fm missing", spec, term["term"])
            continue
        row = row.iloc[0]
        chk(f"summary_fm.{spec}.{term['term']}.mean", term["mean"], row["mean"], 1e-12)
        chk(f"summary_fm.{spec}.{term['term']}.nw_t", term["nw_t"], row["nw_t"], 1e-12)
    chk(f"summary_fm.{spec}.days", blk["days"], sub["days"].iloc[0], 0)
    chk(f"summary_fm.{spec}.avg_r2", blk["avg_r2"], sub["avg_r2"].iloc[0], 1e-12)

# checks.json internal consistency + pass flag
res["checks_passed"] = {"value": checks.get("passed"), "pass": bool(checks.get("passed"))}
print("checks.json passed:", checks.get("passed"))
la = checks["lookahead"]
print("checks lookahead cutoff:", la["cutoff"], "max diffs:", la["max_abs_diff_by_factor"],
      "rows:", la["rows_compared"])
res["checks_lookahead_max"] = {"value": max(la["max_abs_diff_by_factor"].values()),
                               "pass": max(la["max_abs_diff_by_factor"].values()) < 1e-10}
print("checks hand_calculation:", [(h["asset"], h["date"], h["abs_diff"], h["pass"])
                                   for h in checks["hand_calculation"]])
print("checks label:", checks["label"], "combo:", checks["combo"], "determinism:", checks["determinism"])
res["checks_label"] = checks["label"]
res["checks_combo"] = checks["combo"]
res["checks_determinism"] = checks["determinism"]
res["checks_data"] = checks["data"]
res["checks_coverage_pass"] = {"value": checks["coverage"]["pass"],
                               "pass": bool(checks["coverage"]["pass"])}
res["checks_common_sample"] = checks["common_sample"]

# runner sanity: delivered run_full.log existence + no traceback
log = (OUT / "run_full.log").read_text(encoding="utf-8", errors="replace")
res["run_log_has_traceback"] = {"value": "Traceback" in log, "pass": "Traceback" not in log}
res["run_log_tail"] = log.strip().splitlines()[-3:]

npass = sum(1 for v in res.values() if isinstance(v, dict) and v.get("pass"))
nfail = sum(1 for v in res.values() if isinstance(v, dict) and v.get("pass") is False)
print(f"\ncross checks: pass={npass} fail={nfail} (non-check entries excluded)")
(Path(__file__).parent / "cross_results.json").write_text(
    json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
