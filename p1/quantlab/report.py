from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.font_manager import FontProperties
import numpy as np

FONT_PATHS = [
    Path("C:/Windows/Fonts/simhei.ttf"),
    Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
    Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"),
]
FONT_FILE = next((path for path in FONT_PATHS if path.exists()), None)
FONT = FontProperties(fname=str(FONT_FILE)) if FONT_FILE else None
GREEN, ORANGE, INK, MUTED = "#137f72", "#cf7839", "#183037", "#5a6c70"


def create_report(path: Path, result: dict, ledger, other, ic, groups, trades) -> Path:
    """Eight-page descriptive report generated from the exact exported run."""
    plt.rcParams.update({"font.family": FONT.get_name() if FONT else "DejaVu Sans", "axes.unicode_minus": False,
                         "font.size": 11, "axes.spines.top": False, "axes.spines.right": False})
    meta, quality, cfg = result["metadata"], result["quality"], result["config"]
    m, comp, diagnostic = result["metrics"], result["comparison"], result["diagnostics"]
    sample = meta["sample"]
    label = "模拟样例 · 非实证结论" if sample else "Tushare 真实快照 · 描述性研究"
    better = "当前周期" if m["total_return"] > comp["total_return"] else "对照周期"
    cost_gap = m["total_cost"] - comp["total_cost"]

    def page(title, number, subtitle=""):
        fig = plt.figure(figsize=(8.27, 11.69), facecolor="white")
        fig.text(.09, .946, "HENGLIANG   /   PROJECT 01", fontsize=10, color=GREEN, weight="bold")
        fig.text(.09, .895, title, fontsize=23, color=INK, fontproperties=FONT, weight="bold")
        if subtitle:
            fig.text(.09, .858, subtitle, fontsize=10, color=MUTED, fontproperties=FONT)
        fig.add_artist(plt.Line2D([.09, .91], [.835, .835], transform=fig.transFigure, color="#d9e2e2", lw=1))
        fig.text(.09, .045, label, fontsize=9, color=ORANGE, fontproperties=FONT)
        fig.text(.91, .045, f"{number} / 8", fontsize=9, ha="right", color=MUTED)
        return fig

    def lines(fig, chunks, start=.79, step=.047, size=11):
        for i, text in enumerate(chunks):
            fig.text(.09, start - i * step, text, fontproperties=FONT, fontsize=size, color=INK)

    with PdfPages(path) as pdf:
        fig = page("AI 辅助量化投研框架", 1, "研究问题 · 单因子选择与调仓频率对净值和成本的影响")
        lines(fig, ["研究范围：A 股固定股票池，日频；20 日动量、5 日反转、20 日低波动。",
                    f"本次设定：{cfg['factor']}；每 {cfg['rebalance']} 个交易日调仓；持仓 {cfg['top_n']} 只。",
                    f"样本：{quality['start']} 至 {quality['end']}；{quality['assets']} 只股票，{quality['dates']} 个交易日。",
                    f"数据源：{meta['source']}。", "先验假设：调仓越频繁，响应越快，但换手和成本可能更高。"], start=.77)
        fig.text(.09, .43, "研究设计", fontsize=16, color=GREEN, fontproperties=FONT)
        lines(fig, ["同一因子、资产池、价格与成本；只改变 5/20 日调仓周期。",
                    "收盘生成信号，下一交易日开盘执行；收盘估值，记录现金和持仓。",
                    "对照同时给出等权基准。仅比较描述性差异，不作显著性宣称。",
                    "数据流：Tushare/固定快照 → 清洗复权 → 因子/诊断 → 回测 → 图表/账本。",
                    "若为模拟数据，本报告只验证方法和系统流程，不可用于市场结论。"], start=.38)
        pdf.savefig(fig); plt.close(fig)

        fig = page("01  数据与质量", 2, "原始快照、清洗结果分离；保留固定参考日复权因子")
        lines(fig, [f"原始 {quality['raw_rows']:,} 行；有效 {quality['clean_rows']:,} 行；覆盖率 {quality['coverage']:.1%}。",
                    f"重复日期×资产键 {quality['duplicate_keys']}；非法或缺失行 {quality['invalid_rows']}。",
                    f"缺失资产日 {quality['missing_asset_dates']}；价格单位：{meta['price_unit']}。",
                    "清洗：时间/数值解析、非正价格和因子剔除、负成交量剔除。",
                    "复权：P_adj(t)=P_raw(t)×a(t)/a(参考日)；开盘、收盘一致。",
                    f"快照参考日：{meta.get('reference_date')}；不跨参考日拼接价格。",
                    "停牌/缺报价：不填零；持仓沿用上次估值且当天不可交易。"], start=.78)
        fig.text(.09, .37, "样本边界", fontsize=16, color=GREEN, fontproperties=FONT)
        lines(fig, ["固定手工股票池为 20 只代码，不能代表全市场。",
                    "不含历史成分变化、ST 与退市处置、涨跌停成交可行性过滤。",
                    "用当前仍上市股票回溯历史可能产生幸存者偏差。"], start=.32)
        pdf.savefig(fig); plt.close(fig)

        fig = page("02  因子卡片", 3, "统一约定：高分预期高收益；横截面 2.5%/97.5% 缩尾和 Z 分数")
        lines(fig, ["20 日动量：C(t)/C(t-20)-1；假设趋势持续；急剧反转时失效。",
                    "5 日反转：-(C(t)/C(t-5)-1)；假设短期过度反应修复。",
                    "20 日低波动：-std(过去 20 个日收益)；高波动领涨时失效。",
                    "每只资产先按日期排序，严格使用当前及历史收盘价。",
                    "窗口不足为缺失，不向前填充；截面不足 5 只不标准化。",
                    "统一长表字段：date、asset、factor、value。"], start=.78)
        fig.text(.09, .43, "研究与交易标签分离", fontsize=16, color=GREEN, fontproperties=FONT)
        lines(fig, ["IC 标签：从当日复权收盘至未来第 5 个观测日收盘。",
                    "交易：下一交易日开盘成交，不能用当日收盘价回填。",
                    "因子得分和收益标签会有重叠区间，仅作描述性统计。"], start=.38)
        pdf.savefig(fig); plt.close(fig)

        fig = page("03  因子诊断", 4, "逐日 IC / Rank IC；高低五分组的未来收益")
        lines(fig, [f"有效截面：{diagnostic['observations']}；IC 均值：{diagnostic['ic_mean']:.3f}；Rank IC 均值：{diagnostic['rank_ic_mean']:.3f}。",
                    "IC 为横截面 Pearson，Rank IC 为 Spearman；不解读为正确率。"], start=.79)
        ax = fig.add_axes([.11, .45, .78, .24])
        if not ic.empty:
            ax.plot(ic["date"], ic["ic"].rolling(20, min_periods=1).mean(), color=GREEN, label="IC 20日均值")
            ax.plot(ic["date"], ic["rank_ic"].rolling(20, min_periods=1).mean(), color=ORANGE, label="Rank IC 20日均值")
            ax.legend(prop=FONT, loc="upper right", frameon=False)
        ax.axhline(0, color="#aab7b9", linewidth=.8)
        ax.tick_params(axis="x", rotation=25)
        ax.set_ylabel("相关系数", fontproperties=FONT)
        grouped = groups.groupby("group")["return"].mean()
        ax2 = fig.add_axes([.13, .16, .72, .19])
        ax2.bar(grouped.index.astype(str), grouped.values, color=[MUTED] * max(0, len(grouped)-1) + [GREEN])
        ax2.set_ylabel("平均未来收益", fontproperties=FONT)
        pdf.savefig(fig); plt.close(fig)

        fig = page("04  回测结果", 5, "相同股票池与因子，仅调仓间隔不同")
        lines(fig, [f"区间收益 {m['total_return']:.2%}  /  年化收益 {m['annual_return']:.2%}  /  年化波动 {m['annual_volatility']:.2%}",
                    f"Sharpe (rf=0) {m['sharpe']:.2f}  /  最大回撤 {m['max_drawdown']:.2%}。"], start=.79)
        ax = fig.add_axes([.11, .34, .78, .34])
        ax.plot(ledger["date"], ledger["nav"] / ledger["nav"].iloc[0], color=GREEN, lw=2, label=f"{cfg['rebalance']}日调仓")
        ax.plot(other["date"], other["nav"] / other["nav"].iloc[0], color=ORANGE, lw=1.5, label="对照周期")
        ax.plot(ledger["date"], ledger["benchmark"], color=MUTED, ls="--", lw=1, label="等权基准")
        ax.legend(prop=FONT, frameon=False)
        ax.tick_params(axis="x", rotation=25)
        ax.set_ylabel("起始净值=1", fontproperties=FONT)
        lines(fig, ["日收益 = 当日收盘净值 / 昨日收盘净值 - 1。",
                    "年化收益按 252 个交易日；年化波动和 Sharpe 使用日收益。",
                    "等权基准为可观测资产当日收盘收益等权平均，未扣费用。"], start=.25, step=.04, size=10)
        pdf.savefig(fig); plt.close(fig)

        fig = page("05  风险与交易成本", 6, "买卖金额逐笔记账；仅对成交部分扣费")
        lines(fig, [f"买入费率 {cfg['buy_bps']:.0f} bp；卖出费率 {cfg['sell_bps']:.0f} bp。",
                    f"累计交易费用：{m['total_cost']:,.0f}；日均换手：{m['avg_daily_turnover']:.2%}。",
                    f"调仓日数：{m['trades']}；总成交笔数：{len(trades)}。",
                    "成本 = 买入成交额×买入费率 + 卖出成交额×卖出费率。"], start=.79)
        dd = 1 - ledger["nav"] / ledger["nav"].cummax()
        ax = fig.add_axes([.11, .36, .78, .25]); ax.fill_between(ledger["date"], dd, color=ORANGE, alpha=.7)
        ax.set_ylabel("回撤", fontproperties=FONT); ax.tick_params(axis="x", rotation=25)
        lines(fig, ["最大回撤：历史峰值至后续谷值的最大相对跌幅。",
                    "未模拟滑点、冲击、涨跌停及税费细分；成交可行性偏乐观。",
                    "复权单位是理论单位，不能直接当作真实股数交易执行。"], start=.27, step=.045, size=10)
        pdf.savefig(fig); plt.close(fig)

        fig = page("06  对照实验与解释", 7, "控制变量：仅改变每 5 日 / 每 20 日调仓")
        lines(fig, ["指标                         当前周期                对照周期",
                    f"区间收益                     {m['total_return']:>8.2%}                 {comp['total_return']:>8.2%}",
                    f"年化波动                     {m['annual_volatility']:>8.2%}                 {comp['annual_volatility']:>8.2%}",
                    f"最大回撤                     {m['max_drawdown']:>8.2%}                 {comp['max_drawdown']:>8.2%}",
                    f"日均换手                     {m['avg_daily_turnover']:>8.2%}                 {comp['avg_daily_turnover']:>8.2%}",
                    f"累计费用                     {m['total_cost']:>8,.0f}                 {comp['total_cost']:>8,.0f}"], start=.78, step=.058)
        fig.text(.09, .38, "结论边界", fontsize=16, color=GREEN, fontproperties=FONT)
        lines(fig, [f"本样本中{better}区间收益较高；当前与对照累计费用差 {cost_gap:,.0f} 元。",
                    "差异受持仓路径、行情与费用共同影响，不能全归因于费用。",
                    "平均 IC 接近零，截面排序证据弱；结果不能证明因子有稳定预测力。",
                    "仅改变调仓周期；未做样本外检验，亦未检验统计显著性。"], start=.32, step=.045, size=10)
        pdf.savefig(fig); plt.close(fig)

        fig = page("07  复现、局限与下一步", 8, "代码、快照、配置、质量报告和逐日账本构成复现链")
        lines(fig, ["1. pip install -r requirements.txt",
                    "2. 离线快照已含在 data/seed/，无需 token；python run.py study",
                    "3. 检查 output/summary.json、nav.csv、trades.csv 和本报告。",
                    "4. 要更新数据时配置私密 TUSHARE_TOKEN，再运行 python run.py sync。",
                    f"数据版本：{meta['data_version']}；下载时间：{meta.get('downloaded_at_utc', '模拟生成')}。",
                    "模块职责：data 获取/清洗；research 因子/回测；report 导出；app 交互。",
                    "尚未建模：历史动态股票池、ST/退市、停复牌可成交性、冲击与滑点。",
                    "下一步：引入历史资产池、公告时点、样本外与滚动验证。",
                    "重叠收益标签应使用稳健推断；严禁把描述性 IC 当显著性结论。"], start=.78, step=.061, size=10)
        if sample:
            fig.text(.09, .19, "本报告为模拟运行演示，真实实证需同步 Tushare 快照后重新生成。",
                     fontproperties=FONT, fontsize=13, color=ORANGE, weight="bold")
        pdf.savefig(fig); plt.close(fig)
    return path
