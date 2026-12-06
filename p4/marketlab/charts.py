"""Matplotlib figures for the Project 4 PDF report."""
from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.font_manager import FontProperties

from . import data as D

ROOT = Path(__file__).resolve().parents[1]
FONT_PATHS = [Path("C:/Windows/Fonts/msyh.ttc"),
              Path("C:/Windows/Fonts/simhei.ttf"),
              Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")]
FONT_FILE = next((path for path in FONT_PATHS if path.exists()), None)
if FONT_FILE:
    _font = FontProperties(fname=str(FONT_FILE))
    plt.rcParams["font.family"] = _font.get_name()
plt.rcParams["axes.unicode_minus"] = False

GREEN, ORANGE, RED, BLUE, GRAY = "#137f72", "#cf7839", "#b5483b", "#3f6f9f", "#6b7c80"
INK, GRID = "#183037", "#dfe6e5"
EVENTS = [("2026-09-17", "美联储加息"), ("2026-10-22", "创业板失守2600"),
          ("2026-11-16", "英伟达冲击"), ("2026-11-27", "国常会稳市"),
          ("2026-12-04", "微盘股急跌")]


def _style(ax, title: str, ylabel: str = "") -> None:
    ax.set_title(title, fontsize=11, color=INK, loc="left", pad=8)
    ax.set_ylabel(ylabel, fontsize=9, color=GRAY)
    ax.grid(axis="y", color=GRID, linewidth=0.7)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID)
    ax.tick_params(labelsize=8, colors=GRAY)


def _save(fig, out: Path, name: str) -> None:
    fig.savefig(out / name, dpi=160, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"  chart {name}")


def _events(ax, labels: bool = True) -> None:
    low, high = ax.get_ylim()
    for index, (day, label) in enumerate(EVENTS):
        ax.axvline(pd.Timestamp(day), color=GRAY, linewidth=0.7, linestyle="--", alpha=0.6)
        if labels:
            offset = 0 if index % 2 == 0 else (high - low) * 0.10
            ax.text(pd.Timestamp(day), high - offset, label, rotation=90,
                    fontsize=6.2, color=GRAY, va="top", ha="right")


def index_paths(evidence: dict, out: Path) -> None:
    paths = evidence["paths"]
    keep = ["上证综指", "沪深300", "创业板指", "科创50", "中证1000"]
    fig, ax = plt.subplots(figsize=(10, 4.6))
    for name in keep:
        part = paths[paths["name"] == name]
        ax.plot(part["date"], part["value"], linewidth=1.6, label=name)
    ax.axhline(100, color=GRAY, linewidth=0.7)
    ax.set_ylim(65, 112)
    ax.legend(fontsize=8, frameon=False, ncol=5, loc="lower left")
    _style(ax, "以 2026-09-04 为 100：三个月的三段式下行", "指数（2026-09-04 = 100）")
    _events(ax)
    _save(fig, out, "fig_index_paths.png")


def drawdown(evidence: dict, out: Path) -> None:
    index = D.load_index()
    fig, ax = plt.subplots(figsize=(10, 4.2))
    for name in ("上证综指", "沪深300", "创业板指", "科创50"):
        series = index[index["name"] == name].sort_values("date").set_index("date")["close"]
        series = series.loc["2026-01-02":"2026-12-04"]
        dd = series / series.cummax() - 1
        ax.plot(dd.index, dd * 100, linewidth=1.5, label=name)
    ax.axhline(0, color=GRAY, linewidth=0.7)
    ax.legend(fontsize=8, frameon=False, ncol=4, loc="lower left")
    _style(ax, "从 2026 年高点的回撤：成长指数已腰斩", "回撤（%）")
    _events(ax, labels=False)
    _save(fig, out, "fig_drawdown.png")


