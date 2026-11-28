"""Independent red-team verification, items 1-6.

No deliverable file is written. All output goes to p3/_verify/.
Run: C:\\ProgramData\\Anaconda3\\python.exe _verify\\v_core.py
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

P3 = Path(__file__).resolve().parents[1]
OUT = P3 / "output"
SEED = P3 / "data" / "seed"
VER = P3 / "_verify"
sys.path.insert(0, str(P3))

R = {}          # results dict, written to _verify/core_results.json
def rec(key, value):
    R[key] = value
    print(f"[{key}] {value if not isinstance(value, dict) else json.dumps(value, default=str)[:2000]}")

# ---------------------------------------------------------------------------
# Load raw snapshots independently (own pandas code, no quantlab)
# ---------------------------------------------------------------------------
daily = pd.read_csv(SEED / "tushare_daily.csv", dtype={"trade_date": str})
basic = pd.read_csv(SEED / "daily_basic.csv", dtype={"trade_date": str})
basic_meta = json.loads((SEED / "daily_basic_metadata.json").read_text(encoding="utf-8"))
sample = pd.read_csv(OUT / "factor_panel_sample.csv", dtype={"asset": str})
sample["date"] = pd.to_datetime(sample["date"])

daily["date"] = pd.to_datetime(daily["trade_date"], format="%Y%m%d")
basic["date"] = pd.to_datetime(basic["trade_date"], format="%Y%m%d")
for c in ["open", "close", "vol", "adj_factor"]:
    daily[c] = pd.to_numeric(daily[c], errors="coerce")
for c in ["turnover_rate", "turnover_rate_f", "volume_ratio", "float_share",
          "free_share", "circ_mv", "total_mv"]:
    basic[c] = pd.to_numeric(basic[c], errors="coerce")

daily = daily.sort_values(["ts_code", "date"]).reset_index(drop=True)
basic = basic.sort_values(["ts_code", "date"]).reset_index(drop=True)

# adjusted closes exactly as quantlab.data.clean_prices does
ref = daily.groupby("ts_code")["adj_factor"].transform("last")
daily["close_adj"] = daily["close"] * daily["adj_factor"] / ref
daily["open_adj"] = daily["open"] * daily["adj_factor"] / ref

# ===========================================================================
# ITEM 1 - data integrity
# ===========================================================================
sha = hashlib.sha256((SEED / "daily_basic.csv").read_bytes()).hexdigest()
price_keys = set(zip(daily["ts_code"], daily["trade_date"]))
basic_keys = set(zip(basic["ts_code"], basic["trade_date"]))
n_codes = daily["ts_code"].nunique()
n_dates = daily["date"].nunique()
per_code = daily.groupby("ts_code").size()
item1 = {
    "price_rows": int(len(daily)),
    "codes": int(n_codes),
    "dates": int(n_dates),
    "rows_equal_20x945": bool(len(daily) == 20 * 945),
    "per_code_all_945": bool((per_code == 945).all()),
    "basic_rows": int(len(basic)),
    "basic_meta_rows": basic_meta.get("rows"),
    "basic_dup_keys": int(basic.duplicated(["ts_code", "trade_date"]).sum()),
    "keys_exact_match": bool(price_keys == basic_keys),
    "keys_match_pct": float(len(price_keys & basic_keys) / len(price_keys) * 100),
    "turnover_rate_f_nulls": int(basic["turnover_rate_f"].isna().sum()),
    "turnover_rate_f_min": float(basic["turnover_rate_f"].min()),
    "turnover_rate_f_max": float(basic["turnover_rate_f"].max()),
    "turnover_rate_f_all_positive": bool((basic["turnover_rate_f"] > 0).all()),
    "sha256_actual": sha,
    "sha256_metadata": basic_meta.get("sha256"),
    "sha256_match": bool(sha == basic_meta.get("sha256")),
}
# price raw nulls / duplicates
item1["price_dup_keys"] = int(daily.duplicated(["ts_code", "trade_date"]).sum())
item1["price_rows_metadata"] = json.loads((SEED / "metadata.json").read_text())["rows"]
rec("item1_data_integrity", item1)

# ===========================================================================
# ITEM 2 - hand recomputation of tol20 / reversal5 at 3 random points
# ===========================================================================
rng = np.random.default_rng(20261128)
candidates = sample.dropna(subset=["tol20", "reversal5"]).reset_index(drop=True)
picks = candidates.sample(n=3, random_state=20261128).reset_index(drop=True)

close_p = daily.pivot_table(index="date", columns="ts_code", values="close_adj")
turn_p = basic.pivot_table(index="date", columns="ts_code", values="turnover_rate_f")
dates_index = list(close_p.index)
ex = []
for _, row in picks.iterrows():
    asset, day = row["asset"], row["date"]
    i = dates_index.index(day)
    c = close_p[asset]
    # reversal5 = -(C[t]/C[t-5]-1), using the asset's own row positions
    rev = -(c.iloc[i] / c.iloc[i - 5] - 1.0)
    # tol20 = -mean(turnover_rate_f[t-19..t]) inclusive of t
    window = turn_p[asset].iloc[i - 19: i + 1]
    tol = -float(window.mean())
    got = sample[(sample["asset"] == asset) & (sample["date"] == day)].iloc[0]
    ex.append({
        "asset": asset, "date": str(day.date()),
        "reversal5_indep": float(rev), "reversal5_csv": float(got["reversal5"]),
        "reversal5_absdiff": abs(float(rev) - float(got["reversal5"])),
        "tol20_indep": tol, "tol20_csv": float(got["tol20"]),
        "tol20_absdiff": abs(tol - float(got["tol20"])),
        "window_n": int(window.notna().sum()),
        "window_first_date": str(window.index[0].date()), "window_last_date": str(window.index[-1].date()),
    })
maxdiff = max(max(e["reversal5_absdiff"], e["tol20_absdiff"]) for e in ex)
item2 = {"points": ex, "max_abs_diff": maxdiff, "tol": 1e-9, "pass": bool(maxdiff < 1e-9)}
rec("item2_formula", item2)

# ===========================================================================
# ITEM 3 - no look-ahead via quantlab.research.factor_panel
# ===========================================================================
from quantlab.research import factor_panel  # noqa: E402

CUTOFF = pd.Timestamp("2024-06-28")

# build the price frame that factor_panel expects (clean_prices output shape)
prices = daily.rename(columns={"ts_code": "asset"}).copy()
prices["asset"] = prices["asset"].astype(str)
turnover = basic.rename(columns={"ts_code": "asset"}).copy()
turnover["asset"] = turnover["asset"].astype(str)

base = factor_panel(prices, turnover)

p_shaken = prices.copy()
mask_p = p_shaken["date"] > CUTOFF
for col in ["close_adj", "open_adj", "close", "open"]:
    p_shaken.loc[mask_p, col] = p_shaken.loc[mask_p, col] * 3.0
t_shaken = turnover.copy()
mask_t = t_shaken["date"] > CUTOFF
for col in ["turnover_rate", "turnover_rate_f", "circ_mv"]:
    t_shaken.loc[mask_t, col] = t_shaken.loc[mask_t, col] * 3.0
shaken = factor_panel(p_shaken, t_shaken)

factor_cols = [c for c in ["momentum20", "reversal5", "lowvol20", "tol5", "tol20", "tol60",
                           "tol120", "tol20_total", "toa20", "tov20", "toc5", "toc5_hi",
                           "combo_ab", "tol20_resid"]]
before = base[base["date"] <= CUTOFF]
after = shaken[shaken["date"] <= CUTOFF]
cmp = before[["date", "asset", *factor_cols]].merge(
    after[["date", "asset", *factor_cols]], on=["date", "asset"], suffixes=("_b", "_s"))
diffs = {}
for c in factor_cols:
    d = (cmp[f"{c}_b"] - cmp[f"{c}_s"]).abs()
    diffs[c] = float(d.max()) if d.notna().any() else 0.0
# also confirm the perturbation actually bites after the cutoff
tail = shaken[shaken["date"] > CUTOFF].merge(
    base[base["date"] > CUTOFF], on=["date", "asset"], suffixes=("_s", "_b"))
post_diff = float((tail["tol20_s"] - tail["tol20_b"]).abs().max())
# label check: fwd5 = close_adj[t+5]/close_adj[t]-1
samp = sample.sort_values(["asset", "date"]).copy()
samp["fwd5_recalc"] = samp.groupby("asset")["close_adj"].shift(-5) / samp["close_adj"] - 1
lab_diff = float((samp["fwd5"] - samp["fwd5_recalc"]).abs().max())
# and check the adjusted-close construction itself against the sample file
merged_chk = samp.merge(prices[["asset", "date", "close_adj"]].rename(
    columns={"close_adj": "close_adj_raw"}), on=["asset", "date"], how="left")
close_diff = float((merged_chk["close_adj"] - merged_chk["close_adj_raw"]).abs().max())
item3 = {
    "cutoff": str(CUTOFF.date()),
    "rows_compared_before_cutoff": int(len(cmp)),
    "max_abs_diff_by_factor": diffs,
    "max_abs_diff_all": max(diffs.values()),
    "perturbation_effective_after_cutoff_tol20_maxdiff": post_diff,
    "label_fwd5_max_abs_diff": lab_diff,
    "close_adj_matches_sample_max_abs_diff": close_diff,
    "pass_no_lookahead": bool(max(diffs.values()) < 1e-10),
    "pass_label": bool(lab_diff < 1e-12),
}
rec("item3_lookahead_label", item3)

# ===========================================================================
# ITEM 4 - independent daily Rank IC and quintiles from factor_panel_sample.csv
# ===========================================================================
def spearman(x, y):
    rx = pd.Series(x).rank().to_numpy()
    ry = pd.Series(y).rank().to_numpy()
    rx = rx - rx.mean()
    ry = ry - ry.mean()
    den = np.sqrt((rx @ rx) * (ry @ ry))
    return float(rx @ ry / den) if den > 0 else np.nan

# common sample = rows where A, B and the label are all observed (mirrors build_aligned)
common = samp.dropna(subset=["reversal5", "tol20", "combo_ab", "fwd5"]).copy()
# winsorised z-scores as the deliverable does (rank-preserving, but recompute for quintile parity)
def wz(s):
    lo, hi = s.quantile(0.025), s.quantile(0.975)
    c = s.clip(lo, hi)
    sd = c.std(ddof=0)
    return (c - c.mean()) / sd if sd > 0 else pd.Series(np.nan, index=s.index)

for v in ["reversal5", "tol20", "combo_ab"]:
    common[f"z_{v}"] = common.groupby("date")[v].transform(wz)

ic_rows, group_rows = [], []
for date, day in common.groupby("date"):
    if len(day) < 6:
        continue
    for v, tag in [("reversal5", "reversal5"), ("tol20", "tol20"), ("combo_ab", "combo_ab")]:
        ic_rows.append({"date": date, "variant": tag, "rank_ic": spearman(day[f"z_{v}"], day["fwd5"])})
    if len(day) >= 10:
        for v, tag in [("reversal5", "reversal5"), ("tol20", "tol20"), ("combo_ab", "combo_ab")]:
            o = day.sort_values([f"z_{v}", "asset"])
            grp = np.floor(np.arange(len(o)) * 5 / len(o)).astype(int) + 1
            for g in range(1, 6):
                group_rows.append({"date": date, "variant": tag, "group": g,
                                   "return": float(o.loc[grp == g, "fwd5"].mean()),
                                   "n": int((grp == g).sum())})
my_ic = pd.DataFrame(ic_rows)
my_grp = pd.DataFrame(group_rows)

ic_daily = pd.read_csv(OUT / "ic_daily.csv")
ic_daily["date"] = pd.to_datetime(ic_daily["date"])
groups = pd.read_csv(OUT / "groups.csv")
groups["date"] = pd.to_datetime(groups["date"])

ic_cmp = {}
for v in ["reversal5", "tol20", "combo_ab"]:
    mine = my_ic[my_ic["variant"] == v].set_index("date")["rank_ic"]
    theirs = ic_daily[ic_daily["variant"] == v].set_index("date")["rank_ic"]
    j = pd.concat([mine.rename("mine"), theirs.rename("theirs")], axis=1).dropna()
    d = (j["mine"] - j["theirs"]).abs()
    ic_cmp[v] = {
        "days_mine": int(len(mine)), "days_theirs": int(len(theirs)),
        "date_sets_equal": bool(set(mine.index) == set(theirs.index)),
        "max_abs_diff": float(d.max()) if len(d) else None,
        "mean_mine": float(mine.mean()), "mean_theirs": float(theirs.mean()),
        "mean_abs_diff": float(abs(mine.mean() - theirs.mean())),
    }

grp_cmp = {}
for v in ["reversal5", "tol20", "combo_ab"]:
    mine = my_grp[my_grp["variant"] == v].set_index(["date", "group"])["return"]
    theirs = groups[groups["variant"] == v].set_index(["date", "group"])["return"]
    j = pd.concat([mine.rename("mine"), theirs.rename("theirs")], axis=1).dropna()
    d = (j["mine"] - j["theirs"]).abs()
    q5 = my_grp[my_grp["variant"] == v].pivot_table(index="date", columns="group", values="return")
    q5 = q5.dropna()
    spread = (q5[5] - q5[1]).mean() if (5 in q5 and 1 in q5) else np.nan
    grp_cmp[v] = {
        "rows_compared": int(len(j)), "max_abs_diff": float(d.max()) if len(d) else None,
        "q5_minus_q1_mine": float(spread),
    }
# reported Q5-Q1 in abc_metrics via summary / quintile summary table:
item4 = {"common_rows": int(len(common)), "common_days": int(common["date"].nunique()),
         "ic": ic_cmp, "quintiles": grp_cmp,
         "max_ic_diff": max(x["max_abs_diff"] for x in ic_cmp.values()),
         "max_group_diff": max(x["max_abs_diff"] for x in grp_cmp.values()),
         "tol": 1e-8}
item4["pass_ic"] = bool(item4["max_ic_diff"] < 1e-8)
item4["pass_groups"] = bool(item4["max_group_diff"] < 1e-8)
rec("item4_ic_groups", item4)

# ===========================================================================
# ITEM 5 - independent Fama-MacBeth
# ===========================================================================
df = daily[["ts_code", "date", "close_adj"]].rename(columns={"ts_code": "asset"}).copy()
df = df.sort_values(["asset", "date"])
by = df.groupby("asset")["close_adj"]
rets = by.pct_change(fill_method=None)
df["momentum20"] = by.pct_change(20, fill_method=None)
df["reversal5"] = -by.pct_change(5, fill_method=None)
df["vol20"] = rets.groupby(df["asset"]).transform(lambda s: s.rolling(20, min_periods=20).std())
df["fwd5"] = by.shift(-5) / df["close_adj"] - 1
tb = basic[["ts_code", "date", "turnover_rate_f", "circ_mv"]].rename(columns={"ts_code": "asset"})
df = df.merge(tb, on=["asset", "date"], how="left")
df["tol20"] = -df.groupby("asset")["turnover_rate_f"].transform(
    lambda s: s.rolling(20, min_periods=20).mean())
df["log_size"] = np.log(df["circ_mv"].where(df["circ_mv"] > 0))

def zscore_by_date(frame, col):
    return frame.groupby("date")[col].transform(wz)

df["zB"] = zscore_by_date(df, "tol20")
df["zA"] = zscore_by_date(df, "reversal5")
df["zMom"] = zscore_by_date(df, "momentum20")
df["z_vol20"] = zscore_by_date(df, "vol20")
df["z_log_size"] = zscore_by_date(df, "log_size")
common5 = df.dropna(subset=["zA", "zB", "fwd5"]).copy()

def nw_t(series, lag=5):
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

spec_controls = ["zB", "z_log_size", "z_vol20", "zMom"]
rows = []
for date, day in common5.groupby("date"):
    s = day[["fwd5", *spec_controls]].dropna()
    if len(s) < 8:
        continue
    X = np.column_stack([np.ones(len(s))] + [s[c].to_numpy(float) for c in spec_controls])
    if np.linalg.matrix_rank(X) < X.shape[1]:
        continue
    b, *_ = np.linalg.lstsq(X, s["fwd5"].to_numpy(float), rcond=None)
    rows.append({"date": date, **dict(zip(["const", *spec_controls], b))})
fm = pd.DataFrame(rows)
mine_fm = {c: {"mean": float(fm[c].mean()), "nw_t": nw_t(fm[c])}
           for c in ["const", *spec_controls]}

deliv = pd.read_csv(OUT / "fama_macbeth.csv")
bm = deliv[(deliv["spec"] == "B_plus_controls") & (deliv["term"] == "zB")].iloc[0]
cmp_fm = {}
for c in ["const", *spec_controls]:
    row = deliv[(deliv["spec"] == "B_plus_controls") & (deliv["term"] == c)].iloc[0]
    cmp_fm[c] = {"coef_mine": mine_fm[c]["mean"], "coef_deliv": float(row["mean"]),
                 "coef_diff": abs(mine_fm[c]["mean"] - float(row["mean"])),
                 "t_mine": mine_fm[c]["nw_t"], "t_deliv": float(row["nw_t"]),
                 "t_diff": abs(mine_fm[c]["nw_t"] - float(row["nw_t"]))}
item5 = {"days_mine": int(len(fm)), "days_deliv": int(bm["days"]),
         "coef_B_mine": mine_fm["zB"]["mean"], "coef_B_deliv": float(bm["mean"]),
         "nw_t_B_mine": mine_fm["zB"]["nw_t"], "nw_t_B_deliv": float(bm["nw_t"]),
         "terms": cmp_fm,
         "pass_coef": bool(all(v["coef_diff"] < 1e-6 for v in cmp_fm.values())),
         "pass_t": bool(all(v["t_diff"] < 0.05 for v in cmp_fm.values()))}
rec("item5_fama_macbeth", item5)

# ===========================================================================
# ITEM 6 - backtest arithmetic from nav_abc.csv
# ===========================================================================
nav = pd.read_csv(OUT / "nav_abc.csv")
nav["date"] = pd.to_datetime(nav["date"])
abc = pd.read_csv(OUT / "abc_metrics.csv")
arith = {}
for v in ["reversal5", "tol20", "combo_ab"]:
    g = nav[nav["variant"] == v].sort_values("date")
    n = g["nav"].to_numpy(float)
    r = g["return"].to_numpy(float)
    wealth = n / n[0]
    peak = np.maximum.accumulate(wealth)
    peak = np.clip(peak, 1, None)
    calc = {
        "total_return": float(n[-1] / n[0] - 1),
        "annual_return": float((n[-1] / n[0]) ** (252 / max(1, len(r) - 1)) - 1),
        "annual_volatility": float(np.std(r, ddof=1) * np.sqrt(252)),
        "sharpe": float(np.mean(r) / np.std(r, ddof=1) * np.sqrt(252)),
        "max_drawdown": float((1 - wealth / peak).max()),
        "avg_daily_turnover": float(g["turnover"].mean()),
    }
    row = abc[abc["variant"] == v].iloc[0]
    checks = {}
    for k in calc:
        dv = float(row[k])
        den = max(abs(dv), 1e-12)
        checks[k] = {"calc": calc[k], "deliv": dv, "rel_diff": abs(calc[k] - dv) / den}
    arith[v] = {"metrics": checks, "rows": int(len(g)),
                "first_date": str(g["date"].iloc[0].date()), "last_date": str(g["date"].iloc[-1].date()),
                "pass": bool(all(x["rel_diff"] < 1e-6 for x in checks.values()))}
item6 = {"variants": arith,
         "pass": bool(all(a["pass"] for a in arith.values())),
         "turnover_A": arith["reversal5"]["metrics"]["avg_daily_turnover"]["calc"],
         "turnover_B": arith["tol20"]["metrics"]["avg_daily_turnover"]["calc"],
         "turnover_C": arith["combo_ab"]["metrics"]["avg_daily_turnover"]["calc"]}
item6["B_much_lower_turnover"] = bool(item6["turnover_B"] < 0.25 * min(item6["turnover_A"], item6["turnover_C"]))
rec("item6_backtest_arithmetic", item6)

(VER / "core_results.json").write_text(json.dumps(R, ensure_ascii=False, indent=2, default=str),
                                       encoding="utf-8")
print("\nDONE. Wrote", VER / "core_results.json")
