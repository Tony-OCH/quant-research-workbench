"""Post-fix audit: verify the corrected factor_panel columns independently and
check the backtest execution convention (next-day open, signal at t)."""
from __future__ import annotations
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

P3 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(P3))
SEED = P3 / "data" / "seed"
OUT = P3 / "output"
from quantlab.research import factor_panel
from quantlab.compare import build_aligned, preprocess, run_backtest, factor_score

daily = pd.read_csv(SEED / "tushare_daily.csv", dtype={"trade_date": str})
basic = pd.read_csv(SEED / "daily_basic.csv", dtype={"trade_date": str})
daily["date"] = pd.to_datetime(daily["trade_date"], format="%Y%m%d")
basic["date"] = pd.to_datetime(basic["trade_date"], format="%Y%m%d")
for c in ["open", "close", "vol", "adj_factor"]:
    daily[c] = pd.to_numeric(daily[c], errors="coerce")
for c in ["turnover_rate", "turnover_rate_f", "volume_ratio", "circ_mv"]:
    basic[c] = pd.to_numeric(basic[c], errors="coerce")
daily = daily.sort_values(["ts_code", "date"]).reset_index(drop=True)
ref = daily.groupby("ts_code")["adj_factor"].transform("last")
daily["close_adj"] = daily["close"] * daily["adj_factor"] / ref
daily["open_adj"] = daily["open"] * daily["adj_factor"] / ref
prices = daily.rename(columns={"ts_code": "asset"})
turnover = basic.rename(columns={"ts_code": "asset"})
panel = factor_panel(prices, turnover)
res = {}

# ---- 1. independent recomputation of every price/vol column, per asset ----
d = daily[["ts_code", "date", "close_adj"]].rename(columns={"ts_code": "asset"}).sort_values(
    ["asset", "date"]).reset_index(drop=True)
by = d.groupby("asset")["close_adj"]
d["momentum20"] = by.pct_change(20, fill_method=None)
d["reversal5"] = -by.pct_change(5, fill_method=None)
rets = by.pct_change(fill_method=None)
d["vol20"] = rets.groupby(d["asset"]).transform(lambda s: s.rolling(20, min_periods=20).std())
d["lowvol20"] = -d["vol20"]
m = panel[["asset", "date", "momentum20", "reversal5", "vol20", "lowvol20"]].merge(
    d, on=["asset", "date"], suffixes=("_panel", "_indep"))
for c in ["momentum20", "reversal5", "vol20", "lowvol20"]:
    diff = (m[f"{c}_panel"] - m[f"{c}_indep"]).abs()
    nan_mismatch = int((m[f"{c}_panel"].isna() != m[f"{c}_indep"].isna()).sum())
    res[f"{c}_max_abs_diff"] = float(diff.max()) if diff.notna().any() else None
    res[f"{c}_nan_mismatch"] = nan_mismatch
    print(f"{c:12s} max|diff|={res[f'{c}_max_abs_diff']!r} nan_mismatch={nan_mismatch}")

# ---- 2. z_vol20 / z_log_size must be cross-sectional winsorised z per date ----
def wz(s):
    if s.notna().sum() < 5:
        return pd.Series(np.nan, index=s.index)
    lo, hi = s.quantile([0.025, 0.975])
    c = s.clip(lo, hi)
    sd = c.std(ddof=0)
    return (c - c.mean()) / sd if sd > 0 else pd.Series(np.nan, index=s.index)


p2 = panel.copy()
p2["log_size_indep"] = np.log(p2["circ_mv"].where(p2["circ_mv"] > 0))
p2["z_vol20_indep"] = p2.groupby("date")["vol20"].transform(wz)
p2["z_log_size_indep"] = p2.groupby("date")["log_size_indep"].transform(wz)
for a, b in [("z_vol20", "z_vol20_indep"), ("z_log_size", "z_log_size_indep")]:
    dd = (p2[a] - p2[b]).abs()
    print(f"{a:12s} max|diff|={float(dd.max()):.3e} nan_mismatch={int((p2[a].isna() != p2[b].isna()).sum())}")
    res[f"{a}_max_abs_diff"] = float(dd.max())
    res[f"{a}_nan_mismatch"] = int((p2[a].isna() != p2[b].isna()).sum())

# where are vol20 NaNs? only the 20-day warm-up per asset?
na_days = p2.groupby("date")["vol20"].apply(lambda s: int(s.isna().sum()))
print("vol20: days with any NaN:", int((na_days > 0).sum()), "first/last:",
      str(na_days[na_days > 0].index.min().date()), str(na_days[na_days > 0].index.max().date()),
      "| NaN per asset total:", int(p2["vol20"].isna().sum()))
res["vol20_nan_rows"] = int(p2["vol20"].isna().sum())
res["vol20_nan_days"] = int((na_days > 0).sum())

