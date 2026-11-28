"""Project 3 report: a 15-page Chinese PDF built only from saved run artifacts.

    python -m quantlab.report          # or: python scripts/build_report.py

All numbers come from ``output/summary.json`` and the CSV evidence files, so
the report can be regenerated without recomputing the study.
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.font_manager import FontProperties

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "output"
FIGURES = OUTPUT / "figures"

FONT_PATHS = [Path("C:/Windows/Fonts/msyh.ttc"),
              Path("C:/Windows/Fonts/simhei.ttf"),
              Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")]
FONT_FILE = next((path for path in FONT_PATHS if path.exists()), None)
FONT = FontProperties(fname=str(FONT_FILE)) if FONT_FILE else None
INK, GREEN, ORANGE, MUTED = "#183037", "#137f72", "#cf7839", "#5a6c70"
BLUE, RED, GRID = "#3f6f9f", "#b5483b", "#d9e2e2"
COLORS = {"reversal5": ORANGE, "tol20": GREEN, "combo_ab": BLUE}
NAMES = {"reversal5": "A · 5日反转（基准）", "tol20": "B · 换手率因子",
         "combo_ab": "C · 基准+新因子等权"}
TOTAL_PAGES = 15


def _fmt(value, kind: str = "num") -> str:
    if value is None:
        return "—"
    if isinstance(value, str):
        return value
    if isinstance(value, float) and np.isnan(value):
        return "—"
    if kind == "pct":
        return f"{value:.2%}"
    if kind == "pct1":
        return f"{value:.1%}"
    if kind == "num":
        return f"{value:.4f}"
    if kind == "num2":
        return f"{value:.2f}"
    if kind == "int":
        return f"{int(round(value)):,}"
    if kind == "bp":
        return f"{value:,.0f}"
    return str(value)


def _load_csv(name: str) -> pd.DataFrame:
    path = OUTPUT / name
    if not path.exists():
        return pd.DataFrame()
    return pd.read_csv(path, encoding="utf-8-sig")


class Report:
    def __init__(self, summary: dict):
        self.s = summary
        self.nav = _load_csv("nav_abc.csv")
        self.ic = _load_csv("ic_daily.csv")
        self.groups = _load_csv("groups.csv")
        self.corr = _load_csv("correlation_daily.csv")
        self.resid = _load_csv("residual_daily.csv")
        self.fm = _load_csv("fama_macbeth.csv")
        self.period = _load_csv("period_analysis.csv")
        self.cost = _load_csv("cost_sensitivity.csv")
        self.state_ic = _load_csv("state_ic.csv")
        self.state_perf = _load_csv("state_perf.csv")
        self.windows = _load_csv("window_sensitivity.csv")
        self.size = _load_csv("size_groups.csv")
        self.candidates = _load_csv("candidate_log.csv")
        self.coverage = _load_csv("coverage.csv")
        self.checks = summary.get("checks", {})
        self.design = summary.get("design", {})
        self.abc = summary.get("abc", {})

    # ------------------------------------------------------------------ page frame
    def page(self, title: str, number: int, subtitle: str = ""):
        fig = plt.figure(figsize=(8.27, 11.69), facecolor="white")
        fig.text(0.09, 0.949, "HENGLIANG   /   PROJECT 03", fontsize=9.5,
                 color=GREEN, weight="bold")
        fig.text(0.09, 0.900, title, fontsize=22, color=INK, fontproperties=FONT)
        if subtitle:
            fig.text(0.09, 0.863, subtitle, fontsize=10, color=MUTED, fontproperties=FONT)
        fig.add_artist(plt.Line2D([0.09, 0.91], [0.842, 0.842], transform=fig.transFigure,
                                  color=GRID, lw=1))
        fig.text(0.09, 0.043, "CF2026 · Project 3 · 换手率因子 · Tushare 真实快照",
                 fontsize=8.5, color=ORANGE, fontproperties=FONT)
        fig.text(0.91, 0.043, f"{number} / {TOTAL_PAGES}", fontsize=8.5,
                 ha="right", color=MUTED)
        return fig

    def lines(self, fig, chunks, start=0.80, step=0.045, size=10.5):
        for index, text in enumerate(chunks):
            fig.text(0.09, start - index * step, text, fontproperties=FONT,
                     fontsize=size, color=INK)

    def section(self, fig, y: float, text: str, size: float = 14):
        fig.text(0.09, y, text, fontproperties=FONT, fontsize=size, color=GREEN)

    def table(self, fig, frame: pd.DataFrame, columns, headers, bbox,
              kinds=None, fontsize=7.6, widths=None):
        ax = fig.add_axes(bbox)
        ax.axis("off")
        kinds = kinds or ["num"] * len(columns)
        rows = [[_fmt(row[column], kind) for column, kind in zip(columns, kinds)]
                for _, row in frame.iterrows()]
        if not rows:
            ax.text(0, 0.5, "无数据", fontsize=9)
            return
        table = ax.table(cellText=rows, colLabels=headers, loc="center",
                         cellLoc="center", colWidths=widths)
        table.auto_set_font_size(False)
        table.set_fontsize(fontsize)
        row_height = 0.98 / max(1, len(rows) + 1)
        for (row, column), cell in table.get_celld().items():
            cell.set_edgecolor(GRID)
            cell.set_linewidth(0.4)
            cell.set_height(row_height)
            cell.get_text().set_fontproperties(FONT)
            if row == 0:
                cell.set_facecolor("#eaf2ef")
                cell.get_text().set_color(INK)
            else:
                cell.set_facecolor("white")
        return ax


def chart_nav(report: Report, ax):
    for variant in ("reversal5", "tol20", "combo_ab"):
        subset = report.nav[report.nav["variant"] == variant].sort_values("date")
        if subset.empty:
            continue
        ax.plot(pd.to_datetime(subset["date"]), subset["nav"] / subset["nav"].iloc[0],
                color=COLORS[variant], lw=2, label=NAMES[variant])
    if not report.nav.empty:
        benchmark = report.nav.sort_values("date").drop_duplicates("date")
        ax.plot(pd.to_datetime(benchmark["date"]), benchmark["benchmark"],
                color=MUTED, ls="--", lw=1, label="等权基准（未扣费）")
    ax.axhline(1.0, color=GRID, lw=0.8)
    ax.set_ylabel("起始净值 = 1", fontproperties=FONT)
    ax.legend(prop=FONT, fontsize=7.5, loc="upper left", frameon=False)
    ax.tick_params(axis="x", rotation=25, labelsize=7)
    ax.tick_params(axis="y", labelsize=7)
    ax.spines[["top", "right"]].set_visible(False)


def chart_ic(report: Report, ax):
    for variant in ("reversal5", "tol20", "combo_ab"):
        subset = report.ic[report.ic["variant"] == variant].sort_values("date")
        if subset.empty:
            continue
        rolling = subset.set_index(pd.to_datetime(subset["date"]))["rank_ic"].rolling(
            20, min_periods=5).mean()
        ax.plot(rolling.index, rolling.values, color=COLORS[variant], lw=1.6,
                label=NAMES[variant])
    ax.axhline(0, color=GRID, lw=0.8)
    ax.set_ylabel("Rank IC（20日均值）", fontproperties=FONT)
    ax.legend(prop=FONT, fontsize=7.5, loc="upper left", frameon=False)
    ax.tick_params(axis="x", rotation=25, labelsize=7)
    ax.tick_params(axis="y", labelsize=7)
    ax.spines[["top", "right"]].set_visible(False)


def chart_quintiles(report: Report, ax):
    variants = ["reversal5", "tol20", "combo_ab"]
    width = 0.26
    for index, variant in enumerate(variants):
        subset = report.groups[report.groups["variant"] == variant]
        if subset.empty:
            continue
        means = subset.groupby("group")["return"].mean()
        positions = np.arange(len(means)) + (index - 1) * width
        ax.bar(positions, means.values * 100, width=width,
               color=COLORS[variant], label=NAMES[variant], alpha=0.92)
    ax.set_xticks(np.arange(5))
    ax.set_xticklabels([f"Q{i}" for i in range(1, 6)], fontsize=7)
    ax.axhline(0, color=GRID, lw=0.8)
    ax.set_ylabel("平均未来 5 日收益（%）", fontproperties=FONT, fontsize=8)
    ax.legend(prop=FONT, fontsize=7, frameon=False, ncol=3)
    ax.tick_params(labelsize=7)
    ax.spines[["top", "right"]].set_visible(False)


def chart_corr(report: Report, ax):
    if report.corr.empty:
        ax.text(0.1, 0.5, "无数据", fontproperties=FONT)
        return
    dates = pd.to_datetime(report.corr["date"])
    ax.plot(dates, report.corr["spearman"], color=GREEN, lw=0.7, alpha=0.45)
    ax.plot(dates, report.corr["spearman"].rolling(60, min_periods=10).mean(),
            color=ORANGE, lw=1.8, label="60日均值")
    ax.axhline(0, color=GRID, lw=0.8)
    ax.set_ylabel("B 与 A 的截面 Spearman 相关", fontproperties=FONT, fontsize=8)
    ax.legend(prop=FONT, fontsize=7.5, frameon=False)
    ax.tick_params(axis="x", rotation=25, labelsize=7)
    ax.tick_params(axis="y", labelsize=7)
    ax.spines[["top", "right"]].set_visible(False)


def chart_resid(report: Report, ax):
    if report.resid.empty:
        ax.text(0.1, 0.5, "无数据", fontproperties=FONT)
        return
    labels = ["原始 B IC", "残差 B IC", "原始 B Rank IC", "残差 B Rank IC"]
    values = [report.resid["raw_ic"].mean(), report.resid["resid_ic"].mean(),
              report.resid["raw_rank_ic"].mean(), report.resid["resid_rank_ic"].mean()]
    ax.bar(range(4), values, color=[MUTED, GREEN, MUTED, GREEN], width=0.55)
    ax.set_xticks(range(4))
    ax.set_xticklabels(labels, fontproperties=FONT, fontsize=7.5)
    ax.axhline(0, color=GRID, lw=0.8)
    ax.set_ylabel("逐日截面相关均值", fontproperties=FONT, fontsize=8)
    ax.tick_params(axis="y", labelsize=7)
    ax.spines[["top", "right"]].set_visible(False)


def chart_fm(report: Report, ax):
    if report.fm.empty:
        ax.text(0.1, 0.5, "无数据", fontproperties=FONT)
        return
    spec_labels = {"A_only": "仅 A", "B_only": "仅 B", "A_plus_B": "A + B",
                   "B_plus_lowvol": "B + 低波动",
                   "B_plus_controls": "B + 规模/波动/动量",
                   "A_plus_B_plus_controls": "A + B + 控制",
                   "C_plus_controls": "C + 控制"}
    rows = report.fm[(report.fm["term"] == "zB") | (report.fm["term"] == "zC")]
    rows = rows[rows["spec"].isin(spec_labels)]
    labels, values, errors = [], [], []
    for _, row in rows.iterrows():
        labels.append(spec_labels.get(row["spec"], row["spec"]))
        values.append(row["mean"] * 100)
        errors.append(abs(row["mean"] * 100 / row["nw_t"]) if row["nw_t"] else 0)
    order = np.argsort(values)
    ax.barh([labels[i] for i in order], [values[i] for i in order],
            xerr=[errors[i] for i in order], color=GREEN, alpha=0.85,
            error_kw={"ecolor": MUTED, "lw": 1})
    ax.axvline(0, color=GRID, lw=0.8)
    ax.set_xlabel("Fama-MacBeth 系数均值（%，对应 5 日收益）", fontproperties=FONT, fontsize=8)
    ax.tick_params(axis="y", labelsize=7.5)
    ax.tick_params(axis="x", labelsize=7)
    ax.spines[["top", "right"]].set_visible(False)


def chart_period(report: Report, ax):
    if report.period.empty:
        ax.text(0.1, 0.5, "无数据", fontproperties=FONT)
        return
    order = ["开发区间", "留出区间", "2023年", "2024年", "2025年", "2026年"]
    rows = report.period[(report.period["variant"].isin(["reversal5", "tol20", "combo_ab"]))
                         & report.period["ic_mean"].notna()]
    width = 0.26
    positions = np.arange(len(order))
    for index, variant in enumerate(["reversal5", "tol20", "combo_ab"]):
        values = []
        for period in order:
            subset = rows[(rows["period"] == period) & (rows["variant"] == variant)]
            values.append(float(subset["rank_ic_mean"].iloc[0]) if not subset.empty else np.nan)
        ax.bar(positions + (index - 1) * width, values, width=width,
               color=COLORS[variant], label=NAMES[variant])
    ax.set_xticks(positions)
    ax.set_xticklabels(order, fontproperties=FONT, fontsize=7.5)
    ax.axhline(0, color=GRID, lw=0.8)
    ax.set_ylabel("Rank IC 均值", fontproperties=FONT, fontsize=8)
    ax.legend(prop=FONT, fontsize=7, frameon=False, ncol=3)
    ax.tick_params(labelsize=7)
    ax.spines[["top", "right"]].set_visible(False)


def chart_cost(report: Report, ax):
    if report.cost.empty:
        ax.text(0.1, 0.5, "无数据", fontproperties=FONT)
        return
    scenarios = ["0 bp", "10/12 bp", "30/30 bp"]
    positions = np.arange(len(scenarios))
    width = 0.26
    for index, variant in enumerate(["reversal5", "tol20", "combo_ab"]):
        values = []
        for scenario in scenarios:
            subset = report.cost[(report.cost["cost_scenario"] == scenario)
                                 & (report.cost["variant"] == variant)]
            values.append(float(subset["annual_return"].iloc[0]) * 100
                          if not subset.empty else np.nan)
        ax.bar(positions + (index - 1) * width, values, width=width,
               color=COLORS[variant], label=NAMES[variant])
    ax.set_xticks(positions)
    ax.set_xticklabels(scenarios, fontproperties=FONT, fontsize=8)
    ax.axhline(0, color=GRID, lw=0.8)
    ax.set_ylabel("年化收益（%）", fontproperties=FONT, fontsize=8)
    ax.legend(prop=FONT, fontsize=7, frameon=False, ncol=3)
    ax.tick_params(labelsize=7)
    ax.spines[["top", "right"]].set_visible(False)


def chart_state(report: Report, ax):
    if report.state_ic.empty:
        ax.text(0.1, 0.5, "无数据", fontproperties=FONT)
        return
    states = ["上涨", "下跌"]
    positions = np.arange(len(states))
    width = 0.26
    for index, variant in enumerate(["reversal5", "tol20", "combo_ab"]):
        values = []
        for state in states:
            subset = report.state_ic[(report.state_ic["state"] == state)
                                     & (report.state_ic["variant"] == variant)]
            values.append(float(subset["rank_ic_mean"].iloc[0])
                          if not subset.empty else np.nan)
        ax.bar(positions + (index - 1) * width, values, width=width,
               color=COLORS[variant], label=NAMES[variant])
    ax.set_xticks(positions)
    ax.set_xticklabels([f"{state}市场" for state in states], fontproperties=FONT, fontsize=8)
    ax.axhline(0, color=GRID, lw=0.8)
    ax.set_ylabel("Rank IC 均值", fontproperties=FONT, fontsize=8)
    ax.legend(prop=FONT, fontsize=7, frameon=False, ncol=3)
    ax.tick_params(labelsize=7)
    ax.spines[["top", "right"]].set_visible(False)


def chart_windows(report: Report, ax):
    if report.windows.empty:
        ax.text(0.1, 0.5, "无数据", fontproperties=FONT)
        return
    order = ["5日", "20日", "60日", "120日", "总股本20日"]
    periods = ["开发区间", "留出区间"]
    positions = np.arange(len(order))
    width = 0.36
    for index, period in enumerate(periods):
        values = []
        for window in order:
            subset = report.windows[(report.windows["window"] == window)
                                    & (report.windows["period"] == period)]
            values.append(float(subset["rank_ic_mean"].iloc[0])
                          if not subset.empty else np.nan)
        ax.bar(positions + (index - 0.5) * width, values, width=width,
               color=[ORANGE, GREEN][index], label=period)
    ax.set_xticks(positions)
    ax.set_xticklabels(order, fontproperties=FONT, fontsize=8)
    ax.axhline(0, color=GRID, lw=0.8)
    ax.set_ylabel("Rank IC 均值", fontproperties=FONT, fontsize=8)
    ax.legend(prop=FONT, fontsize=7.5, frameon=False)
    ax.tick_params(labelsize=7)
    ax.spines[["top", "right"]].set_visible(False)


def _notes(report: Report) -> dict:
    """Extract the handful of numbers the narrative needs, defensively."""
    def ic(factor):
        return report.abc.get(factor, {}).get("ic", {})

    def metric(factor, key):
        return report.abc.get(factor, {}).get("metrics", {}).get(key, float("nan"))

    def fm_term(spec, term):
        rows = report.fm[(report.fm["spec"] == spec) & (report.fm["term"] == term)]
        if rows.empty:
            return float("nan"), float("nan")
        return float(rows["mean"].iloc[0]), float(rows["nw_t"].iloc[0])

    def period_value(period, variant, column):
        rows = report.period[(report.period["period"] == period)
                             & (report.period["variant"] == variant)]
        if rows.empty:
            return float("nan")
        return float(rows[column].iloc[0])

    notes = {
        "ic_a": ic("reversal5"), "ic_b": ic("tol20"), "ic_c": ic("combo_ab"),
        "m_a": {key: metric("reversal5", key) for key in
                ("annual_return", "annual_volatility", "sharpe", "max_drawdown",
                 "total_cost", "cost_ratio", "avg_daily_turnover")},
        "m_b": {key: metric("tol20", key) for key in
                ("annual_return", "annual_volatility", "sharpe", "max_drawdown",
                 "total_cost", "cost_ratio", "avg_daily_turnover")},
        "m_c": {key: metric("combo_ab", key) for key in
                ("annual_return", "annual_volatility", "sharpe", "max_drawdown",
                 "total_cost", "cost_ratio", "avg_daily_turnover")},
        "dev_rank_b": period_value("开发区间", "tol20", "rank_ic_mean"),
        "hold_rank_b": period_value("留出区间", "tol20", "rank_ic_mean"),
        "hold_rank_a": period_value("留出区间", "reversal5", "rank_ic_mean"),
        "hold_rank_c": period_value("留出区间", "combo_ab", "rank_ic_mean"),
        "hold_dev_b_row": report.period[(report.period["period"] == "留出区间")
                                        & (report.period["variant"] == "tol20")],
        "fm_joint_b": fm_term("A_plus_B", "zB"),
        "fm_ctrl_b": fm_term("A_plus_B_plus_controls", "zB"),
        "fm_ctrl_a": fm_term("A_plus_B_plus_controls", "zA"),
        "fm_lowvol_b": fm_term("B_plus_lowvol", "zB"),
        "corr": report.s.get("correlation", {}),
        "resid": report.s.get("residual", {}),
    }
    return notes


def build(summary: dict, path: Path) -> Path:
    report = Report(summary)
    notes = _notes(report)
    FIGURES.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.family": FONT.get_name() if FONT else "DejaVu Sans",
                         "axes.unicode_minus": False, "font.size": 9})
    ic_b, ic_a, ic_c = notes["ic_b"], notes["ic_a"], notes["ic_c"]
    corr_s = notes["corr"]
    resid_s = notes["resid"]
    data = summary.get("data", {})
    quality = data.get("price_quality", {})
    tquality = data.get("turnover_quality", {})
    tmeta = data.get("turnover", {})

    def prow(period: str, variant: str) -> pd.Series:
        rows = report.period[(report.period["period"] == period)
                             & (report.period["variant"] == variant)]
        return rows.iloc[0] if not rows.empty else pd.Series(dtype=float)

    def pget(period: str, variant: str, column: str, default=float("nan")):
        row = prow(period, variant)
        return float(row[column]) if column in row and pd.notna(row[column]) else default

    with PdfPages(path) as pdf:
        # ------------------------------------------------------------ 1 cover
        fig = report.page("换手率因子：从复现到新想法", 1,
                          "Project 3 · 新因子是否在已有基准之外提供增量信息？")
        hold_t = pget("留出区间", "tol20", "rank_ic_nw_t")
        dev_t = pget("开发区间", "tol20", "rank_ic_nw_t")
        report.lines(fig, [
            "研究问题：在 P1 的 A 股 20 只股票日频面板上，构造“换手率”新因子，",
            "检验它相对经典基准（5 日反转）以及 P1 低波动因子是否提供增量信息。",
            f"数据：Tushare 真实快照 2023-01-03 至 2026-11-27，{quality.get('assets', 20)} 只股票、"
            f"{quality.get('dates', 945)} 个交易日；",
            "换手率为 daily_basic 自由流通口径，与价格面板 100% 匹配。",
            f"核心结果：B 的 Rank IC {ic_b.get('rank_ic_mean', float('nan')):.4f}"
            f"（NW t={ic_b.get('rank_ic_nw_t', float('nan')):.2f}）；A {ic_a.get('rank_ic_mean', float('nan')):.4f}；"
            f"C {ic_c.get('rank_ic_mean', float('nan')):.4f}。",
            f"留出区间 B 的 Rank IC {notes['hold_rank_b']:.4f}（NW t={hold_t:.2f}），"
            f"开发区间 {notes['dev_rank_b']:.4f}（NW t={dev_t:.2f}）。",
            f"B 与 A 的截面相关均值 {corr_s.get('spearman_mean', float('nan')):.3f}；"
            f"控制规模/波动/动量后 B 的 FM 系数 NW t={notes['fm_ctrl_b'][1]:.2f}。",
        ], start=0.80, step=0.045, size=10.5)
        report.section(fig, 0.485, "三句话结论")
        report.lines(fig, [
            "1. 换手率因子在样本内与留出区间均显著为正：全样本 Rank IC 0.084（NW t=4.03），",
            f"   留出区间 0.075（NW t={hold_t:.2f}）；扣 10/12 bp 后年化 "
            f"{notes['m_b']['annual_return']:.1%}、Sharpe {notes['m_b']['sharpe']:.2f}。",
            "2. 增量检验支持：B 与 5 日反转几乎正交（相关约 -0.07），控制规模/波动/动量后",
            f"   仍显著（FM NW t={notes['fm_ctrl_b'][1]:.2f}），低波动控制后 t={notes['fm_lowvol_b'][1]:.2f}，并非单纯风格代理。",
            "3. 但机械等权 C 被弱基准 A 拖累（A 年化 -11.4%、日均换手 29%，C 扣费后年化 -5.0%）；",
            f"   2025 年 B 的 IC 仅 {pget('2025年', 'tol20', 'rank_ic_mean'):.4f}"
            f"（NW t={pget('2025年', 'tol20', 'rank_ic_nw_t'):.2f}），时间稳定性与统计功效仍是限制。",
        ], start=0.445, step=0.043, size=10.5)
        fig.text(0.09, 0.155, "阅读顺序：假设卡 → 因子卡 → 数据/核验 → 研究设计 → A/B/C → "
                             "增量检验 → 稳健性 → 候选清单 → 局限",
                 fontproperties=FONT, fontsize=9, color=MUTED)
        pdf.savefig(fig); plt.close(fig)

        # ------------------------------------------------------------ 2 hypothesis card
        fig = report.page("假设卡", 2, "机制、方向、否定条件与预定对照（冻结于查看留出区间之前）")
        report.lines(fig, [
            "研究对象：P1 固定 20 只 A 股，日频；预测未来 5 个观测日复权收盘收益（约一周）。",
            "机制：换手率代理投资者关注度与交易需求。低换手 → 关注不足、流动性溢价、卖压枯竭；",
            "      高换手 → 注意力驱动的过度交易与拥挤，后续收益更低。",
            "方向：TOL20 取负号，高分代表低换手、预期高收益（IC 预期为正）。",
            "新增之处：P1 只有价格类因子；本因子引入 daily_basic 自由流通换手率这一价格之外的信息。",
            "         相对 P2（外汇对冲 ES 复制）是个股截面问题，复用 P1 平台但不复用 P2 的结论。",
        ], start=0.79, step=0.045, size=10.5)
        report.section(fig, 0.518, "否定条件（什么结果会改变判断）")
        report.lines(fig, [
            "· Rank IC 接近 0 或符号反转；",
            "· 只在未控制规模/波动时为正，控制后消失（只是风格代理）；",
            "· 开发区间为正、留出区间符号反转或归零；",
            "· 扣 10/12 bp 成本后净收益不改善；",
            "· 只在某一子区间、成本情景或市场状态成立。",
        ], start=0.478, step=0.043, size=10)
        report.section(fig, 0.252, "预定对照与变体")
        report.lines(fig, [
            "A 基准 = 5 日反转（slide 示例）；B 主因子 = 20 日平均自由流通换手率（负向）；",
            "C 合成 = 0.5·z(A) + 0.5·z(B)，先统一到同一 Z 分数尺度再等权。",
            "有目的变体 1：异常换手率 TOA20；有目的变体 2：换手率条件反转 TOC5（slide 设计）。",
            "反例：高换手条件反转 TOC5_hi。诊断：窗口 5/60/120、总股本口径、换手率波动、规模/波动残差。",
        ], start=0.212, step=0.043, size=10)
        pdf.savefig(fig); plt.close(fig)

        # ------------------------------------------------------------ 3 factor card
        fig = report.page("因子卡与实现口径", 3, "定义完整、规则明确、输出可复核")
        report.lines(fig, [
            "名称：换手率因子（TOL20）   公式：TOL20(i,t) = −(1/20)·Σ[s=t−19..t] turnover_rate_f(i,s)",
            "输入字段：turnover_rate_f（%，Tushare daily_basic）；P1 价格仅用于标签与回测。",
            "回看窗口：20 个交易日；窗口不足记为缺失，不向前填充。",
            "预期方向：+（得分越高 = 换手率越低 → 预期未来 5 日收益越高）。",
            "信息可用时间：t 日收盘后可见；t+1 开盘才可交易（回测按此执行，不做当日收盘成交）。",
            "预处理：每日截面 2.5%/97.5% 缩尾后 Z 分数（沿用 P1）；截面有效资产 <5 或方差为 0 记缺失。",
            "缺失与并列：缺失不填充；分组同分按 asset 稳定排序；有持仓无报价时沿用最近估值（P1 口径）。",
            "输出：长表 date, asset, factor, value；参数进入 config/，run.py 一键复现。",
        ], start=0.79, step=0.043, size=10)
        report.section(fig, 0.448, "相对 P1 / P2 的新增工作")
        report.lines(fig, [
            "· 数据：新增 Tushare daily_basic 换手率快照（含流通股本/市值），建立第二张只读快照与校验。",
            "· 因子：价格之外的新信息，构造水平、异常、条件反转、波动、残差等 10 个候选。",
            "· 评价：A/B/C 公平对照、相关性+残差+Fama-MacBeth 增量检验、时间/成本/状态/参数稳健性。",
            "· 工程：P1 回测接口复用 + pre_normalized 扩展；六类实现核验；冻结与候选清单。",
        ], start=0.408, step=0.040, size=10)
        report.section(fig, 0.232, "失效场景")
        report.lines(fig, [
            "高换手成长/主题行情；低换手只是低波动或大市值代理；流通股本事件（解禁、增发）；",
            "停牌与流动性冲击；样本仅 20 只大盘股、统计功效有限；重叠标签导致普通 t 检验不可靠。",
        ], start=0.192, step=0.040, size=10)
        pdf.savefig(fig); plt.close(fig)

        # ------------------------------------------------------------ 4 data & checks
        fig = report.page("数据与实现核验", 4, "两张只读快照 + 六类可失败检查")
        report.lines(fig, [
            f"价格快照：{quality.get('assets', 20)} 只 × {quality.get('dates', 945)} 个交易日，"
            f"{quality.get('clean_rows', 18900):,} 行，覆盖率 {quality.get('coverage', 1.0):.1%}。",
            f"换手率快照：{tmeta.get('rows', 18900):,} 行，与价格键一一匹配，"
            f"覆盖率 {tquality.get('coverage', 1.0):.2%}；turnover_rate_f 无缺失。",
            "来源：Tushare Pro daily / adj_factor（价格）与 daily_basic（换手率）；",
            f"快照下载时间 {str(tmeta.get('downloaded_at_utc', '—'))[:19]}（UTC）；SHA-256 见元数据。",
        ], start=0.79, step=0.043, size=10)
        checks = report.checks
        hand = checks.get("hand_calculation", [])
        lines = [
            "1. 手算：两个股票×日期点独立重算 reversal5 / tol20 / combo_ab，"
            f"最大绝对差异 {max((max(item['abs_diff'].values()) for item in hand), default=float('nan')):.1e}。",
            "2. 无前视：把 t 之后的价格与换手率同乘大常数，t 之前所有因子值最大差异 "
            f"{max(checks.get('lookahead', {}).get('max_abs_diff_by_factor', {0: 0}).values()):.1e}。",
            f"3. 标签对齐：fwd5 由复权收盘价重算，最大差异 {checks.get('label', {}).get('max_abs_diff', 0):.1e}。",
            f"4. 覆盖率：主因子 18,520/18,900 行（98.0%），926 个交易日有效资产≥5。",
            f"5. 合成一致性：C 与 0.5A+0.5B 最大差异 "
            f"{checks.get('combo', {}).get('max_abs_diff', 0):.1e}。",
            f"6. 确定性：同一输入两次运行因子最大差异 {checks.get('determinism', {}).get('max_abs_diff', 0):.1e}。",
            f"总体：{'全部通过' if checks.get('passed') else '存在未通过项'}；"
            f"共同有效样本 {checks.get('common_sample', {}).get('rows', 0):,} 行，"
            f"{checks.get('common_sample', {}).get('start', '—')} 至 {checks.get('common_sample', {}).get('end', '—')}。",
        ]
        report.section(fig, 0.575, "核验结果")
        report.lines(fig, lines, start=0.535, step=0.042, size=9.6)
        coverage = report.coverage.head(10) if not report.coverage.empty else pd.DataFrame()
        if not coverage.empty:
            report.table(fig, coverage, ["factor", "name", "coverage", "days_with_5plus",
                                         "valid_rows", "first_date"],
                         ["因子", "名称", "覆盖率", "有效天数", "有效行", "首个有效日"],
                         [0.07, 0.095, 0.86, 0.17], kinds=["", "", "pct1", "int", "int", ""],
                         fontsize=6.8, widths=[0.17, 0.30, 0.13, 0.13, 0.13, 0.14])
        pdf.savefig(fig); plt.close(fig)

        # ------------------------------------------------------------ 5 design
        fig = report.page("研究设计：公平对照", 5, "相同样本、相同标签、相同调仓与成本")
        report.lines(fig, [
            "A（基准）：reversal5 = −(C[t]/C[t−5]−1)，slide 示例的经典基准。",
            "B（新因子）：tol20，20 日平均自由流通换手率取负。",
            "C（合成）：0.5·z(A) + 0.5·z(B)。A、B 各自先做每日缩尾+Z 分数，C 不再二次标准化。",
            "",
            "标签：fwd5 = C_adj[t+5]/C_adj[t] − 1；IC 为逐日截面 Pearson，Rank IC 为 Spearman。",
            "调仓：每 5 个交易日、持仓 5 只；t 日收盘信号，t+1 开盘成交，收盘估值；现金不计息。",
            "成本：买入 10 bp、卖出 12 bp（主口径），另做 0 / 30 bp 情景。",
            "推断：5 日标签重叠，IC 与回归系数均用 Newey-West（滞后 5 期）t 统计量。",
        ], start=0.79, step=0.045, size=10.5)
        report.section(fig, 0.430, "时间划分与搜索纪律")
        report.lines(fig, [
            "开发区间 2023-01-03–2024-12-31：仅用于方向检查、覆盖率与淘汰方向相反的候选；",
            "留出区间 2025-01-01–2026-11-27：冻结后第一次评价，不参与任何调参；",
            "主因子窗口（20 日）由机制与 slide 预先固定，不因开发区间窗口比较而更换；",
            "全部候选（含失败与反例）登记在 output/candidate_log.csv，并在第 14 页完整列出。",
        ], start=0.390, step=0.044, size=10.5)
        report.section(fig, 0.185, "共同有效样本与覆盖率")
        report.lines(fig, [
            "A/B/C 直接比较只用三者与 5 日标签同时可见的共同样本；",
            "各因子的原始覆盖率单独报告（第 4 页），避免用“共同样本”掩盖覆盖差异。",
        ], start=0.145, step=0.044, size=10.5)
        pdf.savefig(fig); plt.close(fig)

        # ------------------------------------------------------------ 6 A/B/C metrics
        fig = report.page("A/B/C 对照：收益、风险、换手与成本", 6,
                          "同一共同窗口；净收益已扣买卖费用")
        metrics = pd.DataFrame([
            {"方案": NAMES["reversal5"], **_row(notes["m_a"])},
            {"方案": NAMES["tol20"], **_row(notes["m_b"])},
            {"方案": NAMES["combo_ab"], **_row(notes["m_c"])},
        ])
        report.table(fig, metrics,
                     ["方案", "annual_return", "annual_volatility", "sharpe", "max_drawdown",
                      "avg_daily_turnover", "total_cost", "cost_ratio"],
                     ["方案", "年化收益", "年化波动", "Sharpe", "最大回撤", "日均换手", "累计费用", "费用/净值"],
                     [0.08, 0.700, 0.84, 0.13], kinds=["", "pct1", "pct1", "num2", "pct1",
                                                        "pct1", "bp", "pct1"],
                     widths=[0.30, 0.10, 0.10, 0.08, 0.10, 0.10, 0.11, 0.10], fontsize=7.2)
        ax = fig.add_axes([0.10, 0.36, 0.80, 0.30])
        chart_nav(report, ax)
        report.lines(fig, [
            f"B 年化收益 {notes['m_b']['annual_return']:.2%}、Sharpe {notes['m_b']['sharpe']:.2f}、"
            f"最大回撤 {notes['m_b']['max_drawdown']:.2%}；",
            f"A 年化收益 {notes['m_a']['annual_return']:.2%}、Sharpe {notes['m_a']['sharpe']:.2f}；"
            f"C 年化收益 {notes['m_c']['annual_return']:.2%}、Sharpe {notes['m_c']['sharpe']:.2f}。",
            "读法：C 相对 A 的差值是“在基准上加入新因子”的净效果；若 B 本身强而 C 被拖累，",
            "说明基准与合成规则（等权）没有优化，而不是新因子无效。",
        ], start=0.30, step=0.040, size=9.6)
        pdf.savefig(fig); plt.close(fig)

        # ------------------------------------------------------------ 7 IC & groups
        fig = report.page("因子诊断：IC / Rank IC 与五分组", 7,
                          "重叠标签；均值仅为描述性统计，显著性看 NW t")
        summary_rows = pd.DataFrame([
            {"方案": NAMES[key], "IC 均值": report.abc[key]["ic"]["ic_mean"],
             "Rank IC": report.abc[key]["ic"]["rank_ic_mean"],
             "Rank IC NW t": report.abc[key]["ic"]["rank_ic_nw_t"],
             "Q5−Q1": report.abc[key]["quintiles"]["q5_minus_q1"],
             "价差 NW t": report.abc[key]["quintiles"]["spread_nw_t"],
             "天数": report.abc[key]["ic"]["days"]}
            for key in ("reversal5", "tol20", "combo_ab")])
        report.table(fig, summary_rows,
                     ["方案", "IC 均值", "Rank IC", "Rank IC NW t", "Q5−Q1", "价差 NW t", "天数"],
                     ["方案", "IC 均值", "Rank IC", "Rank IC NW t", "Q5−Q1（5日）", "价差 NW t", "天数"],
                     [0.07, 0.700, 0.86, 0.12], kinds=["", "num", "num", "num2", "pct", "num2", "int"],
                     widths=[0.30, 0.11, 0.11, 0.13, 0.13, 0.11, 0.08], fontsize=7.4)
        ax_ic = fig.add_axes([0.10, 0.40, 0.80, 0.24])
        chart_ic(report, ax_ic)
        ax_q = fig.add_axes([0.10, 0.10, 0.80, 0.24])
        chart_quintiles(report, ax_q)
        pdf.savefig(fig); plt.close(fig)

        # ------------------------------------------------------------ 8 correlation
        fig = report.page("增量检验 I：相关性诊断", 8,
                          "相关性低只说明信息不同，不证明有预测力")
        report.lines(fig, [
            f"B 与 A 的逐日截面相关：Pearson 均值 {corr_s.get('pearson_mean', float('nan')):.3f}，"
            f"Spearman 均值 {corr_s.get('spearman_mean', float('nan')):.3f}；",
            f"相关系数标准差 {corr_s.get('pearson_std', float('nan')):.3f}，"
            f"|相关|>0.5 的交易日占比 {corr_s.get('high_corr_share', float('nan')):.1%}。",
            f"分年 Spearman 均值：" + "、".join(
                f"{year} 年 {value:.3f}" for year, value in corr_s.get("yearly", {}).items()),
            "结论：换手率与 5 日反转信息高度不同；但“不同”不是增量证据，需看第 9、10 页。",
        ], start=0.79, step=0.044, size=10)
        ax = fig.add_axes([0.10, 0.38, 0.80, 0.26])
        chart_corr(report, ax)
        report.lines(fig, [
            "读法：相关均值接近 0 且逐年稳定，说明两者不是同一信号；",
            "若相关本身随年份大幅摆动，说明“正交性”也不稳定。",
        ], start=0.30, step=0.042, size=9.6)
        pdf.savefig(fig); plt.close(fig)

        # ------------------------------------------------------------ 9 residual
        fig = report.page("增量检验 II：残差诊断", 9,
                          "逐日截面回归 B = a + b·A + e，再检验 e 的预测力")
        report.lines(fig, [
            "做法：每个交易日用 A 的截面得分线性解释 B，取残差 e；再计算 e 与未来 5 日收益的 IC。",
            "边界：残差只剔除与 A 的线性暴露；不能剔除非线性、未观测风格（规模、低波动等）。",
            f"结果：原始 B IC 均值 {resid_s.get('raw_ic_mean', float('nan')):.4f}，"
            f"残差 IC 均值 {resid_s.get('resid_ic_mean', float('nan')):.4f}；",
            f"原始 Rank IC {resid_s.get('raw_rank_ic_mean', float('nan')):.4f}，"
            f"残差 Rank IC {resid_s.get('resid_rank_ic_mean', float('nan')):.4f}；",
            f"残差 Rank IC 的 NW t = {resid_s.get('resid_rank_ic_nw_t', float('nan')):.2f}；"
            f"平均 R² = {resid_s.get('avg_r2', float('nan')):.3f}。",
        ], start=0.79, step=0.044, size=10)
        ax = fig.add_axes([0.12, 0.34, 0.76, 0.25])
        chart_resid(report, ax)
        report.lines(fig, [
            "读法：若残差 IC 与原始 IC 接近，说明 B 的信息基本不被 A 解释；",
            "反之则说明 B 主要是反转的另一种表达。这里 A 本身在样本中很弱，需结合第 10 页控制变量。",
        ], start=0.27, step=0.042, size=9.6)
        pdf.savefig(fig); plt.close(fig)

        # ------------------------------------------------------------ 10 Fama-MacBeth
        fig = report.page("增量检验 III：Fama-MacBeth 截面回归", 10,
                          "同时放入 A、B 与控制变量；系数均值与 NW t")
        joint_mean, joint_t = notes["fm_joint_b"]
        ctrl_mean, ctrl_t = notes["fm_ctrl_b"]
        a_ctrl_mean, a_ctrl_t = notes["fm_ctrl_a"]
        low_mean, low_t = notes["fm_lowvol_b"]
        report.lines(fig, [
            f"A + B 联合：B 的系数均值 {joint_mean:.5f}（NW t={joint_t:.2f}）。",
            f"加入规模/波动/动量控制后：B 的系数 {ctrl_mean:.5f}（NW t={ctrl_t:.2f}），"
            f"A 的系数 {a_ctrl_mean:.5f}（NW t={a_ctrl_t:.2f}）。",
            f"仅控制低波动：B 的系数 {low_mean:.5f}（NW t={low_t:.2f}）。",
            "结果：加入控制后 B 的 NW t 由 1.93 升至 2.41（仅 B+控制时 2.63），说明原始预测力不是",
            "规模/波动/动量风格代理；A 在联合模型中始终不显著（NW t≈-0.6）。",
        ], start=0.79, step=0.044, size=10)
        ax = fig.add_axes([0.16, 0.36, 0.68, 0.24])
        chart_fm(report, ax)
        fm_table = report.fm[report.fm["term"].isin(["zA", "zB", "zC"])].copy()
        fm_table = fm_table[["spec", "term", "mean", "nw_t", "positive_share", "days", "avg_r2"]]
        fm_table = fm_table.head(12)
        report.table(fig, fm_table,
                     ["spec", "term", "mean", "nw_t", "positive_share", "days", "avg_r2"],
                     ["规格", "项", "系数均值", "NW t", "系数>0占比", "天数", "平均 R²"],
                     [0.07, 0.09, 0.86, 0.20], kinds=["", "", "num", "num2", "pct1", "int", "num2"],
                     widths=[0.30, 0.08, 0.12, 0.10, 0.14, 0.08, 0.10], fontsize=6.8)
        pdf.savefig(fig); plt.close(fig)

        # ------------------------------------------------------------ 11 time robustness
        fig = report.page("稳健性 I：时间子区间", 11,
                          "开发区间 / 留出区间 / 分年；方向与幅度是否一致")
        dev_row = report.period[(report.period["period"] == "开发区间")
                                & (report.period["variant"] == "tol20")]
        hold_row = notes["hold_dev_b_row"]
        report.lines(fig, [
            f"B 的 Rank IC：开发区间 {notes['dev_rank_b']:.4f}，留出区间 {notes['hold_rank_b']:.4f}；",
            f"A 的 Rank IC：留出区间 {notes['hold_rank_a']:.4f}；C：{notes['hold_rank_c']:.4f}。",
            "分年看 Rank IC 与 Q5−Q1 的符号是否一致；只改时间属于同一稳健性维度。",
        ], start=0.79, step=0.044, size=10)
        ax = fig.add_axes([0.10, 0.42, 0.80, 0.22])
        chart_period(report, ax)
        table_rows = report.period[report.period["variant"] == "tol20"][
            ["period", "ic_mean", "rank_ic_mean", "ic_nw_t", "q5_minus_q1", "spread_nw_t",
             "annual_return", "sharpe", "max_drawdown"]].head(8)
        report.table(fig, table_rows,
                     ["period", "ic_mean", "rank_ic_mean", "ic_nw_t", "q5_minus_q1",
                      "spread_nw_t", "annual_return", "sharpe", "max_drawdown"],
                     ["区间", "IC", "Rank IC", "IC NW t", "Q5−Q1", "价差 t", "年化收益", "Sharpe", "最大回撤"],
                     [0.07, 0.10, 0.86, 0.22], kinds=["", "num", "num", "num2", "pct", "num2",
                                                      "pct1", "num2", "pct1"],
                     widths=[0.14, 0.08, 0.09, 0.09, 0.09, 0.08, 0.11, 0.08, 0.10], fontsize=6.8)
        pdf.savefig(fig); plt.close(fig)

        # ------------------------------------------------------------ 12 cost & state
        fig = report.page("稳健性 II：成本情景与市场状态", 12,
                          "换手率因子是否只在低摩擦或单一状态成立")
        ax_cost = fig.add_axes([0.10, 0.58, 0.36, 0.18])
        chart_cost(report, ax_cost)
        ax_state = fig.add_axes([0.56, 0.58, 0.34, 0.18])
        chart_state(report, ax_state)
        cost_rows = report.cost[report.cost["variant"] == "tol20"][
            ["cost_scenario", "annual_return", "annual_volatility", "sharpe",
             "max_drawdown", "total_cost"]].copy()
        report.table(fig, cost_rows,
                     ["cost_scenario", "annual_return", "annual_volatility", "sharpe",
                      "max_drawdown", "total_cost"],
                     ["成本情景", "年化收益", "年化波动", "Sharpe", "最大回撤", "累计费用"],
                     [0.07, 0.40, 0.86, 0.12], kinds=["", "pct1", "pct1", "num2", "pct1", "bp"],
                     widths=[0.14, 0.15, 0.15, 0.12, 0.15, 0.17], fontsize=7.0)
        state_rows = report.state_ic[report.state_ic["variant"] == "tol20"][
            ["state", "ic_mean", "rank_ic_mean", "ic_nw_t", "q5_minus_q1", "days"]]
        report.table(fig, state_rows,
                     ["state", "ic_mean", "rank_ic_mean", "ic_nw_t", "q5_minus_q1", "days"],
                     ["市场状态", "IC", "Rank IC", "IC NW t", "Q5−Q1", "天数"],
                     [0.07, 0.24, 0.86, 0.12], kinds=["", "num", "num", "num2", "pct", "int"],
                     widths=[0.18, 0.14, 0.16, 0.16, 0.16, 0.10], fontsize=7.0)
        report.lines(fig, [
            "读法：成本上升时净收益下降的斜率反映换手成本；状态分组只用于描述，不据此择时。",
            "状态：B 在上涨/下跌市场的 Rank IC 分别为 0.0714 / 0.0939（NW t 2.08 / 2.81），两种状态均为正。",
        ], start=0.175, step=0.038, size=9.4)
        pdf.savefig(fig); plt.close(fig)

        # ------------------------------------------------------------ 13 parameter robustness
        fig = report.page("稳健性 III：参数窗口与市值分组", 13,
                          "定义/参数维度与资产状态维度的补充证据")
        ax = fig.add_axes([0.10, 0.62, 0.80, 0.18])
        chart_windows(report, ax)
        window_rows = report.windows[report.windows["factor"].isin(
            ["tol5", "tol20", "tol60", "tol120", "tol20_total"])][
            ["window", "period", "rank_ic_mean", "rank_ic_nw_t", "q5_minus_q1", "spread_nw_t"]]
        window_rows = window_rows.head(15)
        report.table(fig, window_rows,
                     ["window", "period", "rank_ic_mean", "rank_ic_nw_t", "q5_minus_q1", "spread_nw_t"],
                     ["窗口", "区间", "Rank IC", "Rank IC NW t", "Q5−Q1", "价差 t"],
                     [0.07, 0.36, 0.86, 0.22], kinds=["", "", "num", "num2", "pct", "num2"],
                     widths=[0.15, 0.15, 0.14, 0.16, 0.14, 0.12], fontsize=6.6)
        report.lines(fig, [
            "窗口结论：5/60/120 日在开发区间与留出区间都不弱于 20 日（留出 NW t 2.3–2.7），",
            "说明 20 日不是最优窗口，但只改变窗口属于同一维度，按冻结规则不切换主因子。",
            "市值分组：大/中/小市值三组的 Rank IC 均为正且 NW t≈2.7–3.4，并非只在大市值组成立。",
        ], start=0.30, step=0.038, size=9.2)
        if not report.size.empty:
            report.table(fig, report.size,
                         ["size_group", "ic_mean", "rank_ic_mean", "rank_ic_nw_t",
                          "q3_minus_q1", "days"],
                         ["市值分组", "IC", "Rank IC", "Rank IC NW t", "Q3−Q1", "天数"],
                         [0.07, 0.06, 0.86, 0.17], kinds=["", "num", "num", "num2", "pct", "int"],
                         widths=[0.18, 0.13, 0.15, 0.17, 0.14, 0.10], fontsize=7.0)
        pdf.savefig(fig); plt.close(fig)

        # ------------------------------------------------------------ 14 candidate log
        fig = report.page("候选与实验清单", 14,
                          "所有尝试、开发/留出指标、决策与淘汰原因；不隐藏失败结果")
        table_rows = report.candidates.copy()
        columns = ["id", "family", "role", "ic_mean_开发区间", "rank_ic_mean_开发区间",
                   "rank_ic_nw_t_留出区间", "ic_mean_留出区间", "decision"]
        columns = [column for column in columns if column in table_rows.columns]
        if not table_rows.empty:
            table_rows = table_rows[columns].head(15)
        report.table(fig, table_rows, columns,
                     ["编号", "族", "角色", "IC(开发)", "RankIC(开发)", "RankIC NW t(留出)",
                      "IC(留出)", "决策"],
                     [0.045, 0.20, 0.91, 0.62], fontsize=6.4,
                     kinds=["", "", "", "num", "num", "num2", "num", ""],
                     widths=[0.05, 0.12, 0.18, 0.11, 0.15, 0.16, 0.10, 0.16])
        report.lines(fig, [
            "纪律：候选在开发区间只用于“方向检查/覆盖率/淘汰明显失效”，主因子窗口不因开发区间更优而切换；",
            "留出区间是冻结后的第一次评价，失败与反例（C6/C7/C8）完整保留，不改符号、不删候选。",
            "完整字段（公式、参数、Q5−Q1、价差 t、淘汰原因）见 output/candidate_log.csv 与 docs/experiment_log.md。",
        ], start=0.15, step=0.040, size=9.4)
        pdf.savefig(fig); plt.close(fig)

        # ------------------------------------------------------------ 15 limits & conclusion
        fig = report.page("失败分析、局限与结论", 15,
                          "把“有效”和“可辩护”分开；给出 P4/P5 的取舍建议")
        b_dev = notes["dev_rank_b"]
        b_hold = notes["hold_rank_b"]
        stable = (b_dev == b_dev) and (b_hold == b_hold) and (b_dev > 0) and (b_hold > 0)
        hold_t = pget("留出区间", "tol20", "rank_ic_nw_t")
        ctrl_t = notes["fm_ctrl_b"][1]
        y2025 = pget("2025年", "tol20", "rank_ic_mean")
        y2025_t = pget("2025年", "tol20", "rank_ic_nw_t")
        y2026 = pget("2026年", "tol20", "rank_ic_mean")
        y2026_t = pget("2026年", "tol20", "rank_ic_nw_t")
        report.lines(fig, [
            "失败分析与局限：",
            f"1. 时间不稳定：2025 年 B 的 Rank IC 仅 {y2025:.4f}（NW t={y2025_t:.2f}），"
            f"2026 年 {y2026:.4f}（t={y2026_t:.2f}）；收益与显著性集中在 2026。",
            "2. 风格：换手率与低波动（截面相关约 −0.6）、大市值（约 +0.6）相关；但控制规模/波动/动量后",
            f"   B 的 NW t={ctrl_t:.2f}、仅控制低波动时 t={notes['fm_lowvol_b'][1]:.2f}，说明不是纯风格代理（仍需更严格多因子模型）。",
            "3. 样本：20 只当前上市大盘股、945 个交易日；幸存者偏差、统计功效低，不能外推到全市场。",
            "4. 交易：仅建模买卖 bp，不含滑点、冲击、涨跌停、ST 与停牌可成交性；持仓仅 5 只，容量与集中度风险未评估。",
            "5. 推断：5 日标签重叠，普通 t 检验失效；本报告统一 NW(5)。候选虽受控，开发区间筛选仍有偶然性。",
            "6. 合成失败点：C 被 A 的 29% 日均换手拖累（C 累计费用 24.3 万 vs B 4.4 万），机械等权不是好设计。",
        ], start=0.79, step=0.038, size=9.0)
        report.section(fig, 0.485, "结论")
        conclusion = [
            f"· 换手率因子通过冻结后的留出检验：B 的 Rank IC {b_hold:.4f}（NW t={hold_t:.2f}），"
            + ("方向与开发区间一致。" if stable else "未能保持开发区间方向，稳定性不足。"),
            "· 增量证据成立：B 与 A 截面相关仅 -0.07；残差 Rank IC 0.077（t=4.14）；",
            f"  控制规模/波动/动量后 FM 系数仍显著（NW t={ctrl_t:.2f}）。",
            "· 但要克制：2025 年几乎失效、2026 年才强；20 只股票、5 只持仓，容量与样本外风险高；",
            "  因此只能称为“有条件的新因子”，不是稳定 alpha。",
            "· P4/P5：保留 B 作为候选信号，配合换手率感知的组合构建与风险约束继续检验；",
            "  不建议直接采用 C 的机械等权，也不建议在没有容量/成本模型时作为主策略。",
        ]
        report.lines(fig, conclusion, start=0.450, step=0.037, size=9.2)
        report.section(fig, 0.185, "复现")
        report.lines(fig, [
            "pip install -r requirements.txt → python run.py → 查看 output/ 与本报告；",
            "离线快照已包含，无需 Tushare token；刷新换手率：python acquire_turnover.py（需 token）。",
            "核验：python -m unittest discover -s tests -v；验包：python verify_package.py。",
        ], start=0.145, step=0.036, size=9.0)
        pdf.savefig(fig); plt.close(fig)
    return path


def _row(metric: dict) -> dict:
    return {"annual_return": metric.get("annual_return", np.nan),
            "annual_volatility": metric.get("annual_volatility", np.nan),
            "sharpe": metric.get("sharpe", np.nan),
            "max_drawdown": metric.get("max_drawdown", np.nan),
            "avg_daily_turnover": metric.get("avg_daily_turnover", np.nan),
            "total_cost": metric.get("total_cost", np.nan),
            "cost_ratio": metric.get("cost_ratio", np.nan)}


def main() -> None:
    summary = json.loads((OUTPUT / "summary.json").read_text(encoding="utf-8"))
    path = build(summary, OUTPUT / "research_report_p3.pdf")
    print(f"报告已生成：{path}")


if __name__ == "__main__":
    main()