def breadth_chart(evidence: dict, out: Path) -> None:
    breadth = evidence["breadth_daily"]
    part = breadth[(breadth["date"] >= pd.Timestamp("2026-09-04")) & (breadth["date"] <= pd.Timestamp("2026-12-04"))]
    fig, axes = plt.subplots(2, 1, figsize=(10, 5.6), sharex=True,
                             gridspec_kw={"height_ratios": [1, 1], "hspace": 0.15})
    up = part["n_up"] / part["n_stocks"] * 100
    colors = [GREEN if value >= 50 else RED for value in up]
    axes[0].bar(part["date"], up, color=colors, width=1.2, alpha=0.85)
    axes[0].axhline(50, color=GRAY, linewidth=0.7)
    _style(axes[0], "每天上涨家数占比：60 个交易日里只有 23 天上涨家数过半", "上涨占比（%）")
    axes[1].plot(part["date"], part["pct_above_ma20"], color=BLUE, linewidth=1.4, label="站上 20 日均线")
    axes[1].plot(part["date"], part["pct_above_ma60"], color=ORANGE, linewidth=1.4, label="站上 60 日均线")
    axes[1].legend(fontsize=8, frameon=False, ncol=2)
    _style(axes[1], "个股趋势指标：12 月 4 日仅约 1/4 个股站上 20 日均线", "占比（%）")
    _events(axes[0])
    _save(fig, out, "fig_breadth.png")


def sector_bar(evidence: dict, out: Path) -> None:
    sector = evidence["sectors"]
    part = pd.concat([sector.head(7), sector.tail(7)]).sort_values("period_return")
    fig, ax = plt.subplots(figsize=(9, 5.2))
    colors = [GREEN if value >= 0 else RED for value in part["period_return"]]
    ax.barh(part["l1_name"], part["period_return"] * 100, color=colors, alpha=0.85)
    for y, value in enumerate(part["period_return"] * 100):
        ax.text(value + (0.4 if value >= 0 else -0.4), y, f"{value:.1f}%",
                va="center", ha="left" if value >= 0 else "right", fontsize=7.5, color=INK)
    _style(ax, "申万一级行业：银行是唯一显著上涨的行业，有色/电力设备/电子领跌", "区间涨跌幅（%）")
    ax.set_xlim(min(part["period_return"].min() * 100 - 6, -5), max(part["period_return"].max() * 100 + 6, 5))
    _save(fig, out, "fig_sector.png")


def cap_buckets(evidence: dict, out: Path) -> None:
    buckets = evidence["damage"]["buckets"]
    fig, ax = plt.subplots(figsize=(7.5, 3.8))
    colors = [RED, "#c56a4f", "#a98b5f", "#5f8f86", GREEN]
    bars = ax.bar(buckets["bucket"], buckets["median_return"] * 100, color=colors, alpha=0.9)
    for bar, value in zip(bars, buckets["median_return"] * 100):
        ax.text(bar.get_x() + bar.get_width() / 2, value - 0.6, f"{value:.1f}%",
                ha="center", va="top", fontsize=8.5, color="white")
    _style(ax, "市值分组的中位数收益：小盘股跌幅最深，大盘股相对抗跌", "中位数收益（%）")
    _save(fig, out, "fig_cap_buckets.png")


def margin_chart(evidence: dict, out: Path) -> None:
    margin = D.load_margin()
    fig, ax = plt.subplots(figsize=(8.6, 4.0))
    part = margin[(margin["date"] >= pd.Timestamp("2026-06-01")) & (margin["date"] <= pd.Timestamp("2026-12-04"))]
    ax.plot(part["date"], part["rzye_tn"], color=RED, linewidth=1.6)
    ax.annotate(f"{part['rzye_tn'].iloc[-1]:.2f} 万亿", (part["date"].iloc[-1], part["rzye_tn"].iloc[-1]),
                fontsize=8, color=RED, ha="right", va="bottom")
    _style(ax, "两融余额：从 2.63 万亿降至 2.20 万亿（较峰值 -4,252 亿元）", "万亿元")
    _save(fig, out, "fig_margin.png")


def rates_chart(evidence: dict, out: Path) -> None:
    yields = D.load_us_yields()
    fig, ax = plt.subplots(figsize=(8.6, 4.0))
    part = yields[(yields["date"] >= pd.Timestamp("2026-06-01")) & (yields["date"] <= pd.Timestamp("2026-12-04"))]
    ax.plot(part["date"], part["y2"], color=ORANGE, linewidth=1.5, label="美国 2 年期")
    ax.plot(part["date"], part["y10"], color=BLUE, linewidth=1.5, label="美国 10 年期")
    ax.legend(fontsize=8, frameon=False, ncol=2)
    _style(ax, "外部利率：9 月加息后 2 年期 +42bp、10 年期 +23bp", "收益率（%）")
    _save(fig, out, "fig_rates.png")


