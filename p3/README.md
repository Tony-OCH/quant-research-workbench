# 衡量 · Project 3：从复现到新想法 —— 换手率因子

在 CF2026 Project 1 的 A 股日频研究平台上，构造并检验一个新因子 **换手率（TOL20，20 日平均自由流通换手率，负向）**，回答 Project 3 的核心问题：

> **新因子是否在已有基准之外提供增量信息？**

结论先行：**是，但有条件。** 换手率因子相对 5 日反转基准有增量证据，并在冻结后的留出区间保持显著；但收益集中在 2026 年、样本只有 20 只股票，尚不足以称为稳定 alpha。

## 核心结果（共同有效样本，2023-02-06 ~ 2026-11-20）

| 方案 | Rank IC | Rank IC NW t | Q5−Q1（5日） | 年化收益 | 年化波动 | Sharpe | 最大回撤 | 日均换手 | 累计费用 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| A 基准：5 日反转 | -0.0069 | -0.43 | -0.08% | -11.4% | 22.7% | -0.42 | 42.5% | 29.2% | 228,862 |
| **B 新因子：换手率 TOL20** | **0.0839** | **4.03** | **0.41%** | **14.4%** | **16.0%** | **0.92** | **14.2%** | **3.5%** | **43,806** |
| C 合成：0.5·z(A)+0.5·z(B) | 0.0453 | 2.72 | 0.17% | -5.0% | 18.3% | -0.19 | 35.0% | 25.9% | 243,295 |

- **留出区间检验**（2025-01-01 起，冻结后第一次评价）：B 的 Rank IC **0.0747（NW t=2.28）**，开发区间 0.0929（t=3.61），方向一致。
- **相关性诊断**：B 与 A 的逐日截面 Spearman 均值 **-0.068**，逐年 -0.097 / -0.050 / -0.025 / -0.109。
- **残差诊断**：剔除对 A 的线性暴露后，Rank IC 仍为 0.0773（NW t=4.14）。
- **Fama-MacBeth**：控制基准 A 与规模、波动、动量后 B 的系数 NW t=**2.41**（仅 B 时 1.93；B+控制 2.63；仅控制低波动 2.36），A 始终不显著。
- **成本**：0 bp → 15.5%，10/12 bp → 14.4%，30/30 bp → 12.5%，对成本不敏感（日均换手仅 3.5%）。
- **状态/规模/窗口**：上涨与下跌市场 Rank IC 均正（0.071 / 0.094）；大/中/小市值三组均显著（NW t 2.7–3.4）；5/60/120 日窗口在留出区间都不弱于 20 日。
- **失败与反例**：异常换手 TOA20 在开发区间方向相反（Rank IC -0.009）；slide 的换手率条件反转 TOC5 无效（0.002），高换手反例同样无效——**“换手率调节反转”的机制不成立**。

完整证据见 `output/research_report_p3.pdf`（15 页）、`output/summary.json`、`docs/FREEZE.md`、`docs/EXPERIMENT_LOG.md`。

## 与 P1 / P2 的关系

- **P1**：复用其价格快照、清洗复权、缩尾+Z 分数、五分组、次日开盘回测、费用与指标口径；新增 `pre_normalized` 参数支持已标准化的合成因子。
- **P2**：外汇对冲 ES 复制，属于时序组合问题；P3 是个股截面，不再使用 P2 的模型，但沿用同一平台工程规范（冻结快照、候选清单、独立评价区间）。
- **新增数据**：Tushare `daily_basic` 自由流通换手率快照（18,900 行，与 P1 价格面板 100% 键匹配），由 `acquire_turnover.py` 冻结；离线复现不需要 token。

## 快速开始

```powershell
cd p3
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe run.py
.venv\Scripts\python.exe -m streamlit run app.py
```

`run.py` 完成：加载两站快照 → 构造因子 → 六类核验 → A/B/C 回测 → 相关/残差/Fama-MacBeth → 时间/成本/状态/参数稳健性 → 候选清单 → CSV + `summary.json` + 15 页 PDF。全量约 6–8 分钟（本地实测 454 秒，主要耗时是约 15 次回测与 4 次因子面板重建核验）。

其他入口：

```powershell
python run.py --dev-only          # 只跑开发区间筛选（复核冻结过程）
python scripts\build_report.py    # 用已保存结果重建 PDF
python -m unittest discover -s tests -v
python verify_package.py
```

## 目录结构

```
p3/
├─ run.py                     # 唯一运行入口
├─ app.py                     # Streamlit 页面（可选接入统一平台）
├─ acquire_turnover.py        # 可选：刷新 Tushare daily_basic 快照
├─ quantlab/
│  ├─ data.py                 # P1 数据层 + 换手率快照合并
│  ├─ research.py             # P1 因子/回测 + P3 换手率族
│  ├─ compare.py              # A/B/C、IC、相关性、残差、FM、稳健性
│  ├─ checks.py               # 手算/无前视/标签/覆盖率/合成/确定性
│  └─ report.py               # 15 页中文 PDF
├─ config/                    # p3_config.json（参数）、p3_frozen.json（冻结）
├─ data/seed/                 # 价格快照 + 换手率快照（只读）
├─ docs/                      # 假设卡、因子卡、数据字典、冻结记录、实验日志
├─ output/                    # CSV、summary.json、checks.json、PDF、图表
├─ scripts/                   # record_freeze / build_report / build_submission
└─ tests/test_p3.py
```

## 研究纪律

- 假设卡与因子卡在查看留出区间之前写定；主因子窗口（20 日）由机制与 slide 预先固定，**不因开发区间 60/120 日更高而切换**。
- 全部 14 个候选（含失败与反例）保留在 `output/candidate_log.csv`，留出区间只评价一次。
- 5 日标签重叠，统一用 Newey-West（滞后 5）推断；相关性不等于因果。
- 固定 20 只当前上市大盘股、5 只持仓；存在幸存者偏差、容量与集中度风险；未建模滑点、冲击、涨跌停、ST/退市。

## 数据与许可

- 价格：P1 的 Tushare Pro 快照（`daily` + `adj_factor` + `trade_cal`）。
- 换手率：Tushare Pro `daily_basic`（`turnover_rate_f` 等），2023-01-03 至 2026-11-27。
- 仅供课程研究，不构成投资建议；使用前请遵守 Tushare 数据条款。