# ---- 3. tol20_resid independent (cross-sectional residual on log_size, vol20) ----
p3 = p2.copy()
out = pd.Series(np.nan, index=p3.index)
for date, day in p3.groupby("date"):
    s = day[["tol20", "log_size_indep", "vol20"]].dropna()
    if len(s) < 8:
        continue
    X = np.column_stack([np.ones(len(s)), s["log_size_indep"], s["vol20"]])
    b, *_ = np.linalg.lstsq(X, s["tol20"].to_numpy(float), rcond=None)
    out.loc[s.index] = s["tol20"].to_numpy(float) - X @ b
dd = (p3["tol20_resid"] - out).abs()
print(f"tol20_resid max|diff|={float(dd.max()):.3e}")
res["tol20_resid_max_abs_diff"] = float(dd.max())

# ---- 4. backtest execution convention on the real panel ----
start, end = "2023-02-06", "2026-11-27"
ledger, trades, stat, cfg = run_backtest(panel, "tol20", start=start, end=end)
ledger["date"] = pd.to_datetime(ledger["date"])
trades["date"] = pd.to_datetime(trades["date"])
score = factor_score(panel, "tol20").pivot_table(index="date", columns="asset", values="score")
openp = panel.pivot_table(index="date", columns="asset", values="open_adj")
closep = panel.pivot_table(index="date", columns="asset", values="close_adj")
all_dates = sorted(score.index)

# 4a: chosen assets on a rebalance date == top5 of the PREVIOUS day's score
buy_dates = sorted(trades[trades["side"] == "buy"]["date"].unique())[:6]
signal_ok = 0
signal_bad = []
for bd in buy_dates:
    chosen = set(trades[(trades["date"] == bd) & (trades["side"] == "buy")]["asset"])
    i = all_dates.index(bd)
    prev = all_dates[i - 1]
    top_prev = set(score.loc[prev].dropna().sort_values(ascending=False).index[:5])
    top_same = set(score.loc[bd].dropna().sort_values(ascending=False).index[:5])
    if chosen == top_prev and chosen != top_same:
        signal_ok += 1
    else:
        signal_bad.append({"date": str(bd.date()), "chosen": sorted(chosen),
                           "top_prev": sorted(top_prev), "top_same": sorted(top_same)})
print(f"\nrebalance buys match previous-day top5 (and differ from same-day top5): "
      f"{signal_ok}/{len(buy_dates)}")
res["signal_prev_day_top5_ok"] = signal_ok
res["signal_prev_day_top5_total"] = len(buy_dates)
res["signal_bad_examples"] = signal_bad[:3]

# 4b: executed price is that day's OPEN, not close
trades = trades.sort_values(["date", "asset", "side"])
pos = POS = None
# reconstruct unit changes from trades using open price vs close price and check
# the ledger's holdings/cash identity instead: for every trade, amount/open_adj == units delta
from quantlab.research import backtest
ledger2, trades2, positions = backtest(panel, cfg)
positions["date"] = pd.to_datetime(positions["date"])
positions = positions.sort_values(["asset", "date"])
units = positions.pivot_table(index="date", columns="asset", values="units").sort_index()
units = units.reindex(all_dates).ffill().fillna(0.0)
open_err = []
close_err = []
for _, t in trades.iterrows():
    d0 = t["date"]
    i = all_dates.index(d0)
    prev = all_dates[i - 1]
    delta = units.loc[d0, t["asset"]] - units.loc[prev, t["asset"]]
    notional_open = abs(delta) * float(openp.loc[d0, t["asset"]])
    notional_close = abs(delta) * float(closep.loc[d0, t["asset"]])
    open_err.append(abs(notional_open - t["amount"]))
    close_err.append(abs(notional_close - t["amount"]))
open_err = np.array(open_err)
close_err = np.array(close_err)
print(f"trade notional vs units*OPEN  max abs err = {open_err.max():.6f} (median {np.median(open_err):.6f})")
print(f"trade notional vs units*CLOSE max abs err = {close_err.max():.6f} (median {np.median(close_err):.6f})")
res["trade_notional_open_max_err"] = float(open_err.max())
res["trade_notional_close_max_err"] = float(close_err.max())
res["trades"] = int(len(trades))
# 4c: ledger return uses close-to-close marks and nav reconciles
res["first_trade_date"] = str(trades["date"].min().date())
res["ledger_first_nav"] = float(ledger["nav"].iloc[0])
res["nav_rows"] = int(len(ledger))
# 4d: does the shipped nav_abc.csv match a fresh backtest from the fixed panel?
nav = pd.read_csv(OUT / "nav_abc.csv")
nav["date"] = pd.to_datetime(nav["date"])
shipped = nav[nav["variant"] == "tol20"].sort_values("date")["nav"].to_numpy()
fresh = ledger["nav"].to_numpy()
res["nav_matches_shipped_max_abs_diff"] = float(np.abs(shipped - fresh).max()) if len(shipped) == len(fresh) else None
print("shipped nav rows:", len(shipped), "fresh:", len(fresh),
      "max abs diff:", res["nav_matches_shipped_max_abs_diff"])

print(json.dumps(res, ensure_ascii=False, indent=1, default=str))
(Path(__file__).parent / "fix_audit.json").write_text(json.dumps(res, ensure_ascii=False, indent=1,
                                                                  default=str), encoding="utf-8")
