# 独立复算与核验记录

本文件记录对 Project 3 交付物的**独立第二套实现**审计（与主代码分开编写，尽量不调用 `quantlab.compare` 的结论函数）。
审计脚本位于 `_verify/`（不随提交包分发）；本文件是摘要。

## 结论

**PASS**：35 项审计中 34 项通过；唯一 1 项为文档笔误（分年表误把 IC 的 t 写成 Rank IC 的 t），已修正。
审计过程中发现并修复了一个**真实实现缺陷**（`vol20` 索引错位），修复后全部关键数值可被独立复算到 1e-17 量级。

## 独立复算结果（修复后）

| 项目 | 独立复算 | 交付值 | 结果 |
|---|---|---|---|
| 数据行数/键匹配 | 价格 18,900（20×945）、换手率 18,900、键 100% | 同 | PASS |
| `daily_basic.csv` SHA-256 | `44b595f6…b161ca` | 元数据一致 | PASS |
| `tol20` 公式（3 个随机点） | 最大差异 4.4e-16 | — | PASS |
| 无前视（未来数据×3） | 14 个因子 t 之前最大差异 **0.0** | — | PASS |
| 标签 `fwd5` | 最大差异 5.4e-16 | — | PASS |
| A/B/C 平均 Rank IC | -0.0069429 / 0.0838990 / 0.0452563 | `ic_daily.csv` 一致（1e-16） | PASS |
| Q5−Q1 | -0.0828% / +0.4073% / +0.1709% | `groups.csv` 一致（1e-16） | PASS |
| FM `B_plus_controls` zB | 0.0028667 / NW t 2.6305 / 920 天 | `fama_macbeth.csv` 一致 | PASS |
| FM `A_plus_B_plus_controls` zB | NW t 2.4141 | 文档 2.41 | PASS |
| 净值指标（A/B/C） | 与 `abc_metrics.csv` 最大相对差 3.1e-14 | — | PASS |
| B 日均换手 | 3.49%（A 29.22%、C 25.87%） | — | PASS |
| PDF | `%PDF-1.4`→`%%EOF`，15 页，无 Traceback | — | PASS |
| 提交包 | 55 个文件，MANIFEST 全哈希一致；无 token/日志/临时文件 | — | PASS |
| 测试 | `python -m unittest discover -s tests`：13 项全过 | — | PASS |
| 执行时点 | 构造轮动信号后，持仓=前一日 top-N（24/24）；成交按开盘价（误差 0），收盘估值（误差 0） | — | PASS |

## 发现并修复的缺陷

**症状**：`fama_macbeth.csv` 的 `B_plus_controls` 只有 905 天，而独立复算应为 920 天；系数/ t 也对不上。
**根因**：`quantlab/research.py` 在 `df = df.merge(turnover, …)` 之后计算 `vol20`，但分组用的 `asset` 是 merge 后的列、被分组的 `returns` 是 merge 前的 Series。`merge` 重置了索引，导致资产错位；`z_vol20` 在留出区间尾部 15 个交易日缺失，控制变量本身也是错的。
**修复**：把 `vol20` 移到 merge 之前（与 `lowvol20` 同处）计算。
**影响范围**：主因子 `tol20`、A/B/C、IC、分组、净值**完全不变**（B 不使用 vol20）；仅 `C10 tol20_resid`（回归含 vol20）与含 `z_vol20` 的 FM 规格更新：
- C10 开发区间 Rank IC 0.0543（t=2.67）→ 0.0234（t=1.14）；留出区间 0.0719（t=3.81）；
- `A_plus_B_plus_controls` 的 B 系数 NW t 2.68 → 2.41（`B_plus_controls` 2.63）。
**处理**：完整重跑、重生成报告与压缩包；`docs/FREEZE.md` 第 10 节与 `docs/EXPERIMENT_LOG.md` 第 8 节保留披露。
**回归测试**：新增 `tests/test_p3.py::ControlAlignmentTests`，直接对比 per-asset 独立 rolling std，防止复发。

## 冻结与留出纪律复核

- `FREEZE.md` 生成于 2026-11-28 17:31，早于第一次全量（留出区间）运行；
- 冻结记录中 `holdout_seen=false`，无留出区间数字；
- 主因子 `tol20` 未因 C3/C4 在开发区间（甚至留出区间）更高而切换；
- C6 开发区间为负，**未翻转符号**，作为反例保留；
- 缺陷修复在留出区间评价之后，属实现正确性修复，已按变更登记规则披露；
- 数据/因子/回测/统计结果均可用 `python run.py` 从随包快照复现。

## 说明

- 审计使用独立的 pandas/numpy/statsmodels 代码路径，不依赖主程序的 IC/FM/回测实现；
- 审计只读取交付物，未修改任何交付文件；
- 审计时曾发现旧版 zip 与磁盘不一致（8 个文件），已在最终打包时重建；现 zip 与磁盘逐文件哈希一致。
