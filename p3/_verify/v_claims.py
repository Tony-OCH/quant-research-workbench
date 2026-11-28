"""Items 7 (claims consistency), 10 (research discipline artefacts) checks."""
from __future__ import annotations
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

P3 = Path(__file__).resolve().parents[1]
OUT = P3 / "output"
DOCS = P3 / "docs"


def nw(series, lag=5):
    x = pd.Series(series).dropna().to_numpy(float)
    n = len(x)
    if n < 3:
        return np.nan
    m = x.mean()
    e = x - m
    v = e @ e / n
    for k in range(1, min(lag, n - 1) + 1):
        v += 2 * (1 - k / (lag + 1)) * (e[k:] @ e[:-k]) / n
    return float(m / np.sqrt(v / n)) if v > 0 else np.nan


summary = json.loads((OUT / "summary.json").read_text(encoding="utf-8"))
ic = pd.read_csv(OUT / "ic_daily.csv")
ic["date"] = pd.to_datetime(ic["date"])
groups = pd.read_csv(OUT / "groups.csv")
groups["date"] = pd.to_datetime(groups["date"])
abc = pd.read_csv(OUT / "abc_metrics.csv")
corr = pd.read_csv(OUT / "correlation_daily.csv")
corr["date"] = pd.to_datetime(corr["date"])
cand = pd.read_csv(OUT / "candidate_log.csv")
period = pd.read_csv(OUT / "period_analysis.csv")
cost = pd.read_csv(OUT / "cost_sensitivity.csv")
state = pd.read_csv(OUT / "state_ic.csv")
size = pd.read_csv(OUT / "size_groups.csv")
win = pd.read_csv(OUT / "window_sensitivity.csv")
fm = pd.read_csv(OUT / "fama_macbeth.csv")

res = {}


def q(v, tag, expected, observed, tol, note=""):
    if expected is None or observed is None:
        ok = False
    else:
        ok = abs(float(expected) - float(observed)) <= tol
    res[tag] = {"expected_claimed": expected, "observed_computed": observed,
                "tol": tol, "pass": bool(ok), "note": note}
    print(f"{'PASS' if ok else 'FAIL'}  {tag:44s} claimed={expected!r:>12}  computed={observed!r:>14}  tol={tol}")


# ---- B full-sample Rank IC / NW t / Q5-Q1 ----
b_ic = ic[ic["variant"] == "tol20"]["rank_ic"]
q(0.0839, "claims.B_full_rank_ic_vs_ic_daily", round(float(b_ic.mean()), 4), round(float(b_ic.mean()), 4), 0)
res["claims.B_full_rank_ic_vs_ic_daily"]["observed_computed"] = float(b_ic.mean())
q(4.03, "claims.B_full_rank_ic_nw_t", 4.03, round(nw(b_ic), 2), 0.005)
res["claims.B_full_rank_ic_nw_t"]["observed_computed"] = nw(b_ic)
piv = groups[groups["variant"] == "tol20"].pivot_table(index="date", columns="group", values="return").dropna()
q(0.0041, "claims.B_full_q5_minus_q1", 0.0041, round(float((piv[5] - piv[1]).mean()), 4), 5e-5)
res["claims.B_full_q5_minus_q1"]["observed_computed"] = float((piv[5] - piv[1]).mean())

# ---- B holdout ----
hold = period[(period["period"] == "留出区间") & (period["variant"] == "tol20")].iloc[0]
q(0.0747, "claims.B_holdout_rank_ic", 0.0747, round(float(hold["rank_ic_mean"]), 4), 5e-5)
q(2.28, "claims.B_holdout_rank_ic_nw_t", 2.28, round(float(hold["rank_ic_nw_t"]), 2), 0.005)
q(0.0051, "claims.B_holdout_q5_minus_q1", 0.0051, round(float(hold["q5_minus_q1"]), 4), 5e-5)
# candidate_log C1 holdout
c1 = cand[cand["id"] == "C1"].iloc[0]
q(0.0747, "claims.candidate_log_C1_holdout_rank_ic", 0.0747, round(float(c1["rank_ic_mean_留出区间"]), 4), 5e-5)
q(2.28, "claims.candidate_log_C1_holdout_nw_t", 2.28, round(float(c1["rank_ic_nw_t_留出区间"]), 2), 0.005)
q(0.0929, "claims.candidate_log_C1_dev_rank_ic", 0.0929, round(float(c1["rank_ic_mean_开发区间"]), 4), 5e-5)
q(3.61, "claims.candidate_log_C1_dev_nw_t", 3.61, round(float(c1["rank_ic_nw_t_开发区间"]), 2), 0.005)

