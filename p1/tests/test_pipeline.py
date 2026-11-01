import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
import pandas as pd

from quantlab import data
from quantlab.auth import password_matches
from quantlab.data import clean_prices
from quantlab.research import Config, backtest, diagnose, factor_panel, metrics


def small_panel():
    dates = pd.bdate_range("2024-01-01", periods=28)
    rows = []
    for i, asset in enumerate(["A", "B", "C", "D", "E", "F"]):
        for j, date in enumerate(dates):
            price = (10 + i) * (1.004 + i * 0.001) ** j
            rows.append({"date": date, "asset": asset, "open_adj": price,
                         "close_adj": price, "open": price, "close": price})
    return pd.DataFrame(rows)


class PipelineTests(unittest.TestCase):
    def test_admin_password_supports_unicode(self):
        self.assertTrue(password_matches("中文密码123", "中文密码123"))
        self.assertFalse(password_matches("中文密码124", "中文密码123"))
        self.assertFalse(password_matches("anything", ""))

    def test_private_token_roundtrip(self):
        with TemporaryDirectory() as folder:
            secret = Path(folder) / ".streamlit" / "secrets.toml"
            with patch.object(data, "SECRETS", secret):
                data.save_token("abcdefghijklmnopqrstuvwxyz123456")
                self.assertEqual(data.load_saved_token(), "abcdefghijklmnopqrstuvwxyz123456")
                self.assertNotIn("token", secret.parent.parent.as_posix().lower())

    def test_cloud_snapshot_ignores_stale_raw_files(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            raw_dir = root / "raw"
            seed_dir = root / "seed"
            raw_dir.mkdir()
            seed_dir.mkdir()
            columns = ["ts_code", "trade_date", "open", "close", "vol", "adj_factor"]
            pd.DataFrame([["A", "20240924", 1, 1, 1, 1]], columns=columns).to_csv(
                raw_dir / "tushare_daily.csv", index=False
            )
            pd.DataFrame([["A", "20261030", 2, 2, 2, 1]], columns=columns).to_csv(
                seed_dir / "tushare_daily.csv", index=False
            )
            (raw_dir / "metadata.json").write_text(json.dumps({"reference_date": "20240924"}))
            (seed_dir / "metadata.json").write_text(json.dumps({"reference_date": "20261030"}))
            with patch.object(data, "RAW", raw_dir), patch.object(data, "SEED", seed_dir):
                snapshot, metadata = data.load_snapshot(seed_only=True)
            self.assertEqual(snapshot.iloc[0]["trade_date"], "20261030")
            self.assertEqual(metadata["reference_date"], "20261030")

    def test_adjustment_reconciles_split(self):
        raw = pd.DataFrame({"ts_code": ["A", "A"], "trade_date": ["20240102", "20240103"],
                            "open": [20, 10], "close": [20, 10], "vol": [100, 200],
                            "adj_factor": [1, 2]})
        clean, quality = clean_prices(raw, {"source": "test", "sample": True})
        self.assertEqual(quality["clean_rows"], 2)
        self.assertAlmostEqual(clean.iloc[0]["close_adj"], clean.iloc[1]["close_adj"])

    def test_factor_is_past_only(self):
        panel = small_panel()
        original = factor_panel(panel)
        altered = panel.copy()
        altered.loc[altered["date"] == altered["date"].max(), "close_adj"] *= 100
        changed = factor_panel(altered)
        prior = original["date"] < original["date"].max()
        np.testing.assert_allclose(original.loc[prior, "momentum20"], changed.loc[prior, "momentum20"], equal_nan=True)

    def test_factor_diagnostics_without_optional_scipy(self):
        ic, groups, summary = diagnose(factor_panel(small_panel()), "momentum20")
        self.assertFalse(ic.empty)
        self.assertFalse(groups.empty)
        self.assertTrue(np.isfinite(summary["rank_ic_mean"]))

    def test_next_open_execution_and_fees(self):
        panel = factor_panel(small_panel())
        free, free_trades, _ = backtest(panel, Config(top_n=2, buy_bps=0, sell_bps=0))
        paid, trades, positions = backtest(panel, Config(top_n=2, buy_bps=10, sell_bps=12))
        first_trade = trades.iloc[0]["date"]
        self.assertGreater(first_trade, panel["date"].iloc[20])
        self.assertEqual(float(paid.loc[paid["date"] < first_trade, "cost"].sum()), 0)
        self.assertAlmostEqual(trades["fee"].sum(), paid["cost"].sum())
        self.assertLess(paid.iloc[-1]["nav"], free.iloc[-1]["nav"])
        self.assertGreater(len(free_trades), 0)
        self.assertGreater(len(positions), 0)
        self.assertAlmostEqual(metrics(paid)["total_return"], paid.iloc[-1]["nav"] / paid.iloc[0]["nav"] - 1)


if __name__ == "__main__":
    unittest.main()
