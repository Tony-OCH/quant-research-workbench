"""Project 3 tests: formulas, no-look-ahead, alignment, inference and reproduction."""
from __future__ import annotations

import unittest

import numpy as np
import pandas as pd

from quantlab import checks
from quantlab.compare import (build_aligned, common_window, ic_table, nw_tstat,
                              quintile_table, quintile_summary, summarize_ic)
from quantlab.data import (clean_prices, load_snapshot, load_turnover_snapshot,
                          merge_turnover)
from quantlab.research import (Config, backtest, cross_section_z, factor_panel,
                               metrics, preprocess)


def synthetic_inputs(n_assets: int = 8, n_days: int = 80, seed: int = 2026):
    rng = np.random.default_rng(seed)
    dates = pd.bdate_range("2024-01-01", periods=n_days)
    prices, turnover = [], []
    for index in range(n_assets):
        drift = (index % 3 - 1) * 0.0004
        returns = rng.normal(drift, 0.015, n_days)
        close = (10 + index) * np.exp(np.cumsum(returns))
        open_ = close * np.exp(rng.normal(0, 0.003, n_days))
        level = 1.0 + (index % 4) * 0.5
        rate = np.abs(rng.normal(level, 0.4, n_days)) + 0.05
        for day, date in enumerate(dates):
            prices.append({"date": date, "asset": f"S{index}", "open_adj": open_[day],
                           "close_adj": close[day], "open": open_[day], "close": close[day],
                           "vol": 1000.0, "adj_factor": 1.0})
            turnover.append({"date": date, "asset": f"S{index}",
                             "turnover_rate": rate[day] * 1.4,
                             "turnover_rate_f": rate[day],
                             "volume_ratio": 1.0,
                             "circ_mv": 1e6 * (index + 1)})
    return pd.DataFrame(prices), pd.DataFrame(turnover)


class FormulaTests(unittest.TestCase):
    def setUp(self):
        self.prices, self.turnover = synthetic_inputs()

    def test_tol20_is_negative_rolling_mean(self):
        panel = factor_panel(self.prices, self.turnover)
        asset = panel[panel["asset"] == "S0"].sort_values("date")
        expected = -asset["turnover_rate_f"].rolling(20, min_periods=20).mean()
        np.testing.assert_allclose(asset["tol20"].to_numpy(), expected.to_numpy(), equal_nan=True)

    def test_reversal5_formula(self):
        panel = factor_panel(self.prices, self.turnover)
        asset = panel[panel["asset"] == "S1"].sort_values("date").reset_index(drop=True)
        expected = -(asset["close_adj"].pct_change(5, fill_method=None))
        np.testing.assert_allclose(asset["reversal5"].to_numpy(), expected.to_numpy(), equal_nan=True)

    def test_cross_section_z_winsorises_and_standardises(self):
        series = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0, 100.0, -100.0])
        z = cross_section_z(series)
        self.assertAlmostEqual(float(z.mean()), 0.0, places=12)
        self.assertLess(float(z.abs().max()), 3.0)

    def test_combo_is_half_a_plus_half_b(self):
        panel = factor_panel(self.prices, self.turnover)
        aligned, common = build_aligned(panel)
        diff = (common["zC"] - (0.5 * common["zA"] + 0.5 * common["zB"])).abs().max()
        self.assertLess(float(diff), 1e-12)
        self.assertGreater(len(common), 0)


class LookAheadTests(unittest.TestCase):
    def test_future_shock_does_not_change_past_factors(self):
        prices, turnover = synthetic_inputs()
        # After the 20/60-day warm-up, so every factor has observations on the kept rows.
        unique_dates = prices["date"].drop_duplicates().sort_values()
        cutoff = unique_dates.iloc[61]
        base = factor_panel(prices, turnover)
        shaken_prices = prices.copy()
        shaken_turnover = turnover.copy()
        for frame, columns, factor in ((shaken_prices, ["close_adj", "open_adj"], 2.0),
                                       (shaken_turnover, ["turnover_rate_f", "turnover_rate"], 3.0)):
            mask = frame["date"] > cutoff
            for column in columns:
                frame.loc[mask, column] = frame.loc[mask, column] * factor
        shaken = factor_panel(shaken_prices, shaken_turnover)
        factors = ["reversal5", "tol20", "tol60", "toa20", "toc5", "combo_ab", "tol20_resid"]
        before = base[base["date"] <= cutoff]
        after = shaken[shaken["date"] <= cutoff]
        merged = before.merge(after, on=["date", "asset"], suffixes=("_a", "_b"))
        for factor in factors:
            diff = (merged[f"{factor}_a"] - merged[f"{factor}_b"]).abs().max()
            self.assertLess(float(diff), 1e-10, msg=factor)

    def test_label_uses_future_close_only(self):
        prices, turnover = synthetic_inputs()
        panel = factor_panel(prices, turnover)
        checked = checks.label_check(panel)
        self.assertTrue(checked["pass"])


