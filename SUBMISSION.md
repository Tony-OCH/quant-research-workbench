# Project 1 提交说明

## 交付清单

- 在线演示：https://quant-research-workbench-hjjimztmnz2gpki7ergn9p.streamlit.app/
- 代码仓库：https://github.com/Tony-OCH/quant-research-workbench （若仓库仍为私有，教师需获只读访问权限；否则提交离线 ZIP）
- 研究报告：`output/research_report.pdf`，8 页，基于所附 Tushare 真实快照。
- 离线提交包：`output/quant_project1_submission.zip`，含代码、依赖、数据快照、字典、清单、测试及研究结果；不含 token 或管理员密码。

## 离线复现（Python 3.12）

在解压目录执行：

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m unittest discover -s tests -v
.venv\Scripts\python.exe run.py study --factor momentum20 --rebalance 5 --top-n 5 --buy-bps 10 --sell-bps 12
.venv\Scripts\python.exe -m streamlit run app.py
```

不需要 Tushare token：`data/seed/` 内是真实、固定的只读行情快照，程序没有本地 `data/raw/` 时自动读取它。运行 `study` 后在 `output/` 查看 `summary.json`、`nav.csv`、`trades.csv`、`positions.csv`、`ic.csv`、`groups.csv` 和报告 PDF。报告 PDF 的二进制哈希不保证逐次一致；数值与 CSV 应相符。`data/processed/` 会在运行时重新生成。

## 研究边界和核心结果

固定手工股票池 20 只；Tushare Pro `daily`、`adj_factor`、`trade_cal`；有效样本 2023-01-03 至 2026-09-24，905 个观测交易日，18,100 条记录。默认配置为 20 日动量、高分前 5 只、5 日调仓、买入 10 bp、卖出 12 bp、初始资金 100 万元。结果：区间收益 0.42%、最大回撤 32.27%、累计费用 145,743 元；只改变调仓为 20 日时，区间收益 25.31%、累计费用 77,206 元。平均 IC 0.0089、Rank IC 0.0066，不能据此宣称显著或稳定的预测能力。

等权基准对每个可观测交易日的所有资产收盘收益等权平均后连乘，未扣成本；与有现金、下一开盘成交并付费的策略不是完全同条件的可交易比较。固定当前股票名单可能有幸存者偏差；缺报价持仓沿用最近价格，且未模拟涨跌停、ST/退市、滑点、冲击与税务细分。仅作课程描述性研究，不构成投资建议。

## 架构、职责与取舍

```text
Tushare API / data/seed 原始快照
       | quantlab/data.py: 获取、校验、复权和质量统计
       v
data/processed/prices.csv
       | quantlab/research.py: 因子、诊断、次日开盘回测
       +--> run.py: 命令行复现 --> output/ CSV + summary.json
       +--> quantlab/report.py: 8 页 PDF
       +--> app.py: Streamlit 参数与可视化
```

`quantlab/auth.py` 仅校验云端数据同步的管理员密码；普通访客可以查看和调整研究参数。云端密钥保存在 Streamlit Secrets，本地 `.streamlit/secrets.toml` 被 Git 忽略。因子诊断的秩相关直接用 pandas 排名后相关，避免额外 SciPy 依赖。数据快照公开给读者复算，token 不随提交包分发。

AI 用于辅助代码、界面、文档与报告生成；数据来源、参数、输出与局限应以本仓库代码和固定快照复核。没有进行实盘交易或样本外验证。

## 数据与文件

字段定义见 `DATA_DICTIONARY.md`。提交包根目录 `MANIFEST.json` 列出各文件的大小和 SHA-256，可运行 `python verify_package.py` 验证。完整新数据获取可通过私密 token 调用 `python run.py sync --start YYYY-MM-DD --end YYYY-MM-DD`，但这会改变快照，不能视作对本次实验的逐字节复现。
