from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

FACTOR_CARDS = {
    "momentum20": {"name": "20日动量", "hypothesis": "中期趋势延续", "formula": "C[t]/C[t-20]-1", "window": 20, "direction": "+", "failure": "反转行情或趋势拥挤"},
    "reversal5": {"name": "5日反转", "hypothesis": "短期过度反应修复", "formula": "-(C[t]/C[t-5]-1)", "window": 5, "direction": "+", "failure": "单边快速趋势"},
    "lowvol20": {"name": "20日低波动", "hypothesis": "低风险资产的稳健溢价", "formula": "-std(r[t-19:t])", "window": 20, "direction": "+", "failure": "高波动板块领涨"},
}


def factor_panel(prices: pd.DataFrame) -> pd.DataFrame:
    df = prices.sort_values(["asset", "date"]).copy()
    by_asset = df.groupby("asset")["close_adj"]
    returns = by_asset.pct_change(fill_method=None)
    df["momentum20"] = by_asset.pct_change(20, fill_method=None)
    df["reversal5"] = -by_asset.pct_change(5, fill_method=None)
    df["lowvol20"] = -returns.groupby(df["asset"]).transform(lambda s: s.rolling(20, min_periods=20).std())
    return df


def preprocess(panel: pd.DataFrame, factor: str) -> pd.DataFrame:
    if factor not in FACTOR_CARDS:
        raise ValueError(f"未知因子: {factor}")
    df = panel[["date", "asset", factor, "close_adj", "open_adj"]].copy()
    df = df.rename(columns={factor: "raw_value"})

    def normalize(s: pd.Series) -> pd.Series:
        if s.notna().sum() < 5:
            return pd.Series(np.nan, index=s.index)
        lo, hi = s.quantile([0.025, 0.975])
        clipped = s.clip(lo, hi)
        std = clipped.std(ddof=0)
        return (clipped - clipped.mean()) / std if std > 0 else pd.Series(np.nan, index=s.index)

    df["value"] = df.groupby("date")["raw_value"].transform(normalize)
    df["factor"] = factor
    return df


def diagnose(panel: pd.DataFrame, factor: str, horizon: int = 5, groups: int = 5) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    df = preprocess(panel, factor)
    # Shift within each asset, never across assets. The label is close-to-close and is not a trade fill.
    df["forward_return"] = df.groupby("asset")["close_adj"].shift(-horizon) / df["close_adj"] - 1
    valid = df.dropna(subset=["value", "forward_return"])
    rows, buckets = [], []
    for date, day in valid.groupby("date"):
        if len(day) < max(6, groups):
            continue
        ic = day["value"].corr(day["forward_return"])
        rank_ic = day["value"].corr(day["forward_return"], method="spearman")
        rows.append({"date": date, "ic": ic, "rank_ic": rank_ic, "n": len(day)})
        ordered = day.sort_values(["value", "asset"])
        ordered = ordered.assign(group=np.floor(np.arange(len(ordered)) * groups / len(ordered)).astype(int) + 1)
        for group, subset in ordered.groupby("group"):
            buckets.append({"date": date, "group": group, "return": subset["forward_return"].mean(), "n": len(subset)})
    ic_df = pd.DataFrame(rows, columns=["date", "ic", "rank_ic", "n"])
    groups_df = pd.DataFrame(buckets, columns=["date", "group", "return", "n"])
    summary = {
        "ic_mean": float(ic_df["ic"].mean()) if not ic_df.empty else np.nan,
        "rank_ic_mean": float(ic_df["rank_ic"].mean()) if not ic_df.empty else np.nan,
        "ic_std": float(ic_df["ic"].std(ddof=1)) if len(ic_df) > 1 else np.nan,
        "observations": len(ic_df), "horizon": horizon,
        "note": "重叠的未来收益标签；均值仅为描述性统计，不代表独立显著性或交易收益。",
    }
    return ic_df, groups_df, summary


@dataclass(frozen=True)
class Config:
    factor: str = "momentum20"
    rebalance: int = 5
    top_n: int = 5
    buy_bps: float = 10
    sell_bps: float = 12
    initial_cash: float = 1_000_000
    start: str | None = None
    end: str | None = None


