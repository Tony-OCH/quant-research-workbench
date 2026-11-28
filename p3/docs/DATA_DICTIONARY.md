# 数据字典（Project 3）

Project 3 复用 Project 1 的价格面板，并新增一张**真实自由流通换手率**快照。两张快照都只读、随提交包分发，离线复现不需要 Tushare token。

## 1. `data/seed/tushare_daily.csv`（P1 价格快照，未修改）

| 字段 | 类型/单位 | 说明 |
|---|---|---|
| `ts_code` | 文本 | Tushare 股票代码（交易所后缀） |
| `trade_date` | 文本 YYYYMMDD | 行情交易日 |
| `open` / `close` | 数值，元/股 | 原始开/收盘价 |
| `vol` | 数值，手（100 股） | 成交量 |
| `adj_factor` | 正数 | 复权因子 |

- 20 个固定代码，2023-01-03 至 2026-11-27，945 个交易日，18,900 行，`sample=false`。
- P1 的 `quantlab/data.py` 负责清洗与复权，P3 不修改该口径：
  `open_adj = open × adj_factor / 该资产快照末日因子`，收盘同式。

## 2. `data/seed/daily_basic.csv`（P3 新增，换手率）

| 字段 | 类型/单位 | 说明 |
|---|---|---|
| `ts_code` | 文本 | Tushare 股票代码 |
| `trade_date` | 文本 YYYYMMDD | 交易日 |
| `turnover_rate` | 百分数（%） | 总股本换手率 |
| `turnover_rate_f` | 百分数（%） | **自由流通股本换手率（主因子字段）** |
| `volume_ratio` | 倍 | 量比 |
| `float_share` | 万股 | 流通股本 |
| `free_share` | 万股 | 自由流通股本 |
| `circ_mv` | 万元 | 流通市值（规模控制变量） |
| `total_mv` | 万元 | 总市值 |

- 来源：Tushare Pro `daily_basic`，由 `acquire_turnover.py` 一次性拉取并冻结。
- 18,900 行，与价格面板 `ts_code + trade_date` 一一匹配，覆盖率 100%；`turnover_rate_f` 无缺失，范围 0.071%–28.76%。
- 单位为百分数，不做百分比/小数换算；因子取负号后再做截面标准化。
- 下载时间、字段单位与 SHA-256 见 `data/seed/daily_basic_metadata.json`。

## 3. 衍生因子（`quantlab/research.py`）

| 因子 | 公式 | 说明 |
|---|---|---|
| `tol20` | `-mean(turnover_rate_f[t-19:t])` | 主因子 B（20 日自由流通换手率，负向） |
| `tol5` / `tol60` / `tol120` | 同式，窗口 5/60/120 | 窗口稳健性 |
| `tol20_total` | `-mean(turnover_rate[t-19:t])` | 总股本口径对照 |
| `toa20` | `-log(turnover_rate_f[t]/mean(turnover_rate_f[t-19:t]))` | 异常换手率变体 |
| `tov20` | `-std(turnover_rate_f[t-19:t])` | 换手率波动诊断 |
| `toc5` | `z(reversal5) × (1 − pct_rank(mean(turnover_rate_f[t-19:t])))` | slide 的换手率条件反转变体 |
| `toc5_hi` | `z(reversal5) × pct_rank(...)` | 反例（调节方向相反） |
| `combo_ab` | `0.5 × z(reversal5) + 0.5 × z(tol20)` | A/B/C 中的 C |
| `tol20_resid` | `tol20` 对 `log(circ_mv)`、20 日波动逐日截面回归的残差 | 增量诊断 |

## 4. 研究输出（`output/`）

| 文件 | 内容 |
|---|---|
| `summary.json` | 设计、数据质量、核验、A/B/C、相关性、残差、Fama-MacBeth、稳健性、候选清单 |
| `checks.json` | 手算、无前视、标签对齐、覆盖率、合成一致性、确定性核验 |
| `abc_metrics.csv` | A/B/C 净收益、波动、Sharpe、回撤、换手、费用 |
| `nav_abc.csv` | A/B/C 与基准的逐日净值 |
| `ic_daily.csv` / `groups.csv` | 逐日 IC / Rank IC；五分组未来收益 |
| `correlation_daily.csv` | 新因子与基准的逐日截面相关 |
| `residual_daily.csv` | 残差 IC、原始 IC、回归 β 与 R² |
| `fama_macbeth.csv` | 各规格截面回归系数均值、NW t、胜率、平均 R² |
| `period_analysis.csv` | 开发/留出/分年子区间的 IC、分组价差与净收益 |
| `cost_sensitivity.csv` | 0 / 10-12 / 30 bp 成本情景 |
| `state_ic.csv` / `state_perf.csv` | 上涨/下跌市场状态下的 IC 与策略表现 |
| `window_sensitivity.csv` | 5/20/60/120 日窗口与总股本口径 |
| `size_groups.csv` | 大/中/小市值分组的增量检验 |
| `candidate_log.csv` | 全部候选、开发/留出指标、决策与淘汰原因 |
| `coverage.csv` | 每个因子的原始覆盖率、有效天数、零方差日 |
| `factor_panel_sample.csv` | 可分享的小样本长表（date, asset, factor inputs, label） |
| `research_report_p3.pdf` | 研究报告 |

## 5. 口径与限制

- 收益标签为复权收盘价口径，5 个观测日；停牌时不一定等于 5 个市场交易日。
- 重叠标签使普通 t 检验失效，报告中用 Newey-West（滞后 5 期）。
- 股票池为固定 20 只当前上市大盘股，存在幸存者偏差；结论不能外推到全市场。
- 换手率水平受流通股本事件（解禁、增发）影响，`turnover_rate_f` 已按 Tushare 口径调整，但仍非完全可比。
