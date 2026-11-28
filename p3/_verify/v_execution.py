"""Rigorous check of the execution convention: signal at t (close), fill at t+1 open."""
from __future__ import annotations
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

P3 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(P3))
from quantlab.research import Config, backtest

res = {}

# ---------------------------------------------------------------------------
# A. fully controlled synthetic panel: by construction open != close, and the
#    score ranking rotates deterministically, so "which day's signal" and
#    "which price was paid" are both observable.
# ---------------------------------------------------------------------------
n_days, n_assets = 25, 6
dates = pd.bdate_range("2024-01-01", periods=n_days)
rows = []
for d_i, day in enumerate(dates):
    for a in range(n_assets):
        close = 10.0 * (a + 1) * (1.0 + 0.001 * a * d_i)
        rows.append({"date": day, "asset": f"A{a}", "close_adj": close,
                     "open_adj": close * 1.05,   # open is 5% above that day's close
                     "combo_ab": -abs(a - (d_i % n_assets))})
panel = pd.DataFrame(rows)
ledger, trades, positions = backtest(
    panel, Config(factor="combo_ab", pre_normalized=True, rebalance=1, top_n=2,
                  buy_bps=0, sell_bps=0, initial_cash=1_000_000))
trades["date"] = pd.to_datetime(trades["date"])
positions["date"] = pd.to_datetime(positions["date"])
ledger["date"] = pd.to_datetime(ledger["date"])
score = panel.pivot_table(index="date", columns="asset", values="combo_ab")
openp = panel.pivot_table(index="date", columns="asset", values="open_adj")
closep = panel.pivot_table(index="date", columns="asset", values="close_adj")
all_dates = list(score.index)

# A1. holdings after each rebalance == top_n of the PREVIOUS day's score
ok_prev = ok_same = 0
for d_i in range(1, n_days):
    d, prev = all_dates[d_i], all_dates[d_i - 1]
    held = set(positions[positions["date"] == d]["asset"])
    top_prev = set(score.loc[prev].sort_values(ascending=False).index[:2])
    top_same = set(score.loc[d].sort_values(ascending=False).index[:2])
    ok_prev += held == top_prev
    ok_same += held == top_same
res["synthetic_holdings_match_prev_day_top2"] = f"{ok_prev}/{n_days-1}"
res["synthetic_holdings_match_same_day_top2"] = f"{ok_same}/{n_days-1}"

# A2. paid price == that day's OPEN (open = 1.05*close, so unambiguous)
first = trades[(trades["date"] == all_dates[1]) & (trades["side"] == "buy")].iloc[0]
pos = positions[(positions["date"] == all_dates[1]) & (positions["asset"] == first["asset"])].iloc[0]
units_from_open = first["amount"] / float(openp.loc[all_dates[1], first["asset"]])
units_from_close = first["amount"] / float(closep.loc[all_dates[1], first["asset"]])
res["synthetic_first_buy_asset"] = first["asset"]
res["synthetic_units_actual"] = float(pos["units"])
res["synthetic_units_if_filled_at_open"] = float(units_from_open)
res["synthetic_units_if_filled_at_close"] = float(units_from_close)
res["synthetic_open_fill_err"] = float(abs(pos["units"] - units_from_open))
res["synthetic_close_fill_err"] = float(abs(pos["units"] - units_from_close))

# A3. mark-to-market uses that day's CLOSE: nav == cash + sum(units*close)
d = all_dates[5]
hold = positions[positions["date"] == d]
nav_row = ledger[ledger["date"] == d].iloc[0]
mtm_close = float(nav_row["cash"] + (hold["units"] * hold["asset"].map(closep.loc[d])).sum())
mtm_open = float(nav_row["cash"] + (hold["units"] * hold["asset"].map(openp.loc[d])).sum())
res["synthetic_nav"] = float(nav_row["nav"])
res["synthetic_nav_mtm_close_err"] = abs(mtm_close - float(nav_row["nav"]))
res["synthetic_nav_mtm_open_err"] = abs(mtm_open - float(nav_row["nav"]))
# A4. first ledger day is cash-only (observation day, no trade)
res["synthetic_first_day_nav"] = float(ledger["nav"].iloc[0])
res["synthetic_first_day_trades"] = int((trades["date"] == all_dates[0]).sum())

# ---------------------------------------------------------------------------
# B. real frozen panel: first rebalance date holdings == prior-day top-5 of zB,
#    and buy notional implies units at that day's open.
# ---------------------------------------------------------------------------
SEED = P3 / "data" / "seed"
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
from quantlab.research import factor_panel
panel2 = factor_panel(daily.rename(columns={"ts_code": "asset"}), basic.rename(columns={"ts_code": "asset"}))
ledger2, trades2, positions2 = backtest(
    panel2, Config(factor="tol20", pre_normalized=False, rebalance=5, top_n=5,
                   buy_bps=0, sell_bps=0, start="2023-02-06", end="2026-11-27"))
trades2["date"] = pd.to_datetime(trades2["date"])
positions2["date"] = pd.to_datetime(positions2["date"])
ledger2["date"] = pd.to_datetime(ledger2["date"])
from quantlab.research import preprocess
z = preprocess(panel2, "tol20")[["date", "asset", "value"]].pivot_table(
    index="date", columns="asset", values="value")
openp2 = panel2.pivot_table(index="date", columns="asset", values="open_adj")
dates2 = sorted(z.index)
first_reb = dates2[1]
held = set(positions2[positions2["date"] == first_reb]["asset"])
top_prev = set(z.loc[dates2[0]].dropna().sort_values(ascending=False).index[:5])
top_same = set(z.loc[first_reb].dropna().sort_values(ascending=False).index[:5])
res["real_first_rebalance_date"] = str(first_reb.date())
res["real_held_equals_prev_day_top5"] = bool(held == top_prev)
res["real_held_equals_same_day_top5"] = bool(held == top_same)
res["real_held"] = sorted(held)
res["real_prev_top5"] = sorted(top_prev)
# buy notional -> units at open
buys = trades2[(trades2["date"] == first_reb) & (trades2["side"] == "buy")]
errs = []
for _, t in buys.iterrows():
    unit = positions2[(positions2["date"] == first_reb) & (positions2["asset"] == t["asset"])].iloc[0]["units"]
    errs.append(abs(unit - t["amount"] / float(openp2.loc[first_reb, t["asset"]])))
res["real_first_buys"] = int(len(buys))
res["real_unit_reconcile_open_max_err"] = float(max(errs)) if errs else None
res["real_first_day_trades"] = int((trades2["date"] == dates2[0]).sum())
# allocated ~20% each with 0 fees
res["real_first_buy_amounts"] = [round(float(x), 3) for x in buys["amount"].tolist()]

print(json.dumps(res, ensure_ascii=False, indent=1, default=str))
(Path(__file__).parent / "execution_audit.json").write_text(
    json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
