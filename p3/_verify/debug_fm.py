"""Debug item 5: why does the independent FM differ from output/fama_macbeth.csv?"""
from __future__ import annotations
import sys
from pathlib import Path
import numpy as np
import pandas as pd

P3 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(P3))
OUT = P3 / "output"
SEED = P3 / "data" / "seed"

from quantlab.research import factor_panel, cross_section_z
from quantlab.compare import build_aligned, fama_macbeth, add_labels

daily = pd.read_csv(SEED / "tushare_daily.csv", dtype={"trade_date": str})
basic = pd.read_csv(SEED / "daily_basic.csv", dtype={"trade_date": str})
daily["date"] = pd.to_datetime(daily["trade_date"], format="%Y%m%d")
basic["date"] = pd.to_datetime(basic["trade_date"], format="%Y%m%d")
for c in ["open", "close", "vol", "adj_factor"]:
    daily[c] = pd.to_numeric(daily[c], errors="coerce")
for c in ["turnover_rate", "turnover_rate_f", "volume_ratio", "circ_mv"]:
    basic[c] = pd.to_numeric(basic[c], errors="coerce")
daily = daily.sort_values(["ts_code", "date"]).reset_index(drop=True)
basic = basic.sort_values(["ts_code", "date"]).reset_index(drop=True)
ref = daily.groupby("ts_code")["adj_factor"].transform("last")
daily["close_adj"] = daily["close"] * daily["adj_factor"] / ref
daily["open_adj"] = daily["open"] * daily["adj_factor"] / ref
prices = daily.rename(columns={"ts_code": "asset"})
turnover = basic.rename(columns={"ts_code": "asset"})

panel = factor_panel(prices, turnover)
aligned, common = build_aligned(panel)
print("panel rows", len(panel), "common rows", len(common), "common days", common["date"].nunique())
print("common start/end", common["date"].min(), common["date"].max())

specs = {"B_plus_controls": ["zB", "z_log_size", "z_vol20", "zMom"]}
fm = fama_macbeth(common, specs)
print("delivered-code days:", fm["B_plus_controls"]["days"])
print(fm["B_plus_controls"]["terms"])

# which days are dropped by the delivered code?
kept = []
for date, day in common.groupby("date"):
    s = day[["fwd5", "zB", "z_log_size", "z_vol20", "zMom"]].dropna()
    if len(s) < 8:
        continue
    X = np.column_stack([np.ones(len(s))] + [s[c].to_numpy(float) for c in
                                             ["zB", "z_log_size", "z_vol20", "zMom"]])
    if np.linalg.matrix_rank(X) < X.shape[1]:
        continue
    kept.append(date)
all_days = list(common["date"].unique())
dropped = [d for d in all_days if d not in set(kept)]
print("dropped days:", len(dropped), [str(pd.Timestamp(d).date()) for d in dropped][:40])
for d in dropped[:20]:
    day = common[common["date"] == d]
    print(str(pd.Timestamp(d).date()), "n=", len(day),
          "na zB", int(day["zB"].isna().sum()), "na vol", int(day["z_vol20"].isna().sum()),
          "na size", int(day["z_log_size"].isna().sum()), "na mom", int(day["zMom"].isna().sum()),
          "na raw vol", int(day["z_vol20"].isna().sum()) if "z_vol20" in day else None)

# panel-level NaN structure of controls
for c in ["z_vol20", "z_log_size", "zMom"]:
    n = panel[c].isna().groupby(panel["date"]).sum()
    bad = n[n > 0]
    print(c, "days with any NaN:", len(bad), "first/last",
          (str(bad.index.min().date()), str(bad.index.max().date())) if len(bad) else "-",
          "counts head", list(bad.head(8).items()))

# compare zMom etc in common vs my own construction
print("\n--- compare delivered common zMom against independent ---")
df = daily[["ts_code", "date", "close_adj"]].rename(columns={"ts_code": "asset"}).copy()
df = df.sort_values(["asset", "date"])
by = df.groupby("asset")["close_adj"]
df["momentum20"] = by.pct_change(20, fill_method=None)
df["reversal5"] = -by.pct_change(5, fill_method=None)
rets = by.pct_change(fill_method=None)
df["vol20"] = rets.groupby(df["asset"]).transform(lambda s: s.rolling(20, min_periods=20).std())
tb = basic[["ts_code", "date", "turnover_rate_f", "circ_mv"]].rename(columns={"ts_code": "asset"})
df = df.merge(tb, on=["asset", "date"], how="left")
df["tol20"] = -df.groupby("asset")["turnover_rate_f"].transform(
    lambda s: s.rolling(20, min_periods=20).mean())
df["log_size"] = np.log(df["circ_mv"].where(df["circ_mv"] > 0))


def wz(s):
    if s.notna().sum() < 5:
        return pd.Series(np.nan, index=s.index)
    lo, hi = s.quantile([0.025, 0.975])
    c = s.clip(lo, hi)
    sd = c.std(ddof=0)
    return (c - c.mean()) / sd if sd > 0 else pd.Series(np.nan, index=s.index)


for c in ["tol20", "momentum20", "vol20", "log_size", "reversal5"]:
    df["z_" + c] = df.groupby("date")[c].transform(wz)

m = common[["date", "asset", "zMom", "z_vol20", "z_log_size", "zB"]].merge(
    df[["date", "asset", "z_tol20", "z_momentum20", "z_vol20", "z_log_size", "z_reversal5"]],
    on=["date", "asset"], suffixes=("_d", "_i"))
for a, b in [("zMom", "z_momentum20"), ("z_vol20_d", "z_vol20_i"),
             ("z_log_size_d", "z_log_size_i"), ("zB", "z_tol20")]:
    d = (m[a] - m[b]).abs()
    print(f"max|{a} - {b}| =", float(d.max()), " nan mismatch:",
          int((m[a].isna() != m[b].isna()).sum()))
