# Data dictionary

## `data/seed/market_daily.csv`

| Column | Type | Meaning |
|---|---|---|
| `date` | date | Market observation date |
| `price` | float | Positive close/settlement proxy |
| `asset` | string | `gold_usd`, `equity_local`, or `fx_local_per_usd` |
| `source` | string | Human-readable source/provenance |

`fx_local_per_usd` is EUR per USD. It is calculated as the reciprocal of the ECB USD-per-EUR reference rate.

## Weekly returns

| Column | Meaning |
|---|---|
| `gold` | Weekly log change in USD gold futures proxy |
| `equity` | Weekly log change in Euro Stoxx 50 |
| `fx` | Weekly log change in EUR per USD |

## Main result files

- `core_comparison.csv`: paper, in-sample replication, OOS replication, ES and CoES.
- `optimal_weights.csv`: static training-period optimal weights.
- `weekly_prices.csv` / `weekly_returns.csv`: aligned evidence used by the model.
- `rolling_backtest.csv`: after-cost OOS returns and wealth indices.
- `rolling_weights_*.csv`: rebalance dates, model ES, turnover, and weights.
- `controlled_extension.csv`: single-factor 156-week versus 104-week experiment.
- `summary.json`: sample counts, seed, cost assumption, ES benefits and confidence intervals.
