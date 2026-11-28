from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

FACTOR_CARDS = {
    "momentum20": {"name": "20日动量", "hypothesis": "中期趋势延续", "formula": "C[t]/C[t-20]-1", "window": 20, "direction": "+", "failure": "反转行情或趋势拥挤"},
    "reversal5": {"name": "5日反转", "hypothesis": "短期过度反应修复", "formula": "-(C[t]/C[t-5]-1)", "window": 5, "direction": "+", "failure": "单边快速趋势"},
    "lowvol20": {"name": "20日低波动", "hypothesis": "低风险资产的稳健溢价", "formula": "-std(r[t-19:t])", "window": 20, "direction": "+", "failure": "高波动板块领涨"},
}

# Project 3 factor cards.  All turnover factors follow the P1 convention:
# higher score = higher expected future return, and every input uses only
# information observable at the close of day t.  turnover_rate_f is the
# free-float turnover rate in percent; the raw field is known after the close
# of t and is executed at the open of t+1 by the shared P1 backtester.
P3_FACTOR_CARDS = {
    "tol20": {"name": "换手率因子（20日）", "hypothesis": "低换手→关注不足/流动性溢价→未来收益更高",
              "formula": "-mean(turnover_rate_f[t-19:t])", "window": 20, "direction": "+",
              "failure": "高换手成长/主题行情；低换手只是低波动或大规模的代理"},
    "tol5": {"name": "换手率因子（5日，窗口诊断）", "hypothesis": "同 TOL20，窗口更短",
             "formula": "-mean(turnover_rate_f[t-4:t])", "window": 5, "direction": "+",
             "failure": "噪声更大，换手率事件驱动"},
    "tol60": {"name": "换手率因子（60日，窗口诊断）", "hypothesis": "同 TOL20，窗口更长",
              "formula": "-mean(turnover_rate_f[t-59:t])", "window": 60, "direction": "+",
              "failure": "对风格切换反应慢"},
    "tol120": {"name": "换手率因子（120日，窗口诊断）", "hypothesis": "同 TOL20，半年度口径",
               "formula": "-mean(turnover_rate_f[t-119:t])", "window": 120, "direction": "+",
               "failure": "样本前段缺失多，覆盖下降"},
    "tol20_total": {"name": "总股本换手率因子（口径诊断）", "hypothesis": "同 TOL20，用总股本换手率",
                    "formula": "-mean(turnover_rate[t-19:t])", "window": 20, "direction": "+",
                    "failure": "自由流通比例差异大时口径失真"},
    "toa20": {"name": "异常换手率（变体）", "hypothesis": "换手率突增→过度关注→未来收益低",
              "formula": "-log(turnover_rate_f[t]/mean(turnover_rate_f[t-19:t]))", "window": 20,
              "direction": "+", "failure": "高换手对应短期动量而非反转"},
    "tov20": {"name": "换手率波动（诊断）", "hypothesis": "交易活跃度不稳定→风险溢价",
              "formula": "-std(turnover_rate_f[t-19:t])", "window": 20, "direction": "+",
              "failure": "与低波动因子高度重叠"},
    "toc5": {"name": "换手率条件反转（变体，slide 设计）", "hypothesis": "低换手下短期反转更强",
             "formula": "z(-(C[t]/C[t-5]-1)) * (1 - pct_rank(mean(turnover_rate_f[t-19:t])))",
             "window": 20, "direction": "+", "failure": "反转本身失效或换手率不调节反转"},
    "toc5_hi": {"name": "高换手条件反转（反例）", "hypothesis": "高换手下反转更强（反向设定）",
                "formula": "z(-(C[t]/C[t-5]-1)) * pct_rank(mean(turnover_rate_f[t-19:t]))",
                "window": 20, "direction": "+", "failure": "与 toc5 互为反例，检验调节方向"},
    "combo_ab": {"name": "基准+新因子等权合成", "hypothesis": "两因子信息互补",
                 "formula": "0.5*z(reversal5) + 0.5*z(tol20)", "window": 20, "direction": "+",
                 "failure": "两因子同向拥挤或新因子无增量"},
    "tol20_resid": {"name": "换手率残差（增量诊断）", "hypothesis": "剔除规模/波动暴露后的换手率仍有信息",
                    "formula": "TOL20 对 log(circ_mv)、20日波动做逐日截面回归的残差", "window": 20,
                    "direction": "+", "failure": "残差被噪声主导"},
}
FACTOR_CARDS = {**FACTOR_CARDS, **P3_FACTOR_CARDS}


def cross_section_z(series: pd.Series) -> pd.Series:
    """P1's daily preprocessing: 2.5%/97.5% winsorize then Z-score."""
    if series.notna().sum() < 5:
        return pd.Series(np.nan, index=series.index)
    lo, hi = series.quantile([0.025, 0.975])
    clipped = series.clip(lo, hi)
    std = clipped.std(ddof=0)
    return (clipped - clipped.mean()) / std if std > 0 else pd.Series(np.nan, index=series.index)


def _cross_section_residual(frame: pd.DataFrame, y: str, xs: list[str]) -> pd.Series:
    """Daily cross-sectional OLS residual of y on xs (used for the orthogonal factor)."""
    out = pd.Series(np.nan, index=frame.index)
    for _, day in frame.groupby("date"):
        sample = day[[y, *xs]].dropna()
        if len(sample) < 8:
            continue
        matrix = np.column_stack([np.ones(len(sample))] + [sample[x].to_numpy(float) for x in xs])
        beta, *_ = np.linalg.lstsq(matrix, sample[y].to_numpy(float), rcond=None)
        out.loc[sample.index] = sample[y].to_numpy(float) - matrix @ beta
    return out


