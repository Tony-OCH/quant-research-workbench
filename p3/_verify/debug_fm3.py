"""Try to identify which day-set the shipped fama_macbeth.csv corresponds to."""
from __future__ import annotations
import sys
from pathlib import Path
import numpy as np
import pandas as pd

P3 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(P3))
SEED = P3 / "data" / "seed"
from quantlab.research import factor_panel
from quantlab.compare import build_aligned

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
panel = factor_panel(daily.rename(columns={"ts_code": "asset"}), basic.rename(columns={"ts_code": "asset"}))
aligned, common = build_aligned(panel)

CTRL = ["zB", "z_log_size", "z_vol20", "zMom"]


def run(days_subset=None):
    rows = []
    for date, day in common.groupby("date"):
        if days_subset is not None and date not in days_subset:
            continue
        s = day[["fwd5", *CTRL]].dropna()
        if len(s) < 8:
            continue
        X = np.column_stack([np.ones(len(s))] + [s[c].to_numpy(float) for c in CTRL])
        if np.linalg.matrix_rank(X) < X.shape[1]:
            continue
        b, *_ = np.linalg.lstsq(X, s["fwd5"].to_numpy(float), rcond=None)
        rows.append(b)
    a = np.array(rows)
    return a.mean(axis=0), len(rows)


# per-day OLS on all 920 usable days
base_mean, nbase = run()
print("base days", nbase, "mean", base_mean)

target = np.array([0.00098451753973392, 0.0025275117973931954,
                   -0.0010792600066629728, 0.00032952981335821185,
                   0.0009912379830021858])
all_days = [d for d, _ in common.groupby("date")]
dm = common.groupby("date")["fwd5"].mean()
per_day = {}
for d, day in common.groupby("date"):
    s = day[["fwd5", *CTRL]].dropna()
    if len(s) < 8:
        continue
    X = np.column_stack([np.ones(len(s))] + [s[c].to_numpy(float) for c in CTRL])
    b, *_ = np.linalg.lstsq(X, s["fwd5"].to_numpy(float), rcond=None)
    per_day[d] = b

nd = len(per_day)
# identify candidate drop sets of 16 days: sum over dropped = nd*base_mean - 905*target
need = nd * base_mean - 905 * target
print("days usable", nd, "needed sum over 16 dropped days:", need)

cands = {
    "first16_common": all_days[:16],
    "first16_usable": list(per_day)[:16],
    "most_negative_daily_mean": dm.sort_values().index[:16].tolist(),
    "most_positive_daily_mean": dm.sort_values().index[-16:].tolist(),
    "largest_abs_daily_mean": dm.abs().sort_values().index[-16:].tolist(),
}
for name, days in cands.items():
    days = [d for d in days if d in per_day]
    if len(days) != 16:
        print(name, "-> only", len(days), "usable of 16")
    s = np.sum([per_day[d] for d in days], axis=0)
    print(name, "diff from needed:", np.round(s - need, 9))

print("\nfirst 20 days of usable per_day:", [str(d.date()) for d in list(per_day)[:20]])
print("needed[0] (const sum) =", need[0], " sum first16 usable const:",
      np.sum([per_day[d][0] for d in list(per_day)[:16]]))
print("most negative daily mean fwd5 days:",
      [(str(d.date()), round(float(dm[d]), 5)) for d in dm.sort_values().index[:16]])
print("mean all:", float(dm.mean()))
