# CF2026 Project 2: Exchange-rate hedging replication

This project extends the Project 1 quant research workbench to reproduce one core conclusion from:

> de la Flor, B., Ojea-Ferreiro, J., and Ferreira, E. (2026), *The Hedging Cost of Forgetting the Exchange Rate*, The Journal of Portfolio Management, DOI `10.3905/jpm.2026.051`.

## Research target

The paper compares minimum expected-shortfall portfolios with:

- two assets: gold and a regional equity index;
- three assets: gold, the regional equity index, and exchange-rate exposure.

Our target is the Europe row of Exhibit 4. We test whether an explicit FX position reduces 10% weekly expected shortfall for both non-US and US investors.

This is a **transparent partial replication**, not an exact numerical reproduction. The paper's Datastream files, fitted marginal models, and vine-copula code are not public. We preserve the portfolio formulas and research design, but use frozen public proxies and historical-simulation ES.

## Main result

Using 2014-2019 for estimation and 2020-2024 for untouched out-of-sample evaluation:

| Investor | Two-asset OOS ES | Three-asset OOS ES | Improvement |
|---|---:|---:|---:|
| Non-US | 3.15% | 1.63% | 1.52 percentage points |
| US | 3.97% | 2.35% | 1.62 percentage points |

Paired bootstrap 95% intervals for both improvements have positive lower bounds. The paper's core direction is therefore reproduced in this public-data approximation.

## Run locally

```bash
cd p2
python -m pip install -r requirements.txt
python reproduce.py
python -m unittest discover -s tests -v
streamlit run app.py
```

The frozen snapshot is already included, so `acquire_data.py` is optional. Run it only when rebuilding data from the documented public sources:

```bash
python acquire_data.py
```

Build the report after `reproduce.py`:

```bash
python scripts/build_report.py
```

## Unified Streamlit deployment

Project 2 is published as the **论文复现** page of the repository's unified Streamlit application. Streamlit Community Cloud should use the repository root entry point:

```text
app.py
```

Do not create a second cloud app. The existing public URL serves both Project 1 and Project 2 through the shared sidebar navigation. Project 2 uses no token and no login; its frozen data are read-only and can be viewed by anyone with the deployed URL. `p2/app.py` remains available as a standalone local debugging entry point.

## Reproducibility controls

- weekly Friday resampling is performed separately for each market;
- all returns are log returns;
- training ends on 2019-12-31;
- long-only weights sum to one;
- the base ES tail probability is 10%;
- bootstrap seed is `2026`;
- static OOS weights never see post-2019 data;
- rolling weights only use observations available before each rebalance;
- the controlled extension changes only lookback length, while applying the same 10 bps cost assumption.

## Key files

- `app.py`: interactive Project 2 workbench.
- `acquire_data.py`: public-source acquisition, transformation, and hashing.
- `fxhedge/data.py`: validation and weekly alignment.
- `fxhedge/model.py`: portfolio formulas, ES/CoES, optimization, bootstrap, and rolling backtest.
- `reproduce.py`: one-command result generation.
- `results/`: stable CSV, JSON, and PNG evidence.
- `output/pdf/CF2026_Project2_Replication_Report.pdf`: final 8-page report.
- `tests/test_fxhedge.py`: formula, data, optimization, and conclusion tests.

## Known limitations

- Europe only; the other three regions are not claimed as reproduced.
- Public data cover 2014-2024 rather than the full paper window.
- Gold futures proxy spot gold.
- Historical ES replaces the unpublished vine-copula implementation.
- Forward points, funding, margin, and roll costs are not modeled.
- The source repository for the public equity/gold CSVs attributes the observations to Investing.com; users should review licensing before non-educational redistribution.
