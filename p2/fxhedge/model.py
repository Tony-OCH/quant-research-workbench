from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.optimize import minimize

ORIGINAL_EUROPE = {
    "non_us": {"two_asset_es": 0.0296, "three_asset_es": 0.0182},
    "us": {"two_asset_es": 0.0352, "three_asset_es": 0.0196},
}


@dataclass(frozen=True)
class OptimizationResult:
    weights: np.ndarray
    es: float
    success: bool


def expected_shortfall(returns: np.ndarray | pd.Series, alpha: float = 0.10) -> float:
    """Historical expected shortfall as a positive loss number."""
    values = np.asarray(returns, dtype=float)
    values = values[np.isfinite(values)]
    if values.size == 0:
        return float("nan")
    count = max(1, int(np.ceil(alpha * values.size)))
    tail = np.partition(values, count - 1)[:count]
    return float(-tail.mean())


def conditional_expected_shortfall(
    portfolio_returns: np.ndarray | pd.Series,
    equity_returns: np.ndarray | pd.Series,
    alpha: float = 0.10,
) -> float:
    portfolio = np.asarray(portfolio_returns, dtype=float)
    equity = np.asarray(equity_returns, dtype=float)
    threshold = np.quantile(equity, alpha)
    stressed = portfolio[equity <= threshold]
    return expected_shortfall(stressed, alpha)


def build_asset_returns(returns: pd.DataFrame, investor: str, three_asset: bool) -> pd.DataFrame:
    """Map gold, equity and FX returns to the paper's investor-currency formulas."""
    rg = returns["gold"]
    rs = returns["equity"]
    re = returns["fx"]  # Local currency per USD; an increase means local depreciation.
    if investor == "non_us":
        assets = {"Gold": rg + re, "Equity": rs}
        if three_asset:
            assets = {"Gold": rg + re, "FX": re, "Equity": rs}
    elif investor == "us":
        assets = {"Gold": rg, "Equity": rs - re}
        if three_asset:
            assets = {"Gold": rg, "FX": -re, "Equity": rs - re}
    else:
        raise ValueError("investor must be 'non_us' or 'us'")
    return pd.DataFrame(assets, index=returns.index)


def optimize_es(
    asset_returns: pd.DataFrame,
    alpha: float = 0.10,
    previous_weights: np.ndarray | None = None,
    turnover_penalty: float = 0.0,
) -> OptimizationResult:
    values = asset_returns.to_numpy(dtype=float)
    n_assets = values.shape[1]
    starts = [np.repeat(1 / n_assets, n_assets)]
    starts.extend(np.eye(n_assets))
    if previous_weights is not None:
        starts.insert(0, np.asarray(previous_weights, dtype=float))

    def objective(weights: np.ndarray) -> float:
        score = expected_shortfall(values @ weights, alpha)
        if previous_weights is not None and turnover_penalty > 0:
            score += turnover_penalty * np.abs(weights - previous_weights).sum()
        return score

    constraint = {"type": "eq", "fun": lambda w: w.sum() - 1.0}
    best = None
    for start in starts:
        result = minimize(
            objective,
            start,
            method="SLSQP",
            bounds=[(0.0, 1.0)] * n_assets,
            constraints=constraint,
            options={"maxiter": 800, "ftol": 1e-12},
        )
        if best is None or result.fun < best.fun:
            best = result
    weights = np.clip(best.x, 0.0, 1.0)
    weights = weights / weights.sum()
    return OptimizationResult(weights, expected_shortfall(values @ weights, alpha), bool(best.success))


def _evaluate(
    train: pd.DataFrame,
    test: pd.DataFrame,
    investor: str,
    three_asset: bool,
    alpha: float,
) -> dict:
    train_assets = build_asset_returns(train, investor, three_asset)
    test_assets = build_asset_returns(test, investor, three_asset)
    optimized = optimize_es(train_assets, alpha)
    train_portfolio = train_assets.to_numpy() @ optimized.weights
    test_portfolio = test_assets.to_numpy() @ optimized.weights
    weights = dict(zip(train_assets.columns, optimized.weights))
    return {
        "weights": weights,
        "train_es": expected_shortfall(train_portfolio, alpha),
        "test_es": expected_shortfall(test_portfolio, alpha),
        "train_coes": conditional_expected_shortfall(train_portfolio, train["equity"], alpha),
        "test_coes": conditional_expected_shortfall(test_portfolio, test["equity"], alpha),
        "train_returns": pd.Series(train_portfolio, index=train.index),
        "test_returns": pd.Series(test_portfolio, index=test.index),
        "success": optimized.success,
    }


def bootstrap_benefit_ci(
    two_returns: pd.Series,
    three_returns: pd.Series,
    alpha: float = 0.10,
    samples: int = 1000,
    seed: int = 2026,
) -> tuple[float, float]:
    rng = np.random.default_rng(seed)
    n = len(two_returns)
    benefits = np.empty(samples)
    two = two_returns.to_numpy()
    three = three_returns.to_numpy()
    for i in range(samples):
        idx = rng.integers(0, n, n)
        benefits[i] = expected_shortfall(two[idx], alpha) - expected_shortfall(three[idx], alpha)
    return tuple(np.quantile(benefits, [0.025, 0.975]))


def run_core_replication(
    returns: pd.DataFrame,
    alpha: float = 0.10,
    train_end: str = "2019-12-31",
) -> dict:
    train = returns.loc[:train_end]
    test = returns.loc[pd.Timestamp(train_end) + pd.Timedelta(days=1) :]
    output = {"train": train, "test": test, "investors": {}}
    for investor in ("non_us", "us"):
        two = _evaluate(train, test, investor, False, alpha)
        three = _evaluate(train, test, investor, True, alpha)
        ci = bootstrap_benefit_ci(two["test_returns"], three["test_returns"], alpha)
        output["investors"][investor] = {"two": two, "three": three, "test_benefit_ci": ci}
    return output


def rolling_backtest(
    returns: pd.DataFrame,
    investor: str = "non_us",
    alpha: float = 0.10,
    start: str = "2020-01-01",
    lookback_weeks: int = 156,
    rebalance_weeks: int = 13,
    turnover_penalty: float = 0.0,
    cost_bps: float = 10.0,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    assets = build_asset_returns(returns, investor, True)
    start_pos = int(assets.index.searchsorted(pd.Timestamp(start)))
    portfolio = pd.Series(index=assets.index[start_pos:], dtype=float)
    weight_rows = []
    previous = np.repeat(1 / assets.shape[1], assets.shape[1])
    for pos in range(start_pos, len(assets), rebalance_weeks):
        history = assets.iloc[max(0, pos - lookback_weeks) : pos]
        if len(history) < 52:
            continue
        optimized = optimize_es(history, alpha, previous, turnover_penalty)
        weights = optimized.weights
        end = min(pos + rebalance_weeks, len(assets))
        block = assets.iloc[pos:end].to_numpy() @ weights
        turnover = float(np.abs(weights - previous).sum())
        if block.size:
            block[0] -= turnover * cost_bps / 10000.0
            portfolio.iloc[pos - start_pos : end - start_pos] = block
        row = {"date": assets.index[pos], "turnover": turnover, "model_es": optimized.es}
        row.update(dict(zip(assets.columns, weights)))
        weight_rows.append(row)
        previous = weights
    portfolio = portfolio.dropna()
    detail = pd.DataFrame(weight_rows).set_index("date")
    result = pd.DataFrame({"return": portfolio, "wealth": np.exp(portfolio.cumsum())})
    return result, detail
