import unittest

import numpy as np
import pandas as pd

from fxhedge.data import load_weekly_prices, weekly_log_returns
from fxhedge.model import build_asset_returns, expected_shortfall, optimize_es, run_core_replication


class FxHedgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.returns = weekly_log_returns(load_weekly_prices())

    def test_snapshot_is_aligned_and_positive(self):
        prices = load_weekly_prices()
        self.assertGreater(len(prices), 500)
        self.assertTrue((prices > 0).all().all())
        self.assertFalse(prices.isna().any().any())

    def test_es_tail_definition(self):
        values = np.array([-0.04, -0.03, -0.02, 0.01, 0.02])
        self.assertAlmostEqual(expected_shortfall(values, 0.40), 0.035)

    def test_currency_formulas(self):
        sample = pd.DataFrame({"gold": [0.01], "equity": [0.02], "fx": [0.03]})
        local = build_asset_returns(sample, "non_us", True).iloc[0]
        usd = build_asset_returns(sample, "us", True).iloc[0]
        self.assertAlmostEqual(local["Gold"], 0.04)
        self.assertAlmostEqual(local["FX"], 0.03)
        self.assertAlmostEqual(usd["Equity"], -0.01)
        self.assertAlmostEqual(usd["FX"], -0.03)

    def test_optimizer_respects_simplex(self):
        assets = build_asset_returns(self.returns.loc[:"2019-12-31"], "non_us", True)
        result = optimize_es(assets)
        self.assertAlmostEqual(result.weights.sum(), 1.0, places=8)
        self.assertTrue((result.weights >= 0).all())
        self.assertTrue((result.weights <= 1).all())

    def test_core_direction_replicates_out_of_sample(self):
        result = run_core_replication(self.returns)
        for investor in ("non_us", "us"):
            section = result["investors"][investor]
            self.assertLess(section["three"]["test_es"], section["two"]["test_es"])
            self.assertGreater(section["test_benefit_ci"][0], 0.0)


if __name__ == "__main__":
    unittest.main()
