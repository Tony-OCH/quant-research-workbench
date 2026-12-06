# Project 4 数据字典

## data/seed（已入库，页面与报告的唯一输入）

| 文件 | 行数 | 关键列 | 单位/口径 |
|---|---:|---|---|
| `index_daily.csv` | 2,230 | ts_code, trade_date, open/high/low/close, pct_chg, vol, amount, name | 收盘点位；amount 为千元 |
| `index_valuation.csv` | 5,766 | ts_code, trade_date, pe, pb, turnover_rate, total_mv, float_mv | PE/PB 倍；total_mv 万元 |
| `breadth_daily.csv` | 189 | n_stocks, n_up, n_down, n_flat, limit_up/down, median_pct, mean_pct, amount_billion, pct_above_ma20/60, pct_at_120d_low/high, median_ret20/60, pct_ret20_positive | 百分比为 0—100；amount_billion 亿元；涨跌停为按板块/ST 规则的近似 |
| `sector_daily.csv` | 6,034 | l1_name, n, mean_pct, median_pct, up_ratio, amount_billion | 申万 2021 一级（未匹配为“未分类”，分析时剔除）；等权 |
| `snapshot_20260904/20261125/20261204.csv` | ~5,550 | ts_code, name, market, l1_name, close, pct_chg, turnover_rate, pe, pb, total_mv, circ_mv, amount | 单日截面；total_mv/circ_mv 万元；amount 千元 |
| `margin_daily.csv` | 667 | trade_date, exchange_id, rzye, rzmre, rzche, rqye, rzrqye | 元；分析时按交易所求和并前向填补缺失的交易所 |
| `northbound_daily.csv` | 218 | trade_date, hgt, sgt, north_money, south_money | 万元；分析时 /1e4 → 亿元 |
| `etf_shares.csv` | 1,339 | ts_code, trade_date, fd_share, name | 万份；只用于份额变化（非净流入金额） |
| `global_daily.csv` | 1,381 | ts_code, trade_date, close, pct_chg, name | 指数点位；pct 为日涨跌幅 |
| `us_yields.csv` | 232 | date, m1…y30 | 百分比（%），含 y2、y10 |
| `shibor.csv` | 229 | date, on, 1w, 1m, 3m, 6m, 1y | 百分比（%） |
| `fx_usdcnh.csv` | 291 | trade_date, bid_open, bid_close | USDCNH 汇率 |
| `case_stocks_daily.csv` | 9,320 | ts_code, trade_date, open/high/low/close, pct_chg, vol, amount, adj_factor, close_adj | 20 只案例股票 2025-01 至 2026-12-04；close_adj = close × adj_factor |
| `stock_basic.csv` / `stock_sector.csv` / `sw_members.csv` | 5,582 / 5,582 / 5,919 | ts_code, name, industry, market, l1_name | 静态分类 |
| `macro_pmi.csv` | 13 | month, manufacturing, production, new_order, …, expectation | 百分比；2025-11 至 2026-11，来自国家统计局 |
| `events.csv` | 25 | date, time_bjt, category, event, fact, source_type, source_name, url, market_note | 首次公开时间按北京时间；source_type = primary/secondary |
| `sources.json` | 28 | id, type, title, publisher, first_public, url, used_for | type = data/primary/secondary/course |
| `metadata.json` | — | source, as_of, downloaded_at_utc | 取数记录 |

## output（run.py 生成）

| 文件 | 内容 |
|---|---|
| `index_performance.csv` | 10 个指数的区间收益、9/10/11/12 月、峰值回撤、年化波动 |
| `index_paths.csv` | 以 2026-09-04 = 100 的归一化路径 |
| `weekly_returns.csv` | 周收益（上证/科创50/创业板） |
| `stock_returns.csv` | 5,541 只个股区间收益与起始市值 |
| `cap_buckets.csv` | 市值五分组的中位数/均值/数量 |
| `sector_contribution.csv` | 全 A 市值加权行业收益与贡献（pp） |
| `sector_performance.csv` | 申万一级行业等权区间/分月/上涨占比/成交额 |
| `valuation_summary.csv` | 上证/沪深300/创业板 PE、PB、历史分位 |
| `global_summary.csv` | 全球指数收益与和上证日收益的相关性 |
| `event_study.csv` | 每个事件的生效日、指数/行业当日收益、上证 z 值 |
| `sde_estimates.csv` | 四个指数的 μ、σ、t、p、95% CI、零漂移 p、最大回撤 |
| `sde_rolling.csv` | 20 日滚动年化 μ、σ、t |
| `sde_windows.csv` | 10 月/11 月两个 20 日窗口 |
| `case_strategies.csv` | 五种处理的收益/回撤/净值/交易次数/持仓天数 |
| `case_curve.csv` | 五种处理的逐日净值 |
| `summary.json` | 页面与报告使用的全部数值（含 checks） |
| `checks.json` | 交叉校验：11/23—27 周收益与课程示例一致、案例日期/价格合法 |
| `figures/*.png` | 14 张报告图 |
| `research_report_p4.pdf` | 17 页中文报告 |

## 单位与陷阱

- Tushare `daily.amount` 为**千元**；`daily_basic.total_mv` 为**万元**；`margin.rzye` 为**元**；`moneyflow_hsgt.north_money` 为**万元**；`fund_share.fd_share` 为**万份**。
- 12/04 的 `margin` 只发布了 SSE，SZSE/BSE 缺失；`marketlab.data.load_margin` 先按交易所透视再做前向填补，避免把总额误算成一半。
- 北向资金在样本内 59/59 天为正，可能包含毛流入/模拟成分，只作方向参考。
- 申万行业用“当日等权平均收益”再链式相乘，不是官方行业指数。
