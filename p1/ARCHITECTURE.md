# 平台架构与职责

```mermaid
flowchart LR
  A[Tushare Pro API] --> B[quantlab/data.py\n获取 / 校验 / 复权]
  S[data/seed\n固定真实快照] --> B
  B --> C[data/processed\nprices.csv + quality.json]
  C --> D[quantlab/research.py\n因子 / IC / 分组 / 回测]
  D --> E[run.py\n命令行复现]
  D --> F[quantlab/report.py\n8页PDF]
  D --> G[app.py\nStreamlit工作台]
  E --> H[output\nCSV + summary.json]
```

| 模块 | 职责 | 输入/输出 |
|---|---|---|
| `quantlab/data.py` | 调用 Tushare `trade_cal`、`daily`、`adj_factor`；校验字段和覆盖；清洗、去重、复权 | API 或 `data/seed/` → `data/processed/` |
| `quantlab/research.py` | 构造 20 日动量、5 日反转、20 日低波动；计算 IC/Rank IC 和五分组；执行次日开盘回测 | 清洗面板 → ledger、trades、positions |
| `quantlab/report.py` | 将同一次运行的汇总和账本排版成 8 页 PDF | CSV/汇总 → `research_report.pdf` |
| `app.py` | 提供参数、质量、图表、下载与云端只读访问 | Streamlit 页面 |
| `run.py` | 保证不用 UI 也能同步和复现 | CLI → `output/` |
| `quantlab/auth.py` | 云端管理员密码的常量时间比较，保护数据更新 | Streamlit Secrets |

## 关键取舍

- 把 `data/seed/` 作为固定输入提交，使教师无需 Tushare token 就能复现本次结果；在线更新仍需管理员 Secrets。
- 复权价格只用于研究和理论持仓估值，不把复权份额误称为真实成交股数。
- 每次实验由同一份面板同时生成报告、CSV 与网页图表，减少手工抄数；PDF 是结果快照，不是独立计算引擎。
- 只比较 5/20 日调仓，刻意限制自由度以减少数据窥探；未声称因子或周期具有样本外稳定性。