def global_bar(evidence: dict, out: Path) -> None:
    table = evidence["global"].copy()
    table = table.sort_values("period_return")
    fig, ax = plt.subplots(figsize=(8.4, 3.8))
    colors = [RED if value < 0 else GREEN for value in table["period_return"]]
    bars = ax.barh(table["name"], table["period_return"] * 100, color=colors, alpha=0.85)
    for bar, value in zip(bars, table["period_return"] * 100):
        if value < 0:
            ax.text(value + 0.4, bar.get_y() + bar.get_height() / 2, f"{value:.1f}%",
                    va="center", ha="left", fontsize=8, color="white")
        else:
            ax.text(value + 0.3, bar.get_y() + bar.get_height() / 2, f"{value:.1f}%",
                    va="center", ha="left", fontsize=8, color=INK)
    ax.set_xlim(min(table["period_return"].min() * 100 - 1, -5), max(table["period_return"].max() * 100 + 2, 2))
    _style(ax, "同期全球市场：这是全球科技/高估值资产的同步回撤，韩国与港股跌幅更大", "区间涨跌幅（%）")
    _save(fig, out, "fig_global.png")


def pmi_chart(evidence: dict, out: Path) -> None:
    pmi = D.load_pmi()
    fig, ax = plt.subplots(figsize=(9, 3.8))
    ax.plot(pmi["month"], pmi["manufacturing"], color=GREEN, marker="o", markersize=3, label="制造业 PMI")
    ax.plot(pmi["month"], pmi["new_order"], color=BLUE, marker="o", markersize=3, label="新订单")
    ax.plot(pmi["month"], pmi["ppi_proxy"], color=ORANGE, marker="o", markersize=3, label="出厂价格（PPI 代理）")
    ax.axhline(50, color=GRAY, linewidth=0.7)
    ax.legend(fontsize=8, frameon=False, ncol=3)
    ax.set_xticks(range(0, len(pmi), 2))
    ax.set_xticklabels(pmi["month"].iloc[::2], rotation=0)
    _style(ax, "基本面并没有失速：PMI 在 49-50 附近，价格指数反而在走弱", "指数")
    _save(fig, out, "fig_pmi.png")


def sde_vol(evidence: dict, out: Path) -> None:
    rolling = evidence["sde"]["rolling"]
    fig, ax = plt.subplots(figsize=(10, 4.0))
    for name, color in (("上证综指", GREEN), ("创业板指", RED)):
        part = rolling[rolling["name"] == name]
        ax.plot(part["date"], part["sigma_ann"] * 100, color=color, linewidth=1.6, label=name)
    _style(ax, "20 日滚动年化波动率：11 月波动率显著抬升，且高波动聚集", "年化波动率（%）")
    ax.legend(fontsize=8, frameon=False, ncol=2)
    _events(ax, labels=False)
    _save(fig, out, "fig_sde_vol.png")


def sde_mu(evidence: dict, out: Path) -> None:
    rolling = evidence["sde"]["rolling"]
    fig, ax = plt.subplots(figsize=(10, 4.0))
    for name, color in (("上证综指", GREEN), ("创业板指", RED)):
        part = rolling[rolling["name"] == name]
        ax.plot(part["date"], part["mu_ann"] * 100, color=color, linewidth=1.4, label=name)
    ax.axhline(0, color=GRAY, linewidth=0.8)
    ax.set_ylim(-320, 220)
    _style(ax, "20 日滚动年化漂移：在 -300% 与 +150% 之间反复，短窗口的“趋势”极不稳定", "年化漂移（%）")
    ax.legend(fontsize=8, frameon=False, ncol=2)
    _save(fig, out, "fig_sde_mu.png")


def monte_carlo(evidence: dict, out: Path) -> None:
    sim = evidence["sde"]["simulation"]
    estimates = evidence["sde"]["estimates"].set_index("name")
    rng = np.random.default_rng(20261204)
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.8))
    for ax, name in zip(axes, ("上证综指", "创业板指")):
        info = sim[name]
        sigma = float(estimates.loc[name, "sigma_daily"])
        n = int(estimates.loc[name, "n_days"])
        paths = rng.normal(0.0, sigma, size=(20000, n)).cumsum(axis=1)
        terminal = np.exp(paths[:, -1]) - 1
        ax.hist(terminal * 100, bins=70, color=BLUE, alpha=0.75)
        observed = info["observed_return"] * 100
        ax.axvline(observed, color=RED, linewidth=1.6, linestyle="--",
                   label=f"实际 {observed:.1f}%")
        ax.axvline(0, color=GRAY, linewidth=0.7)
        ax.set_title(f"{name}：零漂移下的 60 日收益分布", fontsize=10, color=INK, loc="left")
        ax.set_xlabel("60 日收益（%）", fontsize=8, color=GRAY)
        ax.grid(axis="y", color=GRID, linewidth=0.7)
        ax.set_axisbelow(True)
        ax.legend(fontsize=7.5, frameon=False)
        ax.text(0.02, 0.95, f"P(≤实际) = {info['p_return_le_observed']:.1%}",
                transform=ax.transAxes, fontsize=8, color=INK, va="top")
    _save(fig, out, "fig_monte_carlo.png")


