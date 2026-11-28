"""Freeze the Project 3 design after development-interval screening.

Run this BEFORE looking at any holdout (2025-01-01 onwards) evaluation.  It
writes:

    docs/FREEZE.md            human-readable pre-registration + dev evidence
    config/p3_frozen.json     machine-readable frozen design

The freeze records the candidate set, the sample split, the inference rules,
the development-interval metrics and the decision for every candidate.  Any
later change must be appended to docs/experiment_log.md and re-evaluated on a
fresh evaluation window.
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from run import CANDIDATES, DECISIONS  # noqa: E402

DEV = ROOT / "output" / "dev_screening.json"
DOCS = ROOT / "docs"
CONFIG = ROOT / "config"


def main() -> None:
    screening = json.loads(DEV.read_text(encoding="utf-8"))
    dev = {row["id"]: row for row in screening["dev_candidates"]}
    abc = {row["variant"]: row for row in screening["dev_abc"]}
    now = datetime.now(timezone.utc).isoformat()

    rows = []
    for candidate in CANDIDATES:
        stats = dev[candidate["id"]]
        decision, reason = DECISIONS[candidate["id"]]
        rows.append({**candidate, **stats, "decision": decision, "reason": reason})

    lines = [
        "# Project 3 研究冻结记录（Pre-registration）",
        "",
        f"- 冻结时间（UTC）：`{now}`",
        f"- 冻结阶段：**开发区间筛选完成之后、任何留出区间评价之前**",
        f"- 数据版本：P1 价格快照 `{screening['common_window'][0]}` 至 `{screening['common_window'][1]}`（共同有效样本），"
        f"换手率快照 `data/seed/daily_basic.csv`",
        "",
        "## 1. 研究问题与假设",
        "",
        "**核心问题（Project 3）**：换手率因子是否在既有基准之外提供增量信息？",
        "",
        "**假设卡（摘要）**：A 股 20 只固定大盘股，日频，预测未来 5 个观测日复权收盘收益。"
        "机制：换手率反映投资者关注度与交易需求；低换手股票关注不足、流动性溢价更高，"
        "因此低换手率对应更高的预期收益（因子取负号，高分预期高收益）。",
        "",
        "**否定条件**：换手率截面排序与未来收益无关；或增量只来自规模/低波动暴露；"
        "或在留出区间符号反转；或扣成本后净收益不改善。",
        "",
        "## 2. 数据与样本边界",
        "",
        "| 项目 | 设定 |",
        "|---|---|",
        "| 股票池 | P1 固定 20 只 A 股（不含历史成分调整） |",
        "| 价格 | P1 Tushare `daily` + `adj_factor` 复权快照 |",
        "| 换手率 | Tushare `daily_basic.turnover_rate_f`（自由流通口径，%） |",
        "| 样本 | 2023-01-03 至 2026-11-27，945 个交易日，20 只股票 |",
        "| 开发区间 | 2023-01-03 至 2024-12-31 |",
        "| 留出区间 | 2025-01-01 至 2026-11-27（冻结时未参与任何评价） |",
        "| 缺失处理 | 窗口不足记为缺失，不向前填充；截面不足 5 只不标准化 |",
        "",
        "## 3. 主因子、变体与基准（在留出区间之前确定）",
        "",
        "- **主因子 B（C1）**：`tol20 = -mean(turnover_rate_f[t-19:t])`。"
        "20 日窗口按 slide 的“过去 20 日平均换手率”固定，**不因开发区间的窗口比较而更换**。",
        "- **基准 A**：`reversal5 = -(C[t]/C[t-5]-1)`，slide 示例中的经典基准。",
        "- **合成 C（X1）**：`0.5*z(reversal5) + 0.5*z(tol20)`，先统一到同一 Z 分数尺度再等权。",
        "- **有目的变体**：C6 异常换手率（换手率突增）、C7 换手率条件反转（slide 示例 f = z(b)(1-q)）。",
        "- **反例**：C8 高换手条件反转（调节方向相反的设定）。",
        "- **诊断**：C2–C5 窗口/口径、C9 换手率波动、C10 规模与波动正交残差。",
        "",
        "## 4. 评价协议（冻结）",
        "",
        "| 维度 | 设定 |",
        "|---|---|",
        "| 标签 | 未来 5 个观测日复权收盘收益 `C[t+5]/C[t]-1` |",
        "| 因子值 | 每日截面 2.5%/97.5% 缩尾 + Z 分数（沿用 P1） |",
        "| IC | 逐日截面 Pearson；Rank IC 为 Spearman |",
        "| 显著性 | Newey-West t 统计量，滞后 5 期（重叠标签） |",
        "| 分组 | 每日五分组，Q5−Q1 平均未来收益 |",
        "| 回测 | 每 5 日调仓，持仓 5 只，t 日收盘信号 t+1 开盘成交，收盘估值 |",
        "| 成本 | 买入 10 bp、卖出 12 bp（主口径）；另做 0 / 30 bp 情景 |",
        "| 增量检验 | 相关性 + 残差诊断 + Fama-MacBeth 截面回归（至少各一种） |",
        "| 稳健性维度 | ① 时间子区间（开发/留出/分年）② 成本情景 ③ 市场状态 ④ 参数（附录） |",
        "",
        "## 5. 开发区间筛选结果（截至冻结，仅 2023-01-03 至 2024-12-31）",
        "",
        "| 编号 | 角色 | 因子 | Rank IC | NW t | IC 均值 | Q5−Q1 | 价差 t | 天数 | 决策 |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|---|",
    ]
    for row in rows:
        lines.append(
            f"| {row['id']} | {row['role']} | {row['name']} | {row['rank_ic_mean']:.4f} | "
            f"{row['rank_ic_nw_t']:.2f} | {row['ic_mean']:.4f} | {row['q5_minus_q1']:.4f} | "
            f"{row['spread_nw_t']:.2f} | {row['days']} | {row['decision']} |")

    lines += [
        "",
        "**A/B/C（开发区间，共同样本）**",
        "",
        "| 方案 | IC 均值 | Rank IC | Rank IC NW t | Q5−Q1 | 价差 NW t | 天数 |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for factor in ("reversal5", "tol20", "combo_ab"):
        row = abc[factor]
        lines.append(
            f"| {row['variant']} | {row['ic']['ic_mean']:.4f} | {row['ic']['rank_ic_mean']:.4f} | "
            f"{row['ic']['rank_ic_nw_t']:.2f} | {row['quintiles']['q5_minus_q1']:.4f} | "
            f"{row['quintiles']['spread_nw_t']:.2f} | {row['ic']['days']} |")

    lines += [
        "",
        "## 6. 决策记录",
        "",
        "- 主因子仍为 **C1 (tol20)**：窗口由机制与 slide 预先固定；C3/C4 在开发区间 Rank IC 更高，"
        "但属于同一“窗口”维度，**不据此切换**，只在稳健性中报告。",
        "- C6 方向与假设相反（开发区间 Rank IC 为负），**不翻转符号**，作为反例报告。",
        "- C7 的调节效应在开发区间不成立，作为 slide 设计的直接否定结果报告。",
        "- C10 残差在开发区间仍为正，保留为增量诊断。",
        "",
        "## 7. 留出区间声明",
        "",
        f"截至本文件生成时（`{now}`），代码**尚未计算或查看**任何 2025-01-01 之后的 IC、"
        "分组收益或回测结果；`run.py --dev-only` 的输出仅覆盖开发区间。",
        "",
        "## 8. 变更登记规则",
        "",
        "冻结后若因留出区间结果修改因子、窗口、符号或样本，必须在 `docs/experiment_log.md` 中"
        "逐条登记：修改时间、修改内容、修改前结果、修改后重新取得的独立评价区间；"
        "不显著或失败的结果同样完整保留。",
        "",
        "## 9. 机器可读版本",
        "",
        "完整定义与开发区间数值见 `config/p3_frozen.json`。",
        "",
    ]
    DOCS.mkdir(parents=True, exist_ok=True)
    (DOCS / "FREEZE.md").write_text("\n".join(lines), encoding="utf-8")

    frozen = {
        "frozen_at_utc": now,
        "phase": "after_dev_screening_before_holdout",
        "data": {
            "price_snapshot": "data/seed/tushare_daily.csv",
            "turnover_snapshot": "data/seed/daily_basic.csv",
            "start": "2023-01-03", "end": "2026-11-27",
            "assets": 20, "trading_days": 945,
            "dev": ["2023-01-03", "2024-12-31"],
            "holdout": ["2025-01-01", "2026-11-27"],
            "common_sample": ["2023-02-06", "2026-11-20"],
        },
        "design": {
            "A": "reversal5", "B": "tol20", "C": "combo_ab",
            "C_formula": "0.5*z(reversal5)+0.5*z(tol20)",
            "label": "fwd5 = close_adj[t+5]/close_adj[t]-1",
            "preprocess": "cross-sectional 2.5%/97.5% winsorise + z-score",
            "inference": "Newey-West t, lag=5",
            "backtest": {"rebalance": 5, "top_n": 5, "buy_bps": 10, "sell_bps": 12,
                         "execution": "t close signal -> t+1 open trade -> close mark"},
            "robustness_dimensions": ["time", "cost", "market_state", "parameter(附录)"],
        },
        "candidates": rows,
        "dev_abc": screening["dev_abc"],
        "checks": screening["checks"],
        "holdout_seen": False,
        "change_log": [],
    }
    CONFIG.mkdir(parents=True, exist_ok=True)
    (CONFIG / "p3_frozen.json").write_text(
        json.dumps(frozen, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"frozen -> {DOCS / 'FREEZE.md'} and {CONFIG / 'p3_frozen.json'}")


if __name__ == "__main__":
    main()
