"""Reproduce every FM spec with the current code and diff against output/fama_macbeth.csv."""
from __future__ import annotations
import sys, json
from pathlib import Path
import numpy as np
import pandas as pd

P3 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(P3))
OUT = P3 / "output"
SEED = P3 / "data" / "seed"
from quantlab.research import factor_panel
from quantlab.compare import build_aligned, fama_macbeth, residual_diagnostics, correlation_table

daily = pd.read_csv(SEED / "tushare_daily.csv", dtype={"trade_date": str})
basic = pd.read_csv(SEED / "daily_basic.csv", dtype={"trade_date": str})
daily["date"] = pd.to_datetime(daily["trade_date"], format="%Y%m%d")
basic["date"] = pd.to_datetime(basic["trade_date"], format="%Y%m%d")
for c in ["open", "close", "vol", "adj_factor"]:
    daily[c] = pd.to_numeric(daily[c], errors="coerce")
for c in ["turnover_rate", "turnover_rate_f", "volume_ratio", "float_share", "free_share",
          "circ_mv", "total_mv"]:
    basic[c] = pd.to_numeric(basic[c], errors="coerce")
daily = daily.sort_values(["ts_code", "date"]).reset_index(drop=True)
ref = daily.groupby("ts_code")["adj_factor"].transform("last")
daily["close_adj"] = daily["close"] * daily["adj_factor"] / ref
daily["open_adj"] = daily["open"] * daily["adj_factor"] / ref
prices = daily.rename(columns={"ts_code": "asset"})
turnover = basic.rename(columns={"ts_code": "asset"})
panel = factor_panel(prices, turnover)
aligned, common = build_aligned(panel)
print("common days:", common["date"].nunique(), "rows:", len(common))

specs = {
    "A_only": ["zA"], "B_only": ["zB"], "C_only": ["zC"],
    "A_plus_B": ["zA", "zB"],
    "B_plus_lowvol": ["zB", "zLow"],
    "B_plus_controls": ["zB", "z_log_size", "z_vol20", "zMom"],
    "A_plus_B_plus_controls": ["zA", "zB", "z_log_size", "z_vol20", "zMom"],
    "C_plus_controls": ["zC", "z_log_size", "z_vol20", "zMom"],
}
fm = fama_macbeth(common, specs)
deliv = pd.read_csv(OUT / "fama_macbeth.csv")
print("\nspec | term | days cur | days deliv | coef cur | coef deliv | t cur | t deliv")
mismatch = 0
for spec in specs:
    r = fm[spec]
    for _, row in r["terms"].iterrows():
        d = deliv[(deliv["spec"] == spec) & (deliv["term"] == row["term"])].iloc[0]
        cd = abs(row["mean"] - d["mean"])
        td = abs(row["nw_t"] - d["nw_t"])
        flag = "MISMATCH" if (cd > 1e-6 or td > 0.05 or r["days"] != int(d["days"])) else "ok"
        if flag == "MISMATCH":
            mismatch += 1
        print(f"{spec:24s} {row['term']:12s} {r['days']:5d} {int(d['days']):5d} "
              f"{row['mean']:.8f} {d['mean']:.8f} {row['nw_t']:8.4f} {d['nw_t']:8.4f} {flag}")
print("\nMISMATCH rows:", mismatch)

# correlation / residual reproducibility
corr = correlation_table(common)
print("\ncorr spearman mean:", float(corr["spearman"].mean()), "(log says -0.06825644526665457)")
res, summ = residual_diagnostics(common)
print("resid rank ic mean:", summ["resid_rank_ic_mean"], "nw t:", summ["resid_rank_ic_nw_t"],
      "(log says 0.07726983024156518 / 4.135685214615926)")

# Try to identify the delivered 905-day day-set: which control NaN pattern could give it?
# inspect NaN structure of controls in common
for c in ["zB", "z_log_size", "z_vol20", "zMom", "zLow"]:
    na_days = common.groupby("date")[c].apply(lambda s: int(s.isna().sum()))
    print(c, "days with NaN:", int((na_days > 0).sum()), "total NaN rows:", int(common[c].isna().sum()))
# how many days have >=8 valid rows for the 4-control set
mask = common[["fwd5", "zB", "z_log_size", "z_vol20", "zMom"]].notna().all(axis=1)
per_day = common[mask].groupby("date").size()
print("\ndays with >=8 valid for controls:", int((per_day >= 8).sum()), " min n:", int(per_day.min()))
print("distribution of n:", per_day.value_counts().sort_index().to_dict())