class InferenceTests(unittest.TestCase):
    def test_nw_tstat_equals_naive_for_white_noise_lag0(self):
        rng = np.random.default_rng(7)
        values = pd.Series(rng.normal(0.1, 1.0, 500))
        # nw_tstat uses the population variance (1/n), matching the HAC estimator.
        naive = values.mean() / (values.std(ddof=0) / np.sqrt(len(values)))
        self.assertAlmostEqual(nw_tstat(values, lag=0), float(naive), places=8)

    def test_ic_and_quintiles_recover_monotone_signal(self):
        rng = np.random.default_rng(11)
        rows = []
        dates = pd.bdate_range("2024-01-01", periods=40)
        for date in dates:
            scores = rng.normal(size=20)
            for index, score in enumerate(scores):
                rows.append({"date": date, "asset": f"S{index}", "score": score,
                             "fwd5": 0.01 * score + rng.normal(0, 0.001)})
        frame = pd.DataFrame(rows)
        summary = summarize_ic(ic_table(frame, "score"))
        self.assertGreater(summary["rank_ic_mean"], 0.9)
        self.assertGreater(quintile_summary(quintile_table(frame, "score"))["q5_minus_q1"], 0.0)


class ControlAlignmentTests(unittest.TestCase):
    """Regression test for the merge-resets-index bug that mis-aligned vol20."""

    def test_vol20_matches_independent_rolling_std(self):
        prices, turnover = synthetic_inputs()
        panel = factor_panel(prices, turnover)
        for asset in ("S0", "S5"):
            subset = panel[panel["asset"] == asset].sort_values("date").reset_index(drop=True)
            expected = (subset["close_adj"].pct_change(fill_method=None)
                        .rolling(20, min_periods=20).std())
            np.testing.assert_allclose(subset["vol20"].to_numpy(), expected.to_numpy(),
                                       equal_nan=True, atol=1e-15)

    def test_vol20_has_no_nans_after_warmup(self):
        prices, turnover = synthetic_inputs()
        panel = factor_panel(prices, turnover)
        tail = panel[panel["date"] >= panel["date"].sort_values().unique()[25]]
        self.assertEqual(int(tail["vol20"].isna().sum()), 0)


class BacktestTests(unittest.TestCase):
    def test_next_open_execution_and_cost_ledger(self):
        prices, turnover = synthetic_inputs(n_assets=10, n_days=100)
        panel = factor_panel(prices, turnover)
        free_ledger, _, _ = backtest(panel, Config(factor="tol20", rebalance=5, top_n=3,
                                                   buy_bps=0, sell_bps=0))
        paid_ledger, trades, positions = backtest(
            panel, Config(factor="tol20", rebalance=5, top_n=3, buy_bps=10, sell_bps=12))
        self.assertLess(paid_ledger.iloc[-1]["nav"], free_ledger.iloc[-1]["nav"])
        self.assertGreater(len(trades), 0)
        self.assertGreater(len(positions), 0)
        self.assertAlmostEqual(float(trades["fee"].sum()), float(paid_ledger["cost"].sum()))
        self.assertAlmostEqual(metrics(paid_ledger)["total_return"],
                               paid_ledger.iloc[-1]["nav"] / paid_ledger.iloc[0]["nav"] - 1)


class RealSnapshotTests(unittest.TestCase):
    """Integration test on the frozen submission snapshots (no network)."""

    @classmethod
    def setUpClass(cls):
        raw, metadata = load_snapshot(seed_only=True)
        cls.prices, cls.price_quality = clean_prices(raw, metadata)
        cls.turnover, cls.turnover_metadata = load_turnover_snapshot()
        _, cls.turnover_quality = merge_turnover(cls.prices, cls.turnover)
        cls.panel = factor_panel(cls.prices, cls.turnover)

    def test_snapshot_coverage_and_dates(self):
        self.assertEqual(self.price_quality["assets"], 20)
        self.assertEqual(self.price_quality["dates"], 945)
        self.assertEqual(float(self.turnover_quality["coverage"]), 1.0)
        self.assertEqual(int(self.panel["turnover_rate_f"].isna().sum()), 0)

    def test_real_pipeline_checks_pass(self):
        aligned, common = build_aligned(self.panel)
        start, end = common_window(aligned)
        result = checks.run_checks(self.prices, self.turnover, self.panel, common,
                                   self.turnover_quality, self.price_quality,
                                   self.turnover_metadata)
        self.assertTrue(result["passed"], msg=str(result)[:800])
        self.assertGreater(len(common), 18000)
        self.assertEqual(start, "2023-02-06")


if __name__ == "__main__":
    unittest.main()
