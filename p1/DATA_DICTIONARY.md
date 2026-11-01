# 数据字典与复现口径

## 原始快照

`data/seed/tushare_daily.csv` 与 `data/seed/metadata.json` 是本次真实 Tushare 快照（下载 UTC：2026-11-01T09:26:31.363252+00:00）。20 个固定代码、日期 2023-01-03 至 2026-10-30、18,500 行；`sample=false`。2026-11-01 为周日，因此最近可用交易日为 2026-10-30。`trade_date` 按 `YYYYMMDD` 字符串读取，防止日期格式漂移。`ts_code + trade_date` 为预期唯一键。

| 字段 | 类型/单位 | 来源和说明 |
|---|---|---|
| `ts_code` | 文本 | Tushare 股票代码（交易所后缀） |
| `trade_date` | 文本，YYYYMMDD | 行情交易日 |
| `open` | 数值，元/股 | `daily` 原始开盘价 |
| `close` | 数值，元/股 | `daily` 原始收盘价 |
| `vol` | 数值，手（100 股） | `daily` 成交量，非成交额 |
| `adj_factor` | 正数，无量纲 | `adj_factor` 复权因子 |

获取时用 SSE `trade_cal` 确认区间存在开市日，逐只代码请求 `daily` 与 `adj_factor`，再按代码和日期一对一合并；缺复权因子则拒绝保存。`metadata.json` 记录来源、目标起止、代码、记录数、单位、参考日和下载时间。已有快照无需再次调用 API。数据完整获取需要用户自己的 Tushare 账号与接口权限，可能受额度和历史修订影响。

## 清洗和衍生

`data/processed/prices.csv` 可重建：解析日期和数值；剔除无效日期、缺失或非正的开盘/收盘/复权因子，以及缺失或负成交量；日期和代码去重保留最后一条。`date` 为解析后的日期，`asset=ts_code`。`open_adj = open * adj_factor / 该资产快照末日因子`，`close_adj` 同式。该理论复权价格与份额不能直接下单。`quality.json` 记录原始/有效行、重复键、异常行、资产数、观察日数及覆盖率。

覆盖率分母为观测到的交易日并集乘资产数，本次 100% 仅说明这张面板内部无缺口，**不能证明整个市场日历完整**。固定当前股票名单回溯历史有幸存者偏差；缺失日不填零。

## 研究输出

| 文件 | 关键字段 | 含义 |
|---|---|---|
| `output/summary.json` | `metadata`, `quality`, `config`, `metrics`, `comparison`, `diagnostics` | 本次运行参数与汇总；`comparison` 只改 5/20 日周期 |
| `output/nav.csv` | `date`, `nav`, `return`, `benchmark`, `cash`, `turnover`, `cost`, `cumulative_cost`, `holdings` | 每日策略净值/现金/费用；`benchmark` 为无费用等权收盘收益连乘指数 |
| `output/trades.csv` | `date`, `asset`, `side`, `amount`, `fee` | 每笔开盘买卖金额及相应费用 |
| `output/positions.csv` | `date`, `asset`, `units`, `price`, `value`, `weight` | 当日收盘理论复权份额和估值 |
| `output/ic.csv` | `date`, `ic`, `rank_ic`, `n` | 当日截面因子与未来 5 个资产观测日收益的相关 |
| `output/groups.csv` | `date`, `group`, `return`, `n` | 低分 1 至高分 5 的未来收益均值；五日标签重叠 |

20 日动量 `C[t]/C[t-20]-1`，5 日反转 `-(C[t]/C[t-5]-1)`，20 日低波动为过去 20 个日收益的负标准差。每日截面在 2.5%/97.5% 分位缩尾并 Z-score。前日收盘信号于次一交易日开盘执行，收盘估值，现金不计息。买卖费按成交额分别乘 bp/10000；无开盘价的旧持仓冻结。年化按 252 日、无风险利率 0，窗口重叠 IC 仅为描述统计。