def backtest(panel: pd.DataFrame, config: Config) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    if config.rebalance < 1 or config.top_n < 1 or min(config.buy_bps, config.sell_bps) < 0:
        raise ValueError("调仓周期、持仓数与费率参数无效。")
    factors = preprocess(panel, config.factor)
    all_dates = sorted(factors["date"].unique())
    if len(all_dates) < 3:
        raise ValueError("至少需要三个交易日。")
    start = pd.Timestamp(config.start) if config.start else pd.Timestamp(all_dates[0])
    end = pd.Timestamp(config.end) if config.end else pd.Timestamp(all_dates[-1])
    dates = [d for d in all_dates if start <= d <= end]
    if len(dates) < 2:
        raise ValueError("回测区间少于两个交易日。")
    daily = {date: sub.set_index("asset") for date, sub in factors.groupby("date")}
    cash = config.initial_cash
    holdings: dict[str, float] = {}
    marks: dict[str, float] = {}
    ledger, trades, positions = [], [], []
    cumulative_cost = 0.0
    benchmark = 1.0
    previous_close = None
    date_index = {date: i for i, date in enumerate(all_dates)}
    for j, date in enumerate(dates):
        day = daily[date]
        close = day["close_adj"].dropna()
        open_ = day["open_adj"].dropna()
        if previous_close is not None:
            common = close.index.intersection(previous_close.index)
            if len(common):
                benchmark *= 1 + float((close.loc[common] / previous_close.loc[common] - 1).mean())
        previous_close = close
        buy_value = sell_value = cost = 0.0
        # First date is observation only. Today's open uses only yesterday's close signal.
        if j > 0 and (j - 1) % config.rebalance == 0:
            previous = daily[all_dates[date_index[date] - 1]]
            eligible = previous["value"].dropna()
            tradable = eligible.index.intersection(open_.index)
            ranked = eligible.loc[tradable].sort_values(ascending=False, kind="stable")
            chosen = list(ranked.head(config.top_n).index)
            opening_nav = cash + sum(qty * float(open_.get(asset, marks.get(asset, 0))) for asset, qty in holdings.items())
            # Frozen positions have to be funded; target allocation is across liquid capital only.
            frozen_value = sum(qty * marks.get(asset, 0) for asset, qty in holdings.items() if asset not in open_.index)
            allocation = max(0, opening_nav - frozen_value) / max(1, len(chosen))
            targets = {asset: allocation / float(open_[asset]) for asset in chosen}
            for asset in list(holdings):
                if asset not in open_.index:
                    continue
                delta = min(0.0, targets.get(asset, 0.0) - holdings[asset])
                if delta < -1e-9:
                    proceeds = -delta * float(open_[asset])
                    fee = proceeds * config.sell_bps / 10000
                    cash += proceeds - fee
                    sell_value += proceeds
                    cost += fee
                    holdings[asset] += delta
                    trades.append({"date": date, "asset": asset, "side": "sell", "amount": proceeds, "fee": fee})
                    if holdings[asset] < 1e-9:
                        del holdings[asset]
            # Pro-rata scale down buy orders if fees or frozen holdings constrain cash.
            orders = {a: max(0, qty - holdings.get(a, 0)) * float(open_[a]) for a, qty in targets.items()}
            required = sum(v * (1 + config.buy_bps / 10000) for v in orders.values())
            scale = min(1.0, max(0, cash) / required) if required else 0.0
            for asset, notional in orders.items():
                amount = notional * scale
                if amount <= 1e-9:
                    continue
                fee = amount * config.buy_bps / 10000
                cash -= amount + fee
                buy_value += amount
                cost += fee
                holdings[asset] = holdings.get(asset, 0) + amount / float(open_[asset])
                trades.append({"date": date, "asset": asset, "side": "buy", "amount": amount, "fee": fee})
        marks.update(close.to_dict())
        nav = cash + sum(qty * marks[asset] for asset, qty in holdings.items())
        prior = ledger[-1]["nav"] if ledger else config.initial_cash
        cumulative_cost += cost
        turnover = (buy_value + sell_value) / prior
        ledger.append({"date": date, "nav": nav, "return": nav / prior - 1, "benchmark": benchmark,
                       "cash": cash, "turnover": turnover, "cost": cost, "cumulative_cost": cumulative_cost,
                       "holdings": len(holdings)})
        for asset, qty in holdings.items():
            positions.append({"date": date, "asset": asset, "units": qty, "price": marks[asset],
                              "value": qty * marks[asset], "weight": qty * marks[asset] / nav})
    return pd.DataFrame(ledger), pd.DataFrame(trades, columns=["date", "asset", "side", "amount", "fee"]), pd.DataFrame(positions, columns=["date", "asset", "units", "price", "value", "weight"])


def metrics(ledger: pd.DataFrame) -> dict:
    if ledger.empty:
        return {}
    r = ledger["return"]
    wealth = ledger["nav"] / ledger["nav"].iloc[0]
    peak = wealth.cummax().clip(lower=1)
    std = r.std(ddof=1)
    return {
        "total_return": ledger["nav"].iloc[-1] / ledger["nav"].iloc[0] - 1,
        "annual_return": (ledger["nav"].iloc[-1] / ledger["nav"].iloc[0]) ** (252 / max(1, len(r) - 1)) - 1,
        "annual_volatility": std * np.sqrt(252),
        "sharpe": r.mean() / std * np.sqrt(252) if std > 0 else np.nan,
        "max_drawdown": (1 - wealth / peak).max(),
        "avg_daily_turnover": ledger["turnover"].mean(),
        "total_cost": ledger["cost"].sum(),
        "cost_ratio": (ledger["cost"] / ledger["nav"].shift(1).fillna(ledger["nav"].iloc[0])).sum(),
        "trades": int((ledger["turnover"] > 0).sum()),
    }