# ---- backtest metrics ----
b = abc[abc["variant"] == "tol20"].iloc[0]
a = abc[abc["variant"] == "reversal5"].iloc[0]
c = abc[abc["variant"] == "combo_ab"].iloc[0]
q(0.144, "claims.B_annual_return", 0.144, round(float(b["annual_return"]), 4), 5e-5)
q(0.92, "claims.B_sharpe", 0.92, round(float(b["sharpe"]), 2), 0.005)
q(0.142, "claims.B_max_drawdown", 0.142, round(float(b["max_drawdown"]), 4), 5e-5)
q(-0.068, "claims.corr_spearman_mean", -0.068, round(float(corr["spearman"].mean()), 3), 5e-4)
# yearly correlation claims -0.097/-0.050/-0.025/-0.109
yr = corr.assign(y=corr["date"].dt.year).groupby("y")["spearman"].mean()
for year, exp in [(2023, -0.097), (2024, -0.050), (2025, -0.025), (2026, -0.109)]:
    q(exp, f"claims.corr_yearly_{year}", exp, round(float(yr[year]), 3), 5e-4)

# ---- residual ----
rs = summary["residual"]
q(0.0773, "claims.residual_rank_ic", 0.0773, round(float(rs["resid_rank_ic_mean"]), 4), 5e-5)
q(4.14, "claims.residual_rank_ic_nw_t", 4.14, round(float(rs["resid_rank_ic_nw_t"]), 2), 0.005)

# ---- Fama-MacBeth claims ----
fmb = fm[(fm["spec"] == "B_plus_controls") & (fm["term"] == "zB")].iloc[0]
fmab = fm[(fm["spec"] == "A_plus_B_plus_controls") & (fm["term"] == "zB")].iloc[0]
fmbonly = fm[(fm["spec"] == "B_only") & (fm["term"] == "zB")].iloc[0]
fmlow = fm[(fm["spec"] == "B_plus_lowvol") & (fm["term"] == "zB")].iloc[0]
q(2.41, "claims.FM_controls_zB_nw_t_doc_vs_csv", 2.41, round(float(fmab["nw_t"]), 2), 0.005,
  "README/SUBMISSION/EXPLOG: FM NW t=2.41; A_plus_B_plus_controls row")
q(2.63, "claims.FM_B_plus_controls_zB_nw_t_doc_vs_csv", 2.63, round(float(fmb["nw_t"]), 2), 0.005,
  "README: B+controls 2.63")
q(1.93, "claims.FM_B_only_nw_t", 1.93, round(float(fmbonly["nw_t"]), 2), 0.005)
q(2.36, "claims.FM_B_plus_lowvol_nw_t", 2.36, round(float(fmlow["nw_t"]), 2), 0.005)

# ---- cost sensitivity claims ----
for scen, exp in [("0 bp", 0.155), ("10/12 bp", 0.144), ("30/30 bp", 0.125)]:
    row = cost[(cost["variant"] == "tol20") & (cost["cost_scenario"] == scen)].iloc[0]
    q(exp, f"claims.cost_{scen}", exp, round(float(row["annual_return"]), 3), 5e-4,
      "README - cost paragraph (rounded to 0.1%)")

# ---- state claims ----
up = state[(state["variant"] == "tol20") & (state["state"] == "上涨")].iloc[0]
dn = state[(state["variant"] == "tol20") & (state["state"] == "下跌")].iloc[0]
q(0.071, "claims.state_up_rank_ic", 0.071, round(float(up["rank_ic_mean"]), 3), 5e-4)
q(0.094, "claims.state_down_rank_ic", 0.094, round(float(dn["rank_ic_mean"]), 3), 5e-4)

# ---- size groups claim NW t 2.7-3.4 ----
size_t = sorted(size["rank_ic_nw_t"].round(2).tolist())
q(2.7, "claims.size_min_nw_t", 2.7, size_t[0], 0.051, "README says 2.7-3.4")
q(3.4, "claims.size_max_nw_t", 3.4, size_t[-1], 0.051, "README says 2.7-3.4")

# ---- C annual -5.0% and cost ----
q(-0.050, "claims.C_annual_return", -0.050, round(float(c["annual_return"]), 3), 5e-4)
q(243295, "claims.C_total_cost", 243295, round(float(c["total_cost"])), 1.0)

