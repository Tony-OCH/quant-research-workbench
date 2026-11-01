from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from fxhedge.data import data_quality_summary, load_weekly_prices, weekly_log_returns
from fxhedge.model import ORIGINAL_EUROPE, expected_shortfall, rolling_backtest, run_core_replication

ROOT = Path(__file__).resolve().parent
RESULTS = ROOT / "results"


def pct(value: float) -> float:
    return 100.0 * float(value)


def main() -> None:
    RESULTS.mkdir(exist_ok=True)
    prices = load_weekly_prices()
    returns = weekly_log_returns(prices)
    replication = run_core_replication(returns)

    rows = []
    weight_rows = []
    for investor, label in (("non_us", "Non-US investor"), ("us", "US investor")):
        original = ORIGINAL_EUROPE[investor]
        result = replication["investors"][investor]
        for model, model_label in (("two", "Two assets"), ("three", "Three assets")):
            item = result[model]
            original_es = original[f"{model}_asset_es"]
            rows.append(
                {
                    "investor": label,
                    "model": model_label,
                    "paper_es_pct": pct(original_es),
                    "replication_train_es_pct": pct(item["train_es"]),
                    "replication_oos_es_pct": pct(item["test_es"]),
                    "train_coes_pct": pct(item["train_coes"]),
                    "oos_coes_pct": pct(item["test_coes"]),
                }
            )
            for asset, weight in item["weights"].items():
                weight_rows.append(
                    {"investor": label, "model": model_label, "asset": asset, "weight_pct": pct(weight)}
                )
    comparison = pd.DataFrame(rows)
    comparison.to_csv(RESULTS / "core_comparison.csv", index=False)
    pd.DataFrame(weight_rows).to_csv(RESULTS / "optimal_weights.csv", index=False)
    data_quality_summary().to_csv(RESULTS / "data_quality.csv", index=False)
    prices.to_csv(RESULTS / "weekly_prices.csv", index_label="date")
    returns.to_csv(RESULTS / "weekly_returns.csv", index_label="date")

    baseline, baseline_weights = rolling_backtest(returns, lookback_weeks=156)
    responsive, responsive_weights = rolling_backtest(returns, lookback_weeks=104)
    rolling = pd.concat(
        [baseline.add_prefix("baseline_"), responsive.add_prefix("responsive_")], axis=1
    ).dropna()
    rolling.to_csv(RESULTS / "rolling_backtest.csv", index_label="date")
    baseline_weights.to_csv(RESULTS / "rolling_weights_156w.csv", index_label="date")
    responsive_weights.to_csv(RESULTS / "rolling_weights_104w.csv", index_label="date")

    extension = pd.DataFrame(
        [
            {
                "strategy": "Baseline 156-week lookback",
                "oos_es_pct": pct(expected_shortfall(baseline["return"])),
                "annualized_log_return_pct": pct(baseline["return"].mean() * 52),
                "total_turnover": baseline_weights["turnover"].sum(),
                "terminal_wealth": baseline["wealth"].iloc[-1],
            },
            {
                "strategy": "Responsive 104-week lookback",
                "oos_es_pct": pct(expected_shortfall(responsive["return"])),
                "annualized_log_return_pct": pct(responsive["return"].mean() * 52),
                "total_turnover": responsive_weights["turnover"].sum(),
                "terminal_wealth": responsive["wealth"].iloc[-1],
            },
        ]
    )
    extension.to_csv(RESULTS / "controlled_extension.csv", index=False)

    summary = {
        "sample": {
            "weekly_start": returns.index.min().date().isoformat(),
            "weekly_end": returns.index.max().date().isoformat(),
            "weekly_rows": len(returns),
            "train_rows": len(replication["train"]),
            "test_rows": len(replication["test"]),
        },
        "alpha": 0.10,
        "seed": 2026,
        "cost_bps": 10.0,
        "non_us_oos_benefit_pct_point": pct(
            replication["investors"]["non_us"]["two"]["test_es"]
            - replication["investors"]["non_us"]["three"]["test_es"]
        ),
        "us_oos_benefit_pct_point": pct(
            replication["investors"]["us"]["two"]["test_es"]
            - replication["investors"]["us"]["three"]["test_es"]
        ),
        "non_us_oos_benefit_ci_pct_point": [
            pct(x) for x in replication["investors"]["non_us"]["test_benefit_ci"]
        ],
        "us_oos_benefit_ci_pct_point": [
            pct(x) for x in replication["investors"]["us"]["test_benefit_ci"]
        ],
    }
    (RESULTS / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    plt.style.use("seaborn-v0_8-whitegrid")
    fig, ax = plt.subplots(figsize=(9.2, 4.8))
    x = np.arange(4)
    labels = [f"{r.investor}\n{r.model}" for r in comparison.itertuples()]
    width = 0.25
    ax.bar(x - width, comparison["paper_es_pct"], width, label="Paper")
    ax.bar(x, comparison["replication_train_es_pct"], width, label="Replication train")
    ax.bar(x + width, comparison["replication_oos_es_pct"], width, label="Replication OOS")
    ax.set_ylabel("10% expected shortfall (%)")
    ax.set_xticks(x, labels)
    ax.legend(frameon=False, ncol=3)
    ax.set_title("Paper Exhibit 4 versus transparent replication")
    fig.tight_layout()
    fig.savefig(RESULTS / "core_comparison.png", dpi=180)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(9.2, 4.6))
    ax.plot(rolling.index, rolling["baseline_wealth"], label="156-week baseline", linewidth=2)
    ax.plot(rolling.index, rolling["responsive_wealth"], label="104-week extension", linewidth=2)
    ax.axhline(1.0, color="#777777", linewidth=0.8)
    ax.set_ylabel("Wealth index")
    ax.set_title("Out-of-sample rolling three-asset portfolios, after 10 bps costs")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(RESULTS / "rolling_wealth.png", dpi=180)
    plt.close(fig)

    print(comparison.to_string(index=False))
    print("\nControlled extension\n", extension.to_string(index=False))
    print("\nSummary\n", json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
