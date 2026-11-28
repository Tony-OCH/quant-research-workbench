# Project 3 提交说明

本项目：**换手率因子**——在 P1 平台上构造新因子，检验其在既有基准之外的增量信息。
课程要求（Project 3 第 10 页）的四类材料逐项对应如下。

## 1. 假设卡与因子卡

| 材料 | 位置 |
|---|---|
| 假设卡（研究对象、机制与方向、新增之处、否定条件、预定对照） | `docs/HYPOTHESIS_CARD.md`；PDF 第 2 页 |
| 因子卡（名称、公式、字段、窗口、方向、信息可用时间、预处理、覆盖、失效场景） | `docs/FACTOR_CARD.md`；PDF 第 3 页 |
| 变体与反例（异常换手 TOA20、条件反转 TOC5、高换手反例 TOC5_hi） | `docs/FACTOR_CARD.md` 第 2 节；`output/candidate_log.csv` |
| 相对 P2 的新增工作 | `docs/HYPOTHESIS_CARD.md` 第 3 节；README |

## 2. 代码与数据说明

| 材料 | 位置 |
|---|---|
| 运行入口 | `python run.py`（`--dev-only` 仅开发区间；`--no-report` 不算 PDF） |
| 依赖 | `requirements.txt`（pandas/numpy/streamlit/plotly/matplotlib/requests）；`runtime.txt`；`packages.txt` |
| 配置 | `config/p3_config.json`（参数与股票池）；`config/p3_frozen.json`（冻结设计 + 开发区间数值） |
| 数据快照 | `data/seed/tushare_daily.csv`（P1 价格，20 只 × 945 日，18,900 行）；`data/seed/daily_basic.csv`（换手率，18,900 行，与价格键 100% 匹配）；元数据含 SHA-256 |
| 可分享小样本 | `output/factor_panel_sample.csv`（date, asset, close_adj, turnover_rate_f, reversal5, tol20, combo_ab, fwd5） |
| 实际检查输出 | `output/checks.json`：手算（差异 0）、无前视（<1e-12）、标签对齐（0）、覆盖率、合成一致性（0）、确定性（0）；`passed=true` |
| 独立复算与核验 | `docs/VERIFICATION.md`（独立第二套实现审计；发现并修复 `vol20` 索引错位，修复后关键数值可复算到 1e-17） |
| 实现口径 | `docs/DATA_DICTIONARY.md`、`docs/ARCHITECTURE.md` |

离线复现（Python 3.12+，无需 token）：

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m unittest discover -s tests -v
.venv\Scripts\python.exe run.py
```

## 3. 候选与实验清单

| 材料 | 位置 |
|---|---|
| 全部尝试（编号、公式、参数、开发/留出指标、决策、淘汰原因） | `output/candidate_log.csv`（14 个候选） |
| 分期与冻结的完整数值 | `config/p3_frozen.json`、`docs/FREEZE.md`（开发区间筛选表 + 留出声明） |
| 搜索过程与纪律、AI 辅助与人工核验记录、失败/反例 | `docs/EXPERIMENT_LOG.md`；PDF 第 14 页 |
| 冻结时刻 | `docs/FREEZE.md`：开发区间筛选完成后、留出区间评价之前 |
| 留出区间 | 2025-01-01 至 2026-11-27，只评价一次；查看结果后未修改因子、窗口、符号或样本 |

## 4. 结果与研究报道

| 材料 | 位置 |
|---|---|
| 15 页中文研究报告 | `output/research_report_p3.pdf`（同内容可由 `python scripts/build_report.py` 重建） |
| A/B/C 公平对照 | `output/abc_metrics.csv`、`output/nav_abc.csv`；PDF 第 6 页 |
| IC / Rank IC、五分组 | `output/ic_daily.csv`、`output/groups.csv`；PDF 第 7 页 |
| 相关性诊断 | `output/correlation_daily.csv`；PDF 第 8 页 |
| 增量检验（残差 + Fama-MacBeth） | `output/residual_daily.csv`、`output/fama_macbeth.csv`；PDF 第 9–10 页 |
| 稳健性维度 1：时间子区间 | `output/period_analysis.csv`；PDF 第 11 页 |
| 稳健性维度 2：成本情景 | `output/cost_sensitivity.csv`；PDF 第 12 页 |
| 补充：市场状态、参数窗口、市值分组 | `output/state_ic.csv`、`state_perf.csv`、`window_sensitivity.csv`、`size_groups.csv`；PDF 第 12–13 页 |
| 失败分析与局限、P4/P5 取舍 | PDF 第 15 页 |

**核心结果**：B（TOL20）全样本 Rank IC 0.0839（NW t=4.03），留出区间 0.0747（t=2.28）；Q5−Q1 0.41%/5 日；扣 10/12 bp 后年化 14.4%、Sharpe 0.92、最大回撤 14.2%。与 A 的截面相关 -0.068，残差 Rank IC 0.0773（t=4.14），控制基准 A 与规模/波动/动量后 FM 系数 NW t=2.41（B+控制 2.63）。机械等权 C 被弱基准 A 拖累，扣费后年化 -5.0%。

## 5. 页面与平台

- `app.py`：独立 Streamlit 页面“Project 3 · 换手率因子”，含总览 / 假设卡与因子卡 / A/B/C 对照 / 增量检验 / 稳健性 / 候选与复现。
- `INTEGRATION.md`：接入现有统一平台（P1 A股因子研究、P2 论文复现）的两种方式，含多项目 `quantlab` 命名空间隔离说明。
- 离线运行：`python -m streamlit run app.py`；页面优先读取 `output/` 中已冻结的结果。

## 6. 环境与版本

- Python 3.12+；主要依赖见 `requirements.txt`（本地验证环境：pandas 2.3.3、numpy 2.3.5、matplotlib 3.10.6、streamlit 1.51.0）。
- 数据快照版本：价格 `tushare-pro-snapshot-v1`；换手率 `tushare-daily-basic-v1`（下载 UTC 2026-11-28T09:15:16）。
- 一键打包与验包：

```powershell
python scripts\build_submission.py   # -> output/p3_submission.zip + MANIFEST.json
python verify_package.py             # 校验 zip 内每个文件与 frozen data 的 SHA-256
```

## 7. AI 使用声明

AI 用于：代码结构、分析管线、图表与报告排版、文档草稿、以及部分候选思路的整理。
人工核验：因子公式手算、无前视扰动测试、标签重算、合成一致性、与 P1 回测口径对照、结果表与报告数字逐项核对（见 `output/checks.json` 与 `docs/EXPERIMENT_LOG.md`）。
AI 生成内容不替代数据与统计事实；报告中的失败与反例完整保留。
