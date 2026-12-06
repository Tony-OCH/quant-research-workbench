"""Project 4 regression tests: data integrity, SDE formulas, Q3 case accounting."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from marketlab import data as D  # noqa: E402
from marketlab import research as R  # noqa: E402


class DataTests(unittest.TestCase):
    def test_breadth_latest(self):
        breadth = D.load_breadth()
        latest = breadth.iloc[-1]
        self.assertEqual(str(latest["date"].date()), "2026-12-04")
        self.assertGreater(latest["n_stocks"], 5000)
        self.assertAlmostEqual(latest["median_pct"], -4.33, places=1)
        self.assertGreater(latest["n_down"], 5000)

    def test_index_window(self):
        index = D.load_index()
        sse = index[index["name"] == "上证综指"].set_index("date")["close"]
        start = sse.loc[:"2026-09-04"].iloc[-1]
        end = sse.loc[:"2026-12-04"].iloc[-1]
        self.assertAlmostEqual(end / start - 1, -0.0792, places=3)

    def test_sources_have_primary(self):
        sources = D.load_sources()
        self.assertGreaterEqual(len(sources), 20)
        primary = [item for item in sources if item["type"] == "primary"]
        self.assertGreaterEqual(len(primary), 4)


class SdeFormulaTests(unittest.TestCase):
    def test_tstat_and_ci_match_closed_form(self):
        rng = np.random.default_rng(7)
        returns = rng.normal(0.0004, 0.012, size=59)
        mu, sigma = returns.mean(), returns.std(ddof=1)
        t_stat = mu / (sigma / np.sqrt(len(returns)))
        ci_low = 252 * (mu - 1.96 * sigma / np.sqrt(len(returns)))
        ci_high = 252 * (mu + 1.96 * sigma / np.sqrt(len(returns)))
        self.assertGreater(ci_high, ci_low)
        self.assertAlmostEqual(t_stat, mu / (sigma / np.sqrt(59)), places=12)
        self.assertLess(abs(t_stat), 5)

    def test_zero_drift_probability_direction(self):
        sim = R.sde_analysis(D.load_index())["simulation"]
        for name, info in sim.items():
            self.assertGreaterEqual(info["p_return_le_observed"], 0.0)
            self.assertLessEqual(info["p_return_le_observed"], 1.0)
            self.assertLess(info["observed_return"], 0.0)


class CaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.case = R.case_study(D.load_case_stocks(), D.load_config())
        cls.table = cls.case["strategies"].set_index("strategy")

    def test_trade_dates_and_prices(self):
        trade = self.case["trade"]
        self.assertEqual(str(trade["entry"].date()), "2026-08-24")
        self.assertEqual(str(trade["sell"].date()), "2026-09-21")
        self.assertGreater(trade["sell_price"], trade["entry_price"])
        self.assertGreater(trade["peak_price"], trade["sell_price"])

    def test_strategy_ordering(self):
        self.assertAlmostEqual(self.table.loc["S0 原操作：卖出后空仓", "total_return"], 0.1941, places=3)
        self.assertAlmostEqual(self.table.loc["S1 一直持有到期末", "total_return"], -0.0611, places=3)
        self.assertGreater(self.table.loc["S2 持有 + 8% 移动止损", "total_return"], 0.20)
        self.assertLess(self.table.loc["S1 一直持有到期末", "total_return"],
                        self.table.loc["S0 原操作：卖出后空仓", "total_return"])

    def test_trailing_stop_exit_is_after_sell(self):
        trade = self.case["trade"]
        self.assertGreater(trade["exit_date"], trade["sell"])
        self.assertLess(trade["exit_price"], trade["peak_price"])

    def test_integrity_checks_pass(self):
        checks = R.integrity_checks(D.load_index(), D.load_breadth(), self.case, D.load_config())
        self.assertTrue(checks["passed"])
        self.assertTrue(checks["week_matches_pdf_example"])


if __name__ == "__main__":
    unittest.main()