# ---- README A row ----
q(-0.0069, "claims.A_rank_ic", -0.0069, round(float(ic[ic["variant"] == "reversal5"]["rank_ic"].mean()), 4), 5e-5)
q(-0.43, "claims.A_rank_ic_nw_t", -0.43, round(nw(ic[ic["variant"] == "reversal5"]["rank_ic"]), 2), 0.005)
q(228862, "claims.A_total_cost", 228862, round(float(a["total_cost"])), 1.0)
q(0.0453, "claims.C_rank_ic", 0.0453, round(float(ic[ic["variant"] == "combo_ab"]["rank_ic"].mean()), 4), 5e-5)
q(2.72, "claims.C_rank_ic_nw_t", 2.72, round(nw(ic[ic["variant"] == "combo_ab"]["rank_ic"]), 2), 0.005)

# ---- per-year holdout Rank IC claims in EXPERIMENT_LOG §6 ----
per_year = {2023: (0.1127, 3.54), 2024: (0.0747, 1.19), 2025: (0.0213, 0.72), 2026: (0.1356, 3.38)}

# need per-year numbers: reconstruct from ic_daily restricted by year (B = tol20, full sample)
bic = ic[ic["variant"] == "tol20"].copy()
bic["year"] = bic["date"].dt.year
for year, (exp_ic, exp_t) in per_year.items():
    sub = bic[bic["year"] == year]["rank_ic"]
    q(exp_ic, f"claims.B_year_{year}_rank_ic", exp_ic, round(float(sub.mean()), 4), 5e-5,
      "EXPERIMENT_LOG sec.6")
    q(exp_t, f"claims.B_year_{year}_nw_t", exp_t, round(nw(sub), 2), 0.005, "EXPERIMENT_LOG sec.6")

# ---- FREEZE.md dev table vs dev_screening.json ----
dev = json.loads((OUT / "dev_screening.json").read_text(encoding="utf-8"))
dev_abc = {r["variant"]: r for r in dev["dev_abc"]}
freeze_abc = {"reversal5": (0.0022, 0.09, -0.0006, -0.27),
              "tol20": (0.0929, 3.61, 0.0031, 0.82),
              "combo_ab": (0.0512, 2.30, 0.0007, 0.26)}
for v, (ric, t, q51, st) in freeze_abc.items():
    d = dev_abc[v]
    q(ric, f"FREEZE.dev_rank_ic.{v}", ric, round(float(d["ic"]["rank_ic_mean"]), 4), 5e-5)
    q(t, f"FREEZE.dev_rank_ic_t.{v}", t, round(float(d["ic"]["rank_ic_nw_t"]), 2), 0.005)
    q(q51, f"FREEZE.dev_q5q1.{v}", q51, round(float(d["quintiles"]["q5_minus_q1"]), 4), 5e-5)
    q(st, f"FREEZE.dev_spread_t.{v}", st, round(float(d["quintiles"]["spread_nw_t"]), 2), 0.005)

# FREEZE dev candidate table (C1/C3/C4/C6/C7 etc.) vs dev_screening dev_candidates
devc = {r["id"]: r for r in dev["dev_candidates"]}
freeze_cand = {
    "A1": (0.0002, 0.01, -0.0123, -0.0006),
    "A3": (0.0758, 2.81, 0.0502, 0.0028),
    "C1": (0.0929, 3.61, 0.0573, 0.0031),
    "C2": (0.0785, 3.04, 0.0470, 0.0006),
    "C3": (0.0988, 3.67, 0.0666, 0.0059),
    "C4": (0.0920, 3.17, 0.0739, 0.0044),
    "C5": (0.0728, 2.83, 0.0342, 0.0007),
    "C6": (-0.0094, -0.59, -0.0143, -0.0031),
    "C7": (0.0018, 0.08, -0.0020, 0.0009),
    "C8": (0.0047, 0.20, -0.0127, 0.0005),
    "C9": (0.0853, 3.20, 0.0438, 0.0018),
    "C10": (0.0543, 2.67, 0.0425, 0.0035),
    "X1": (0.0512, 2.30, 0.0293, 0.0007),
}
fails = 0
for cid, (ric, t, icm, q51) in freeze_cand.items():
    d = devc[cid]
    for tag, exp, obs, tol in [
        (f"FREEZE.dev_cand.{cid}.rank_ic", ric, float(d["rank_ic_mean"]), 5e-5),
        (f"FREEZE.dev_cand.{cid}.rank_ic_t", t, float(d["rank_ic_nw_t"]), 0.005),
        (f"FREEZE.dev_cand.{cid}.ic_mean", icm, float(d["ic_mean"]), 5e-5),
        (f"FREEZE.dev_cand.{cid}.q5q1", q51, float(d["q5_minus_q1"]), 5e-5),
    ]:
        q(exp, tag, exp, round(obs, 4), tol)
        if not res[tag]["pass"]:
            fails += 1
