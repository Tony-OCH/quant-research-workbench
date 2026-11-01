# Project 2 replication protocol

## Original study and target exhibit

- Paper: de la Flor, B., Ojea-Ferreiro, J., and Ferreira, E. (2026), *The Hedging Cost of Forgetting the Exchange Rate*.
- Journal and identifier: *The Journal of Portfolio Management*, DOI `10.3905/jpm.2026.051`.
- Submitted source copy: `the-hedging-cost-of-forgetting-the-exchange-rate.pdf`.
- Target result: the Europe comparison in Exhibit 4 between the minimum 10% expected-shortfall portfolio without an independent currency asset and the corresponding portfolio with explicit currency exposure.

## Replication scope

This is a transparent partial replication rather than an exact numerical reproduction. It tests whether the paper's main directional conclusion survives with public proxy data: explicitly modeling exchange-rate exposure should reduce the left-tail risk of a gold-equity portfolio.

The replication covers:

- Europe only;
- non-US and US investor return formulas;
- two-asset and three-asset portfolio definitions;
- long-only weights constrained to sum to one;
- weekly data and 10% expected shortfall;
- in-sample estimation and untouched out-of-sample evaluation;
- a controlled rolling-strategy extension with transaction costs.

It does not claim to reproduce the paper's other regions or proprietary estimation pipeline.

## Settings checklist

| Setting | Replication choice |
|---|---|
| Frequency | Weekly, Friday-aligned observations |
| Return definition | Log returns |
| Estimation sample | 2014-01-10 through 2019-12-27 |
| Out-of-sample period | 2020-01-03 through 2024-02-23 |
| Tail probability | 10% |
| Risk estimator | Historical-simulation expected shortfall |
| Portfolio constraints | Long-only simplex |
| Bootstrap seed | 2026 |
| Extension windows | 104 and 156 weeks |
| Extension cost | 10 basis points per side |
| Gold proxy | Public gold-futures history in USD |
| Equity proxy | Public Euro Stoxx 50 history in EUR |
| FX proxy | ECB EUR/USD reference rate via DBnomics, transformed to EUR per USD |

## Supplementary assumptions

1. Friday resampling is performed separately for each market before alignment.
2. Missing cross-market weeks are handled by inner joining aligned weekly observations; no return is imputed as zero.
3. Static out-of-sample weights are estimated using observations ending in 2019 and are not re-fit on 2020-2024 outcomes.
4. The paper's Datastream series, fitted marginal-volatility models, and vine-copula implementation are unavailable. Public proxies and historical ES therefore replace those components.
5. Gold futures are treated as a practical public proxy for the paper's gold exposure. Forward points, funding, margin, taxes, and market impact are outside the core replication.
6. Numerical equality with Exhibit 4 is not the success criterion. Success means reproducing the sign and economic interpretation of the tail-risk improvement and explaining the remaining numerical gap.

## Main reproducible conclusion

For the non-US investor, the public-data approximation reduces out-of-sample 10% ES from 3.15% to 1.63%, an improvement of 1.52 percentage points. For the US investor, ES falls from 3.97% to 2.35%, an improvement of 1.62 percentage points. The paired-bootstrap 95% intervals stored in `results/summary.json` have positive lower bounds for both comparisons.

The complete comparison, difference attribution, controlled extension, limitations, and next steps are presented in `output/pdf/CF2026_Project2_Replication_Report.pdf`.