def factor_panel(prices: pd.DataFrame, turnover: pd.DataFrame | None = None) -> pd.DataFrame:
    """P1 factor panel plus the Project 3 turnover family.

    ``prices`` is the output of :func:`quantlab.data.clean_prices`.  When the
    frozen daily_basic snapshot is passed in, the turnover columns are merged
    on (asset, date) and every turnover factor uses data up to and including
    day t only (the shared backtester then executes at the open of t+1).
    """
    df = prices.sort_values(["asset", "date"]).copy()
    by_asset = df.groupby("asset")["close_adj"]
    returns = by_asset.pct_change(fill_method=None)
    df["momentum20"] = by_asset.pct_change(20, fill_method=None)
    df["reversal5"] = -by_asset.pct_change(5, fill_method=None)
    df["lowvol20"] = -returns.groupby(df["asset"]).transform(lambda s: s.rolling(20, min_periods=20).std())
    # Volatility control must be computed before the merge below: DataFrame.merge
    # resets the index, so grouping the pre-merge `returns` Series by the
    # post-merge asset column would silently mis-align assets.
    df["vol20"] = returns.groupby(df["asset"]).transform(
        lambda s: s.rolling(20, min_periods=20).std())
    if turnover is None:
        return df

    fields = [column for column in ("turnover_rate", "turnover_rate_f", "volume_ratio", "circ_mv")
              if column in turnover.columns]
    right = turnover[["asset", "date", *fields]].copy()
    df = df.merge(right, on=["asset", "date"], how="left", validate="one_to_one")
    asset = df["asset"]

    def roll(series: pd.Series, window: int, statistic: str = "mean") -> pd.Series:
        return series.groupby(asset).transform(
            lambda s: getattr(s.rolling(window, min_periods=window), statistic)())

    turnover_f = df["turnover_rate_f"]
    ma5, ma20, ma60, ma120 = (roll(turnover_f, window) for window in (5, 20, 60, 120))
    df["turnover_f_ma20"] = ma20
    df["tol5"] = -ma5
    df["tol20"] = -ma20
    df["tol60"] = -ma60
    df["tol120"] = -ma120
    df["tol20_total"] = -roll(df["turnover_rate"], 20)
    df["toa20"] = -np.log(turnover_f.where(turnover_f > 0) / ma20.where(ma20 > 0))
    df["tov20"] = -roll(turnover_f, 20, "std")
    df["log_size"] = np.log(df["circ_mv"].where(df["circ_mv"] > 0))
    df["z_vol20"] = df.groupby("date")["vol20"].transform(cross_section_z)
    df["z_log_size"] = df.groupby("date")["log_size"].transform(cross_section_z)

    z_reversal = df.groupby("date")["reversal5"].transform(cross_section_z)
    turnover_level = -df["tol20"]  # positive: 20-day average free-float turnover
    quantile = turnover_level.groupby(df["date"]).rank(pct=True)
    df["toc5"] = z_reversal * (1.0 - quantile)
    df["toc5_hi"] = z_reversal * quantile
    z_turnover = df.groupby("date")["tol20"].transform(cross_section_z)
    df["combo_ab"] = 0.5 * z_reversal + 0.5 * z_turnover
    # Diagnostic only: turnover stripped of size and volatility exposure.
    df["tol20_resid"] = _cross_section_residual(df, "tol20", ["log_size", "vol20"])
    return df


def preprocess(panel: pd.DataFrame, factor: str, pre_normalized: bool = False) -> pd.DataFrame:
    if factor not in FACTOR_CARDS:
        raise ValueError(f"未知因子: {factor}")
    df = panel[["date", "asset", factor, "close_adj", "open_adj"]].copy()
    df = df.rename(columns={factor: "raw_value"})
    if pre_normalized:
        # combo and residual columns are already cross-sectionally scaled by
        # construction; re-standardising would only add rank-preserving noise.
        df["value"] = df["raw_value"]
    else:
        df["value"] = df.groupby("date")["raw_value"].transform(cross_section_z)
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
        rank_ic = day["value"].rank().corr(day["forward_return"].rank())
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


# Small in-process caches: the P3 study runs the same factor through many
# sub-period / cost scenarios.  Panels are never mutated after construction,
# so caching the preprocessed frame and the per-date lookup is safe here.
_PREPROCESS_CACHE: dict[tuple[int, str, bool], pd.DataFrame] = {}
_DAILY_CACHE: dict[int, dict] = {}


def _cached_preprocess(panel: pd.DataFrame, factor: str, pre_normalized: bool) -> pd.DataFrame:
    key = (id(panel), factor, pre_normalized)
    if key not in _PREPROCESS_CACHE:
        _PREPROCESS_CACHE[key] = preprocess(panel, factor, pre_normalized)
    return _PREPROCESS_CACHE[key]


def _daily_panels(factors: pd.DataFrame) -> dict:
    key = id(factors)
    if key not in _DAILY_CACHE:
        _DAILY_CACHE[key] = {date: sub.set_index("asset")
                             for date, sub in factors.groupby("date")}
    return _DAILY_CACHE[key]


@dataclass(frozen=True)
class Config:
    factor: str = "momentum20"
    pre_normalized: bool = False  # True for combo_ab / tol20_resid (already scaled)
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
    factors = _cached_preprocess(panel, config.factor, config.pre_normalized)
    all_dates = sorted(factors["date"].unique())
    if len(all_dates) < 3:
        raise ValueError("至少需要三个交易日。")
    start = pd.Timestamp(config.start) if config.start else pd.Timestamp(all_dates[0])
    end = pd.Timestamp(config.end) if config.end else pd.Timestamp(all_dates[-1])
    dates = [d for d in all_dates if start <= d <= end]
    if len(dates) < 2:
        raise ValueError("回测区间少于两个交易日。")
    daily = _daily_panels(factors)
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