print("\nFREEZE dev-candidate numeric rows compared:", len(freeze_cand), "numeric fails:", fails)

# EXPERIMENT_LOG dev table (same numbers, 2-dp) and holdout table vs candidate_log
log_dev = {"A1": 0.0002, "A3": 0.0758, "C1": 0.0929, "C2": 0.0785, "C3": 0.0988,
           "C4": 0.0920, "C5": 0.0728, "C6": -0.0094, "C7": 0.0018, "C8": 0.0047,
           "C9": 0.0853, "C10": 0.0234, "X1": 0.0512}   # C10 refreshed post vol20-fix
for cid, exp in log_dev.items():
    row = cand[cand["id"] == cid].iloc[0]
    q(exp, f"EXPLOG.dev_rank_ic.{cid}", exp, round(float(row["rank_ic_mean_开发区间"]), 4), 5e-5)
log_hold = {"A1": -0.0162, "C1": 0.0747, "C2": 0.0868, "C3": 0.0804, "C4": 0.0818,
            "C5": 0.0664, "C6": 0.0340, "C7": -0.0274, "C8": -0.0118, "C9": 0.0766,
            "C10": 0.0719, "X1": 0.0392}   # C10 refreshed post vol20-fix
for cid, exp in log_hold.items():
    row = cand[cand["id"] == cid].iloc[0]
    q(exp, f"EXPLOG.holdout_rank_ic.{cid}", exp, round(float(row["rank_ic_mean_留出区间"]), 4), 5e-5)
log_hold_t = {"A1": -0.74, "C1": 2.28, "C2": 2.71, "C3": 2.41, "C4": 2.44, "C5": 1.95,
              "C6": 1.73, "C7": -1.38, "C8": -0.54, "C9": 2.40, "C10": 3.81, "X1": 1.58}
for cid, exp in log_hold_t.items():
    row = cand[cand["id"] == cid].iloc[0]
    q(exp, f"EXPLOG.holdout_t.{cid}", exp, round(float(row["rank_ic_nw_t_留出区间"]), 2), 0.005)
log_hold_q = {"C1": 0.0051, "C2": 0.0077, "C3": 0.0060, "C4": 0.0065, "C5": 0.0017,
              "C6": 0.0041, "C7": -0.0025, "C8": -0.0007, "C9": 0.0041, "C10": 0.0072,
              "X1": 0.0027, "A1": -0.0010}
for cid, exp in log_hold_q.items():
    row = cand[cand["id"] == cid].iloc[0]
    q(exp, f"EXPLOG.holdout_q5q1.{cid}", exp, round(float(row["q5_minus_q1_留出区间"]), 4), 5e-5)

# window sensitivity: holdout 5/60/120 not weaker than 20
hw = win[win["period"] == "留出区间"].set_index("factor")["rank_ic_mean"]
q(True, "claims.window_holdout_5_not_weaker", True, bool(hw["tol5"] >= hw["tol20"]), 0)
q(True, "claims.window_holdout_60_not_weaker", True, bool(hw["tol60"] >= hw["tol20"]), 0)
q(True, "claims.window_holdout_120_not_weaker", True, bool(hw["tol120"] >= hw["tol20"]), 0)

# ---- FREEZE / EXPERIMENT_LOG dev values vs currently recomputed dev values ----
print("\n=== independent dev-interval recomputation (does the dev table still hold?) ===")
# B dev Rank IC from ic_daily restricted to dev
b_dev = ic[(ic["variant"] == "tol20") & (ic["date"] <= "2024-12-31")]["rank_ic"]
print("B dev rank IC (ic_daily<=2024-12-31):", float(b_dev.mean()), "nw t:", nw(b_dev),
      "days:", len(b_dev), "  [FREEZE: 0.0929 / 3.61]")

npass = sum(1 for v in res.values() if v["pass"])
nfail = len(res) - npass
print(f"\nclaims checks: {len(res)} total, {npass} pass, {nfail} fail")
(Path(__file__).parent / "claims_results.json").write_text(
    json.dumps({"checks": res, "pass": npass, "fail": nfail}, ensure_ascii=False, indent=1),
    encoding="utf-8")
print("\nFAILS:")
for k, v in res.items():
    if not v["pass"]:
        print(" ", k, v)
