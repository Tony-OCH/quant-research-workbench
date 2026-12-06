# 衡量 · Project 4：我怎样理解股市

围绕 2026 年 9 月 4 日至 12 月 4 日 A 股的三个月下跌，回答课程 Project 4 的三道题：

1. **理解一个股市现象**：为什么近三个月 A 股整体下跌？
2. **从专业角度出发**：用课程里的“收益与波动率”和随机微分方程（SDE），判断这轮下跌是不是“趋势”。
3. **从模拟交易出发**：复盘一次“卖早”，提出一项可执行的市场/平台改进，并说明取舍。

## 核心结论

| 问题 | 结论 | 关键数字 |
|---|---|---|
| Q1 为什么跌 | 估值重置，不是增长崩塌。全球加息抬升贴现率 + 两融/赎回去杠杆 + 高估值成长拥挤交易解除；11 月外部冲击（CPI、英伟达、日韩科技股）加速，11/27 国常会政策托底后反弹，12/4 微盘股再急跌 | 上证 -7.9%、沪深300 -11.9%、创业板 -28.4%；个股中位数 -18.5%、88.2% 下跌；银行 +4.8%、有色 -27.0% |
| Q2 怎样理解 | 三个月年化漂移不显著（t = -1.58 ~ -0.56），95% CI 宽到无法排除零漂移；真正可识别的是波动率抬升与回撤。不要把短窗口下跌外推为长期趋势 | 上证 μ -35%、t -1.10；创业板 μ -143%、t -1.48；零漂移下 P(≤实际) = 14% / 7% |
| Q3 怎样改进 | 原卖出 +19.4% 并不差；无条件持有 -6.1%；持有 + 8% 移动止损 +23.3%、分批止盈 +22.0%。改进是给模拟平台增加条件单与持仓机会成本面板，把“继续持有”的收益、资金占用、回撤与机会成本显性化 | 万科A：08-24 买入、09-21 卖出 +19.7%，卖出后又涨 16.7%，随后从高点最多回撤 35.9% |

完整证据见 `output/research_report_p4.pdf`（17 页）、`output/summary.json`、`output/checks.json` 与 `docs/`。

## 快速开始

```powershell
cd p4
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe run.py                 # 证据 + 图表 + 17 页 PDF
.venv\Scripts\python.exe -m streamlit run app.py
```

`run.py` 只读 `data/seed/`，不访问网络，约 5 秒完成（主要是读 5,500 只股票的聚合表与 PDF 排版）。

刷新数据（需要 Tushare token，写入被 Git 忽略的 `data/raw/`）：

```powershell
python scripts\acquire_market.py
```

## 目录结构

```
p4/
├─ app.py                     # Streamlit 页面（可独立运行，也可被统一入口嵌入）
├─ run.py                     # 唯一分析入口：证据 → CSV → 图表 → PDF
├─ marketlab/
│  ├─ data.py                 # 读取 data/seed 的冻结快照
│  ├─ research.py             # 指数/宽度/行业/资金/事件/SDE/案例
│  ├─ charts.py               # 报告用 matplotlib 图
│  └─ report.py               # 17 页中文 PDF
├─ config/p4_config.json      # 日期、指数、案例参数
├─ data/seed/                 # 冻结的聚合快照（已入库）
├─ data/raw/                  # 全市场日数据缓存（Git 忽略）
├─ docs/                      # 证据链、方法、案例、数据字典
├─ output/                    # CSV、summary.json、checks.json、figures、PDF
├─ scripts/acquire_market.py  # Tushare 数据获取（可选刷新）
└─ tests/test_p4.py           # 9 个回归测试
```

## 数据

- 行情/资金：Tushare Pro（`index_daily`、`daily`、`daily_basic`、`margin`、`moneyflow_hsgt`、`fund_share`、`index_member_all`），快照截至 **2026-12-04**。
- 一手材料：国家统计局 11 月 PMI（2026-12-01 09:30）、上交所周度运行数据（2026-12-04 18:51）、英伟达公告（2026-11-12 22:00）、国常会（2026-11-27 20:15）。
- 二手材料：华创证券、东吴证券、财联社、金融界、新浪财经、网易财经等。完整列表与首次公开时间见 `data/seed/sources.json` 与报告参考文献。

## 研究纪律与局限

- 窗口只有 60 个交易日、一个市场；结论不能直接外推到更长周期或其他市场。
- 北向资金的日度口径在样本内“全为正”，可能包含毛流入/模拟成分，只作方向参考。
- Q3 的万科A交易是按给定条件重建的代表性案例，不是账户逐笔记录；`app.py` 与 `config/p4_config.json` 可替换成真实交易参数重算。
- SDE 假设 iid 正态，低估跳跃、涨跌停、波动率聚集；因此“不显著”是偏保守的证据，不是“下跌不存在”的证明。

仅供课程研究，不构成投资建议。