def stock_distribution(evidence: dict, out: Path) -> None:
    returns = evidence["damage"]["returns"]["ret"] * 100
    shown = returns[(returns >= -60) & (returns <= 40)]
    fig, ax = plt.subplots(figsize=(9, 3.8))
    ax.hist(shown, bins=60, color=BLUE, alpha=0.8)
    ax.axvline(0, color=GRAY, linewidth=0.8)
    ax.axvline(returns.median(), color=RED, linewidth=1.4, linestyle="--",
               label=f"中位数 {returns.median():.1f}%")
    ax.legend(fontsize=8, frameon=False)
    _style(ax, "5,541 只个股的三个月收益分布：中位数 -18.5%，近 45% 的股票跌幅超过 20%", "股票数量")
    ax.set_xlabel("区间收益（%）", fontsize=8, color=GRAY)
    _save(fig, out, "fig_stock_distribution.png")


def case_price(evidence: dict, out: Path) -> None:
    trade = evidence["case"]["trade"]
    price = D.load_case_stocks()
    stock = price[price["ts_code"] == trade["code"]].set_index("date")["close_adj"]
    fig, ax = plt.subplots(figsize=(10, 4.4))
    part = stock.loc[pd.Timestamp("2026-07-01"):pd.Timestamp("2026-12-04")]
    ax.plot(part.index, part.values, color=INK, linewidth=1.5)
    ax.scatter([trade["entry"]], [trade["entry_price"]], color=GREEN, zorder=5, s=45, label="买入")
    ax.scatter([trade["sell"]], [trade["sell_price"]], color=ORANGE, zorder=5, s=45, label="卖出（原操作）")
    ax.scatter([trade["peak_date"]], [trade["peak_price"]], color=RED, zorder=5, s=45, label="卖出后高点")
    ax.scatter([trade["exit_date"]], [trade["exit_price"]], color=BLUE, zorder=5, s=45, label="移动止损出场")
    ax.legend(fontsize=8, frameon=False, ncol=4, loc="upper left")
    _style(ax, "万科A：卖出后仍上涨 16.7%，随后回吐并跌破卖出价", "复权价")
    _save(fig, out, "fig_case_price.png")


def case_equity(evidence: dict, out: Path) -> None:
    curve = evidence["case"]["curve"]
    fig, ax = plt.subplots(figsize=(10, 4.2))
    for column, color, width in (("S0 原操作", GRAY, 1.4), ("S1 一直持有", RED, 1.4),
                                 ("S2 持有+8%移动止损", GREEN, 1.8), ("S3 换仓强势股", BLUE, 1.2),
                                 ("S4 分批止盈", ORANGE, 1.4)):
        ax.plot(curve["date"], (curve[column] - 1) * 100, color=color, linewidth=width, label=column)
    ax.axhline(0, color=GRAY, linewidth=0.7)
    ax.legend(fontsize=7.5, frameon=False, ncol=5, loc="upper left")
    _style(ax, "同一笔交易的五种处理：无条件持有最差，带规则地“继续持有”最好", "累计收益（%）")
    _save(fig, out, "fig_case_equity.png")


def build_all(evidence: dict, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    index_paths(evidence, out)
    drawdown(evidence, out)
    breadth_chart(evidence, out)
    sector_bar(evidence, out)
    cap_buckets(evidence, out)
    stock_distribution(evidence, out)
    margin_chart(evidence, out)
    rates_chart(evidence, out)
    global_bar(evidence, out)
    pmi_chart(evidence, out)
    sde_vol(evidence, out)
    sde_mu(evidence, out)
    monte_carlo(evidence, out)
    case_price(evidence, out)
    case_equity(evidence, out)
