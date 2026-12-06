"""Build the Project 4 Chinese PDF report from the frozen evidence."""
from __future__ import annotations

import datetime as dt
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.image as mpimg
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.font_manager import FontProperties
from matplotlib.patches import Rectangle

ROOT = Path(__file__).resolve().parents[1]
FIGURES = ROOT / "output" / "figures"

FONT_PATHS = [Path("C:/Windows/Fonts/msyh.ttc"),
              Path("C:/Windows/Fonts/simhei.ttf"),
              Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc")]
FONT_FILE = next((path for path in FONT_PATHS if path.exists()), None)
FONT = FontProperties(fname=str(FONT_FILE)) if FONT_FILE else None
if FONT_FILE:
    plt.rcParams["font.family"] = FONT.get_name()
plt.rcParams["axes.unicode_minus"] = False

PAGE_W, PAGE_H = 8.27, 11.69
MARGIN = 0.075
TEXT_W = 0.85
INK, GREEN, ORANGE, RED, BLUE, GRAY = "#183037", "#137f72", "#cf7839", "#b5483b", "#3f6f9f", "#6b7c80"
LIGHT = "#eef4f2"
TOTAL_PAGES = 17

REFERENCES = [
    ("tushare", "Tushare Pro 行情与资金数据（index_daily / daily / daily_basic / margin / moneyflow_hsgt / fund_share / index_member_all），2026-12-04 取数。https://tushare.pro"),
    ("pmi", "国家统计局：《Purchasing Managers’ Index for November 2026》，2026-12-01 09:30。https://www.stats.gov.cn/english/PressRelease/202612/t20261201_1965979.html"),
    ("sse1204", "上海证券交易所：《沪市市场运行情况例行发布（2026年11月30日至12月4日）》，2026-12-04 18:51。https://fund.eastmoney.com/a/202612043947817150.html"),
    ("sse1127", "上海证券交易所：《沪市市场运行情况例行发布（2026年11月23日至27日）》，2026-11-27 18:26。https://finance.sina.com.cn/roll/2026-11-27/doc-inkaeneh5557027.shtml"),
    ("fed", "新华财经：《美联储三年多来首次加息25个基点，A股如何走？》，2026-09-17 02:00。https://m.cnfin.com/wx/share?url=//m.cnfin.com/yw-lb//zixun/20260917/4470987_1.html"),
    ("nvidia", "上海证券报·中国证券网：《英伟达公告：黄仁勋辞任总裁、CEO及董事》，2026-11-12 22:00。https://m.cnstock.com/commonDetail/827963"),
    ("hsbc", "财联社：《汇丰将英伟达评级下调至持有，目标价从365美元砍至170美元》，2026-11-16 12:12。https://www.chinastarmarket.cn/detail/2535131"),
    ("cpi", "福汇市场观点：《CPI超预期，沃勒称12月或需考虑50基点……》，2026-11-11。https://www.fh-chn.com/tc/insights/cpi-beat-waller-50bp-hint-gold/"),
    ("korea", "金融界：《日韩股市重挫！韩国KOSPI指数跌超5%》，2026-11-25 08:17。https://stock.jrj.com.cn/2026/11/25081759258536.shtml"),
    ("liquidity", "新浪财经：《流动性冲击：理财遭遇大量赎回，股债相互加强》，2026-11-17。https://finance.sina.com.cn/stock/s/2026-11-17/doc-iniyyvsr7779869.shtml"),
    ("statecouncil", "新华社/中国政府网：《国务院常务会议研究持续深化资本市场投融资综合改革工作》，2026-11-27 20:15。http://www.gov.cn/zhengce/202611/content_7087485.htm"),
    ("xinhua", "新华财经：《首提“国家队”稳市 国务院常务会议释放多重信号》，2026-11-27 17:05。https://big5.icbc.com.cn/page/1302298105450799104.html"),
    ("huachuang", "华创证券：《策略周聚焦：资金面的政策底确立》，2026-11-29。https://wzq.tenpay.com/mm/news?id=SN20261129212355a4bf0425&zxtype=1&stat_data=Opy97p00sm001"),
    ("dongwu", "东吴证券：《A股11月复盘与12月展望：政策托底下的科技修复与风格分化》，2026-12-05。https://data.eastmoney.com/report/zw_strategy.jshtml"),
    ("margin", "界面新闻：《两融余额创年内新低、科技股杠杆退潮》，2026-10-13。https://finance.eastmoney.com/a/202610133894274431.html"),
    ("eeo", "经济观察报：《超5000只个股下跌 A股险守3700点》，2026-10-15。https://jg-mvvm.eeo.com.cn/-article/info"),
    ("catl", "巨丰投顾/金融界：《“宁王”暴跌、权重集体走弱，A股压力究竟来自哪里？》，2026-10-21。https://school.jfinfo.com/news/4080296"),
    ("nbd", "每日经济新闻：《“关键点位”失守！A股再度超预期下跌，如何理解？》，2026-10-22。https://baijiahao.baidu.com/s?id=1879733872936301704"),
    ("oct27", "今日头条/广发证券：《A股又跳水！超4900只个股下跌》，2026-10-27。https://www.toutiao.com/article/7701302941311631910/"),
    ("etfoct", "新华财经：《不惧融资余额持续下降 资金10月借道ETF入市热情高涨》，2026-10-27。https://www.cnfin.com/gs-lb/detail/20261027/4486917_1.html"),
    ("cfi", "中财网：《放量破位，3900点关口失守》，2026-09-11。https://future.cfi.cn/p20260911000717.html"),
    ("stockstar", "证券之星/和讯信息：《全球加息周期对A股的影响》，2026-09-18。https://4g.stockstar.com/detail/IG2026091800011725"),
    ("cnus", "证券之星/中国基金报：《中外资机构：中美关系回暖 市场风险偏好或渐进修复》，2026-10-05。https://wap.stockstar.com/detail/IG2026100500000041"),
    ("huaxin", "人民财讯/网易财经：《华鑫证券研究所所长谭倩：稳市组合加码，A股修复行情启动》，2026-12-01。https://www.163.com/dy/article/LD352KLL053469RG.html"),
    ("netease", "网易财经：《超5200只个股下跌！创业板指已接近“腰斩”》，2026-11-20。https://www.163.com/dy/article/LC6TRF6D0512D03F.html"),
]
REF = {key: index + 1 for index, (key, _) in enumerate(REFERENCES)}


def _wrap(text: str, width: float = 50) -> list[str]:
    lines = []
    for paragraph in str(text).split("\n"):
        if not paragraph:
            lines.append("")
            continue
        current, used = "", 0.0
        for char in paragraph:
            width_char = 1.0 if ord(char) > 127 else 0.55
            if used + width_char > width:
                lines.append(current)
                current, used = char, width_char
            else:
                current += char
                used += width_char
        lines.append(current)
    return lines


class Report:
    def __init__(self, evidence: dict, path: Path):
        self.e = evidence
        self.s = evidence["summary"]
        self.pdf = PdfPages(str(path))
        self.page = 0

    # -- chrome ------------------------------------------------------------
    def header(self, fig, section: str, title: str) -> None:
        fig.add_artist(Rectangle((MARGIN, 0.947), TEXT_W, 0.0022, transform=fig.transFigure,
                                 color=GREEN, linewidth=0))
        fig.text(MARGIN, 0.958, section.upper(), fontsize=8.2, color=ORANGE,
                 fontproperties=FONT, fontweight="bold")
        fig.text(MARGIN, 0.906, title, fontsize=19, color=INK, fontproperties=FONT)

    def footer(self, fig) -> None:
        fig.text(MARGIN, 0.035, "CF2026 · Project 4 · 我怎样理解股市", fontsize=7.6, color=GRAY,
                 fontproperties=FONT)
        fig.text(MARGIN + TEXT_W, 0.035, f"{self.page} / {TOTAL_PAGES}", fontsize=7.6, color=GRAY,
                 fontproperties=FONT, ha="right")

    def page_start(self, section: str, title: str, number: bool = True):
        self.page += 1
        fig = plt.figure(figsize=(PAGE_W, PAGE_H))
        fig.patch.set_facecolor("white")
        self.header(fig, section, title)
        self.footer(fig)
        return fig

    def finish(self, fig) -> None:
        self.pdf.savefig(fig)
        plt.close(fig)

    # -- content -----------------------------------------------------------
    def para(self, fig, text: str, y: float, size: float = 9.6, leading: float = 0.0215,
             color: str = INK, width: float = 50, indent: float = 0.0) -> float:
        for line in _wrap(text, width):
            if line:
                fig.text(MARGIN + indent, y, line, fontsize=size, color=color, fontproperties=FONT,
                         va="top")
            y -= leading
        return y

    def bullets(self, fig, items: list[str], y: float, size: float = 9.4, leading: float = 0.0205,
                color: str = INK, width: float = 48) -> float:
        for item in items:
            lines = _wrap("• " + item, width)
            for index, line in enumerate(lines):
                fig.text(MARGIN + (0.0 if index == 0 else 0.014), y, line, fontsize=size,
                         color=color, fontproperties=FONT, va="top")
                y -= leading
            y -= 0.002
        return y

    def note(self, fig, text: str, y: float, size: float = 8.2) -> float:
        return self.para(fig, text, y, size=size, leading=0.0175, color=GRAY, width=58)

    def kpi(self, fig, items: list[tuple[str, str, str]], y_top: float, height: float = 0.085) -> float:
        count = len(items)
        gap = 0.012
        width = (TEXT_W - gap * (count - 1)) / count
        for index, (label, value, note) in enumerate(items):
            x = MARGIN + index * (width + gap)
            fig.add_artist(Rectangle((x, y_top - height), width, height, transform=fig.transFigure,
                                     facecolor=LIGHT, edgecolor="none"))
            fig.text(x + 0.012, y_top - 0.012, label, fontsize=7.4, color=GRAY, fontproperties=FONT)
            fig.text(x + 0.012, y_top - 0.040, value, fontsize=15, color=INK, fontproperties=FONT,
                     fontweight="bold")
            fig.text(x + 0.012, y_top - 0.069, note, fontsize=6.8, color=GRAY, fontproperties=FONT)
        return y_top - height - 0.025

    def image(self, fig, name: str, y_top: float, width: float = TEXT_W,
              x: float = MARGIN) -> float:
        path = FIGURES / name
        image = mpimg.imread(path)
        height = width * image.shape[0] / image.shape[1] * PAGE_W / PAGE_H
        axes = fig.add_axes([x, y_top - height, width, height])
        axes.imshow(image)
        axes.axis("off")
        return y_top - height - 0.012

    def table(self, fig, frame: pd.DataFrame, columns: list[str], headers: list[str],
              y_top: float, widths: list[float] | None = None, fontsize: float = 7.3,
              row_height: float = 0.026, align: str = "center", highlight: int | None = None) -> float:
        rows = len(frame) + 1
        height = row_height * rows
        ax = fig.add_axes([MARGIN, y_top - height, TEXT_W, height])
        ax.axis("off")
        data = [[str(value) for value in row] for row in frame[columns].itertuples(index=False)]
        table = ax.table(cellText=data, colLabels=headers, cellLoc=align, loc="center")
        table.auto_set_font_size(False)
        table.set_fontsize(fontsize)
        if widths is None:
            widths = [1.0 / len(columns)] * len(columns)
        for (row, column), cell in table.get_celld().items():
            cell.set_width(widths[column])
            cell.set_edgecolor("#d6e2df")
            cell.set_linewidth(0.5)
            cell.get_text().set_fontproperties(FONT)
            if row == 0:
                cell.set_facecolor("#e6f0ed")
                cell.get_text().set_color(INK)
                cell.get_text().set_fontweight("bold")
            else:
                cell.set_facecolor("white" if row % 2 else "#f7faf9")
                cell.get_text().set_color(INK)
                if highlight is not None and row == highlight:
                    cell.set_facecolor("#fdf1e7")
        return y_top - height - 0.02

    # -- pages -------------------------------------------------------------
    def cover(self) -> None:
        self.page += 1
        fig = plt.figure(figsize=(PAGE_W, PAGE_H))
        fig.patch.set_facecolor("white")
        fig.add_artist(Rectangle((0, 0.60), 1, 0.40, transform=fig.transFigure,
                                 facecolor="#123b3a", linewidth=0))
        fig.text(MARGIN, 0.905, "CF2026  ·  PROJECT 04", fontsize=10, color="#d9b26a",
                 fontproperties=FONT, fontweight="bold")
        fig.text(MARGIN, 0.815, "我怎样理解股市", fontsize=36, color="white", fontproperties=FONT,
                 fontweight="bold")
        fig.text(MARGIN, 0.745, "从一次三个月的下跌，到一套可执行的交易规则", fontsize=13,
                 color="#d7e5df", fontproperties=FONT)
        fig.text(MARGIN, 0.665, "2026 年 9 月 4 日 — 12 月 4 日  ·  上证综指 -7.9%  ·  创业板指 -28.4%",
                 fontsize=9.6, color="#b9cfc7", fontproperties=FONT)

        cards = [
            ("Q1", "理解一个股市现象", "为什么近三个月 A 股整体下跌？"),
            ("Q2", "从专业角度出发", "收益与波动率：用 SDE 判断“趋势”是否真实"),
            ("Q3", "从模拟交易出发", "一次“卖早”的复盘：条件单与机会成本"),
        ]
        y = 0.48
        for number, headline, sub in cards:
            fig.add_artist(Rectangle((MARGIN, y - 0.085), TEXT_W, 0.075, transform=fig.transFigure,
                                     facecolor=LIGHT, edgecolor="none"))
            fig.text(MARGIN + 0.012, y - 0.022, number, fontsize=9, color=ORANGE,
                     fontproperties=FONT, fontweight="bold")
            fig.text(MARGIN + 0.055, y - 0.024, headline, fontsize=12, color=INK, fontproperties=FONT)
            fig.text(MARGIN + 0.055, y - 0.058, sub, fontsize=8.8, color=GRAY, fontproperties=FONT)
            y -= 0.105

        fig.text(MARGIN, 0.115, "数据：Tushare Pro（截至 2026-12-04）  ·  公开材料 28 份  ·  代码与复现：p4/",
                 fontsize=8.2, color=GRAY, fontproperties=FONT)
        fig.text(MARGIN, 0.085, "本报告仅供课程研究，不构成投资建议。", fontsize=8.2, color=GRAY,
                 fontproperties=FONT)
        self.finish(fig)

    def summary_page(self) -> None:
        fig = self.page_start("Executive summary", "三句话的回答")
        y = 0.868
        y = self.para(fig, "这篇文章回答三个问题：为什么 A 股在 2026 年 9—12 月整体下跌？从收益与波动率的角度，"
                           "怎样判断这种下跌是不是“趋势”？以及一次“卖早”的模拟交易，应该怎样改进、取舍是什么。",
                      y, size=10.0, leading=0.022)
        y -= 0.006
        blocks = [
            ("Q1  ｜  估值重置，不是增长崩塌",
             "2026-09-04 至 12-04，上证综指 -7.9%、沪深300 -11.9%、创业板指 -28.4%；个股中位数 -18.5%，88.2% 下跌，"
             "44.9% 跌幅超过 20%。但这不是一条直线：9 月 -2.2%、10 月 -6.3%、11 月 +2.1%、12 月初 -1.5%（上证）。"
             "核心原因是全球加息周期抬升贴现率、两融与赎回的去杠杆负反馈、以及高估值成长/周期股的拥挤交易解除；"
             "PMI 49.4% 表明国内增长并未失速。"),
            ("Q2  ｜  漂移不可识别，波动才是可识别的",
             "把指数对数收益写成 dX = μdt + σdW，三个月样本给出的年化漂移是 -35%（上证）到 -143%（创业板），"
             "但 t 值只有 -1.10 / -1.48，95% 置信区间宽到无法排除零漂移；在 μ=0 的模拟中，出现当前跌幅的概率为 14% / 7%。"
             "真正显著的是波动率抬升与回撤。结论：不要把三个月下跌外推为长期趋势，应该用波动率、杠杆与资金流的状态来做风险管理。"),
            ("Q3  ｜  把“继续持有”变成一条规则",
             "万科A：08-24 买入、09-21 卖出 +19.7%，卖出后又涨 16.7% 到 09-30，随后从高点最多回撤 35.9%。原操作 +19.4%；一直持有 -6.1%"
             "（最大回撤 -35.9%）；持有 + 8% 移动止损 +23.3%；卖出 1/3 + 持有 2/3 +22.0%；换仓强势股 +8.3%。"
             "改进不是“永远不卖”，而是给模拟平台增加条件单与持仓机会成本面板：短期收益更高，但资金被占用、回撤与机会成本上升；"
             "规则化可以保留大部分上行，同时把取舍变成可执行的决策。"),
        ]
        for headline, body in blocks:
            fig.text(MARGIN, y, headline, fontsize=11.2, color=GREEN, fontproperties=FONT,
                     fontweight="bold")
            y -= 0.026
            y = self.para(fig, body, y, size=9.2, leading=0.0205)
            y -= 0.012
        y = self.para(fig, "一句话：下跌是“折现率冲击 × 杠杆负反馈 × 拥挤交易”的估值重置；理解它需要区分漂移与波动；"
                           "交易改进需要把取舍变成规则。", y - 0.004, size=9.8, color=INK)
        y = self.kpi(fig, [
            ("上证 3 个月", "-7.9%", "创业板 -28.4%"),
            ("个股中位数", "-18.5%", "88.2% 下跌"),
            ("漂移 t 值", "-1.10", "不显著"),
            ("Q3 最优规则", "+23.3%", "8% 移动止损"),
        ], y - 0.03, height=0.075)
        self.finish(fig)

    def q1_phenomenon(self) -> None:
        fig = self.page_start("Question 1 · 现象", "三个月的三段式下跌，而不是一条直线")
        y = self.image(fig, "fig_index_paths.png", 0.862)
        y -= 0.002
        indices = self.s["q1"]["indices"]
        order = ["上证综指", "沪深300", "创业板指", "科创50", "中证1000", "北证50"]
        rows = []
        for name in order:
            row = next(item for item in indices if item["name"] == name)
            rows.append([name, f"{row['period_return']*100:.1f}%", f"{row['sep']*100:.1f}%",
                         f"{row['oct']*100:.1f}%", f"{row['nov']*100:.1f}%",
                         f"{row['dec']*100:.1f}%", f"{row['drawdown_from_peak']*100:.1f}%"])
        frame = pd.DataFrame(rows, columns=["指数", "9/4-12/4", "9月", "10月", "11月", "12月初", "较峰值"])
        y = self.table(fig, frame, list(frame.columns), list(frame.columns), y,
                       widths=[0.18, 0.13, 0.11, 0.11, 0.11, 0.11, 0.12], fontsize=7.6,
                       row_height=0.0235)
        y -= 0.004
        y = self.para(fig, "下跌不是均匀发生的。9 月是加息后的温和走弱，10 月是真正的杀跌（创业板 -23.0%、科创50 -24.1%、"
                           "中证1000 -15.6%），11 月在政策预期下反弹（科创50 +22.5%），12 月 1—4 日又回落。"
                           "把三个月加总看，指数跌幅从 -3.5%（上证50）到 -28.4%（创业板）不等——同样是“A 股下跌”，"
                           "不同指数给出的市场印象完全不同。", y, size=9.4)
        y -= 0.004
        y = self.para(fig, f"最反直觉的一天是 12 月 4 日：上证只跌 1.24%，但全市场中位数 -4.33%，5,096/5,578 只股票下跌，"
                           f"仅 460 只上涨；微盘股、低价股、绩差股是拋售主力。指数被银行和权重股“护”住了，"
                           f"个股端却是一次急跌。这也是后面“指数与个股背离”的起点。", y, size=9.4)
        self.finish(fig)

    def q1_damage(self) -> None:
        fig = self.page_start("Question 1 · 证据", "指数跌 8%，个股跌 18%：一场被指数掩盖的普跌")
        y = self.image(fig, "fig_stock_distribution.png", 0.862, width=TEXT_W)
        damage = self.s["q1"]["damage"]
        breadth = self.s["q1"]["breadth"]
        y -= 0.002
        y = self.kpi(fig, [
            ("个股中位数", f"{damage['median_return']*100:.1f}%", "5,541 只匹配个股"),
            ("下跌占比", f"{damage['down_share']*100:.1f}%", "88.2% 的股票下跌"),
            ("跌幅 >20%", f"{damage['below_minus20']*100:.1f}%", "近一半股票"),
            ("上涨天数", f"{breadth['up_days']}/{breadth['n_days']}", "上涨家数过半的交易日"),
        ], y, height=0.075)
        y = self.para(fig, "市值加权收益 -11.6%，中位数 -18.5%，等权平均 -16.6%：权重股（银行、食品饮料、家电）把指数拉住了，"
                           "但大多数股票跌得更深。市值分组的中位数从最小盘的 -21.3% 改善到最大盘的 -15.0%——"
                           "小盘股是重灾区。分位数显示：跌幅最大的 5% 股票跌了 38.4%，而涨幅最大的 5% 也只有 +11.0%。", y, size=9.2)
        y -= 0.004
        y -= 0.004
        y = self.para(fig, "这解释了“为什么体感比指数差得多”：指数的权重结构把下跌集中在了中小盘与高估值成长，"
                           "而银行、红利、部分消费龙头在 10—11 月甚至上涨（银行 +4.8%）。用指数描述市场，"
                           "会系统性地低估普通投资者的痛感。", y, size=9.2)
        y -= 0.006
        y = self.para(fig, "如果只看指数，你会以为这是一次温和调整；如果看个股，这是一次接近熊市的普跌。"
                           "这也是为什么“指数都涨了/跌得不多”不能直接等同于“市场很好/不差”。", y, size=9.2, color=GRAY)
        self.finish(fig)

    def q1_breadth(self) -> None:
        fig = self.page_start("Question 1 · 证据", "宽度：60 天里只有 23 天上涨家数过半")
        y = self.image(fig, "fig_breadth.png", 0.862, width=TEXT_W)
        breadth = self.s["q1"]["breadth"]
        y -= 0.002
        y = self.kpi(fig, [
            ("上涨家数过半", f"{breadth['up_days']}/{breadth['n_days']}", "只有 23 天"),
            ("平均上涨占比", f"{breadth['avg_up_ratio']:.1f}%", "不到一半"),
            ("最差一天", f"{breadth['worst']['median_pct']:.1f}%", f"{breadth['worst']['date']} 中位数"),
            ("12/04 站上 MA20", f"{breadth['latest']['pct_above_ma20']:.1f}%", "仅约 1/4 个股"),
        ], y, height=0.075)
        y = self.para(fig, "左图是每天的上涨家数占比：60 个交易日只有 23 天上涨家数过半，平均上涨占比 42.6%。"
                           "最差的 11 月 20 日中位数 -5.08%、5,236 只下跌、81 只跌停；12 月 4 日仍有 5,096 只下跌。"
                           "右图是个股趋势：12 月 4 日只有 25.1% 的股票站上 20 日均线，13.7% 站上 60 日均线。", y, size=9.1)
        y -= 0.004
        y = self.para(fig, "更值得记住的是 11 月 23—27 日那一周：上证 +2.06%、科创50 +9.35%，但周内每天都在剧烈翻转——"
                           "11 月 23 日中位数 +2.41%，11 月 25 日中位数 -3.77%，11 月 27 日又 +6.91%。"
                           "指数一周是涨的，过程却不是“普涨”，而是政策预期下的急跌急涨。"
                           "周度指数收益不能代表大多数股票的体验，宽度与波动才是。", y, size=9.1)
        self.finish(fig)

    def q1_structure(self) -> None:
        fig = self.page_start("Question 1 · 证据", "结构：银行是唯一上涨的行业，小盘股跌得最深")
        y = self.image(fig, "fig_sector.png", 0.862, width=TEXT_W)
        y = self.image(fig, "fig_cap_buckets.png", y - 0.002, width=0.55, x=MARGIN + 0.15)
        y = self.para(fig, "行业层面是一次彻底的高低切换：银行 +4.8%，是 31 个申万一级行业中唯一显著上涨的；食品饮料 -4.9%、"
                           "传媒 -5.6%、家电 -7.8%、交运 -8.7%、计算机 -9.7%；跌幅最大的是有色金属 -27.0%、环保 -20.6%、"
                           "电力设备 -20.4%、石油石化 -19.1%、钢铁 -18.6%、房地产 -18.5%、电子 -18.2%。", y, size=9.1)
        y -= 0.004
        y = self.para(fig, "市值分组的排序也很清楚：最小盘 -21.3%、Q2 -18.0%、Q3 -18.2%、Q4 -17.4%、最大盘 -15.0%。"
                           "再结合 12 月 4 日微盘股、低价股、绩差股领跌，可以看到这轮下跌的“震中”是高估值、高杠杆、"
                           "低流动性的小盘与成长，而不是全部资产。银行/红利是避风港，也是指数跌幅被掩盖的原因。", y, size=9.1)
        self.finish(fig)

    def q1_external(self) -> None:
        fig = self.page_start("Question 1 · 证据", "外部：全球加息与 AI 链冲击的同步回撤")
        y = self.image(fig, "fig_global.png", 0.862, width=0.80, x=MARGIN + 0.06)
        rates = self.s["q1"]["flows"]["rates"]
        y = self.image(fig, "fig_rates.png", y - 0.002, width=0.70, x=MARGIN + 0.11)
        y -= 0.002
        y = self.para(fig, f"9 月 17 日美联储加息 25bp 至 3.75%—4.00%，是三年多来首次加息，并暗示年内还有一次。"
                           f"随后美国 2 年期收益率从 {rates['us2_start']:.2f}% 升到 {rates['us2_end']:.2f}%（+42bp），"
                           f"10 年期从 {rates['us10_start']:.2f}% 升到 {rates['us10_end']:.2f}%（+23bp）。"
                           f"11 月 11 日美国 CPI 超预期、11 月 12 日英伟达宣布黄仁勋辞任 CEO、11 月 16 日汇丰把英伟达目标价"
                           f"从 365 美元砍到 170 美元，11 月 25 日韩国 KOSPI 盘初跌近 5%、交易所启动 Sidecar，"
                           f"费城半导体指数前夜 -7.88%。这是一次全球科技/高估值资产的同步回撤。", y, size=9.1)
        y -= 0.002
        y = self.bullets(fig, [
            f"同期韩国综合指数 -21.6%、恒生指数 -13.2%、纳斯达克 -8.8%、日经225 -7.8%、标普500 -5.5%；A 股与韩国、港股的相关性分别为 0.59、0.50（日收益）。",
            "但外部冲击不能解释全部：A 股 9—10 月已经先跌，11 月又在国内政策下反弹；出口链、银行、红利在下跌中逆势上涨，说明这是一次“高估值/高杠杆资产”的调整，而不是所有资产的无差别抛售。",
            "外部冲击的传导渠道是贴现率与风险偏好，而不是人民币汇率：期间 USDCNH 从 6.707 降至 6.662（人民币小幅升值），国内 1 年期 SHIBOR 从 1.48% 降至 1.43%。",
        ], y, size=9.1)
        self.finish(fig)

    def q1_internal(self) -> None:
        fig = self.page_start("Question 1 · 证据", "内部：杠杆与赎回的负反馈，叠加一个没有失速的基本面")
        y = self.image(fig, "fig_margin.png", 0.862, width=0.78, x=MARGIN + 0.07)
        y = self.image(fig, "fig_pmi.png", y - 0.002, width=0.68, x=MARGIN + 0.12)
        margin = self.s["q1"]["flows"]["margin"]
        y = self.para(fig, f"两融余额从 9 月 22 日的峰值 {margin['peak_tn']:.2f} 万亿降到 11 月 26 日的 {margin['trough_tn']:.2f} 万亿，"
                           f"12 月 4 日回到 {margin['end_tn']:.2f} 万亿；区间净减少 {abs(margin['change_yi']):,.0f} 亿元，"
                           f"较峰值减少 {abs(margin['from_peak_yi']):,.0f} 亿元。10 月两融交易额占 A 股成交比重从 8.78% 降到 7.91%，"
                           f"11 月 25 日单日融资余额再减约 200 亿元。与此同时，固收+与理财赎回、债市调整与权益下跌相互强化，"
                           f"形成“净值下跌—赎回—被动卖出—再下跌”的负反馈。", y, size=9.1)
        y -= 0.002
        y = self.bullets(fig, [
            "被动资金在承接：10 月以来宽基 ETF 累计净流入约 8,297 亿元（华创证券）[13]；本报告跟踪的 6 只宽基 ETF 份额增长 93%—405%。这解释了为什么 11 月 27 日之后指数能快速反弹。",
            "基本面没有失速：11 月制造业 PMI 49.4%（环比 +0.1），生产 50.5、新订单 49.4、就业 48.3；非制造业 49.7%。但购进价格 49.5（10 月 56.8）、出厂价格 46.3（10 月 51.7）显示价格仍在收缩。",
            "局部盈利压力真实存在：宁德时代三季报“增收不增利”，10 月 21 日盘中跌超 10%，较 5 月高点回落超 50%，拖累创业板权重。",
        ], y, size=9.1)
        y -= 0.002
        y = self.para(fig, "所以“内部”这一侧的关键词不是“银行间流动性紧张”，而是“风险资产内部的杠杆与赎回负反馈”："
                           "SHIBOR 1 年期反而下行 5bp，人民币小幅升值，北向资金按该口径累计净流入约 1,494 亿元。"
                           "真正紧的是两融、固收+和微观交易结构。", y, size=9.1)
        self.finish(fig)

    def q1_judgement(self) -> None:
        fig = self.page_start("Question 1 · 解释与判断", "四种解释的证据对照：估值重置，而不是增长崩塌")
        blocks = [
            ("H1  全球利率冲击  →  主因之一",
             "支持：9/17 美联储加息；美国 2Y +42bp、10Y +23bp；KOSPI -21.6%、HSI -13.2%、Nasdaq -8.8%；高估值成长跌幅最大。",
             "反例：A 股 9—10 月已先跌；银行/红利 +4.8%；与纳指日相关仅 0.37。判断：抬升贴现率的主因之一，但不是全部。"),
            ("H2  内部去杠杆 / 赎回  →  放大器",
             "支持：两融较峰值 -4,252 亿；固收+赎回；成交缩量；小盘/微盘跌幅最深。",
             "反例：SHIBOR 下行 5bp；北向净流入；ETF 份额大增。判断：把估值冲击变成流动性负反馈的放大器。"),
            ("H3  基本面 / 盈利  →  局部、次要",
             "支持：宁德时代增收不增利；PPI 代理 46.3；PMI 49.4 < 50。",
             "反例：PMI 仅小幅走弱；非制造业 49.7；政策后快速反弹。判断：不是增长崩塌，分子只是局部拖累。"),
            ("H4  政策与结构切换  →  决定反弹形态",
             "支持：11/27 国常会；11/30 上证 +1.89%；11 月科创50 +22.5%。",
             "反例：12/04 微盘股再跌；反弹窄、脆弱。判断：改变反弹的形态，不改变估值约束。"),
        ]
        y = 0.862
        for headline, support, verdict in blocks:
            fig.text(MARGIN, y, headline, fontsize=9.8, color=GREEN, fontproperties=FONT, fontweight="bold")
            y -= 0.023
            y = self.para(fig, support, y, size=8.8, leading=0.0195, indent=0.012)
            y = self.para(fig, verdict, y, size=8.8, leading=0.0195, indent=0.012, color=GRAY)
            y -= 0.014
        y = self.para(fig, "把四类证据放在一起，我的判断是：这是一次估值重置，不是增长崩塌。起点是全球加息周期（9 月）与拥挤的"
                           "AI/成长交易；10 月的两融去杠杆、赎回与宁德时代业绩杀把回撤放大；11 月的美国 CPI、英伟达、日韩科技股"
                           "冲击触发最后一轮急跌；11 月 27 日国常会与汇金类“平准基金”预期带来 V 型反弹，但 12 月 4 日微盘股急跌"
                           "说明反弹是窄的、脆弱的。", y + 0.004, size=9.1)
        y -= 0.004
        y = self.para(fig, "“为什么跌”的答案不是一个利空，而是分母（贴现率/风险溢价）上升 + 杠杆负反馈 + 拥挤交易解除；"
                           "分子（盈利）只是局部拖累。用指数讲，跌幅被银行和权重掩盖；用个股讲，88% 的股票下跌、近一半跌超 20%；"
                           "用结构讲，银行 +4.8% 与有色 -27.0% 并存，是一次高低切换，而不是全面崩塌。", y, size=9.1)
        y -= 0.004
        y = self.para(fig, "什么会改变我的判断：12 月 PMI/PPI 继续下滑、盈利下修扩散、ETF 转为净流出、两融跌破 1.8 万亿、"
                           "美债 10Y 再上破 5.3%——那将从“估值重置”转为“基本面下行”；反之，若 ETF 持续流入、两融企稳、"
                           "美债回落、PMI 回到 50 以上，修复可以延续。", y, size=9.1, color=GREEN)
        self.finish(fig)

    def q2_method(self) -> None:
        fig = self.page_start("Question 2 · 专业视角", "收益与波动率：把三个月收益拆成“漂移 + 扩散”")
        y = 0.862
        y = self.para(fig, "课程里“收益与波动率”的知识点，让我不再把“跌了三个月”直接当成“下跌趋势”。"
                           "把指数对数价格写成随机微分方程：", y, size=9.6)
        fig.text(MARGIN + 0.08, y - 0.004, "dX = μ dt + σ dW ,   X = ln S", fontsize=13,
                 color=GREEN, fontproperties=FONT)
        y -= 0.038
        y = self.para(fig, "其中 μ 是漂移（趋势），σ 是波动率（扩散），W 是布朗运动。用日对数收益 r 估计：μ ≈ 均值(r)，"
                           "σ ≈ 标准差(r)，SE(μ) = σ/√n，t = μ/SE(μ)。把 μ、σ 年化（×252、×√252）后，"
                           "就可以比较“趋势”相对于噪声有多大。三个月约 59 个交易日，n 很小，SE 很大——这是全部问题的核心。",
                      y, size=9.3, width=54)
        y -= 0.004
        estimates = self.s["q2"]["estimates"]
        rows = []
        for item in estimates:
            rows.append([item["name"], f"{item['total_return']*100:.1f}%", f"{item['mu_ann']*100:.0f}%",
                         f"{item['sigma_ann']*100:.1f}%", f"{item['t_stat']:.2f}", f"{item['p_value']:.2f}",
                         f"[{item['ci_low']*100:.0f}%, {item['ci_high']*100:.0f}%]",
                         f"{item['mdd']*100:.1f}%"])
        frame = pd.DataFrame(rows, columns=["指数", "3月收益", "年化 μ", "年化 σ", "t", "p", "μ 的 95% CI", "最大回撤"])
        y = self.table(fig, frame, list(frame.columns), list(frame.columns), y,
                       widths=[0.15, 0.12, 0.11, 0.11, 0.08, 0.08, 0.21, 0.12], fontsize=7.4,
                       row_height=0.025)
        y = self.para(fig, "四个指数的 t 值都在 -1.58 到 -0.56 之间，p 值 0.11—0.58，均不能在 5% 水平拒绝“漂移为零”。"
                           "上证综指年化漂移 -35%，但 95% 置信区间是 [-98%, +28%]；创业板指年化漂移 -143%，"
                           "置信区间 [-332%, +47%]。换句话说，三个月的数据几乎不能告诉你“趋势”是什么。", y, size=9.2)
        y = self.image(fig, "fig_sde_vol.png", y - 0.004, width=TEXT_W)
        y = self.note(fig, "20 日滚动年化波动率：创业板从 9 月的约 35% 升到 11 月的 60% 以上，11 月 25 日与 12 月 4 日两次跳升。", y)
        self.finish(fig)

    def q2_test(self) -> None:
        fig = self.page_start("Question 2 · 检验", "20 日窗口的漂移可以在一个月内翻转 200 个百分点")
        y = self.image(fig, "fig_sde_mu.png", 0.862)
        y = self.image(fig, "fig_monte_carlo.png", y - 0.002)
        windows = pd.DataFrame(self.s["q2"]["windows"])
        rows = []
        for _, item in windows.iterrows():
            rows.append([item["name"], item["window"], f"{item['mu_ann']*100:.0f}%",
                         f"{item['sigma_ann']*100:.1f}%", f"{item['t_stat']:.2f}",
                         f"{item['total_return']*100:.1f}%"])
        frame = pd.DataFrame(rows, columns=["指数", "窗口", "年化 μ", "年化 σ", "t", "区间收益"])
        y = self.table(fig, frame, list(frame.columns), list(frame.columns), y,
                       widths=[0.18, 0.18, 0.16, 0.16, 0.12, 0.18], fontsize=7.6, row_height=0.024)
        sim = self.s["q2"]["simulation"]
        y = self.para(fig, f"创业板的 10 月窗口年化漂移 -265%，11 月窗口 -58%；两个窗口的 t 值分别只有 -1.55 和 -0.26。"
                           f"上证从 -56% 变到 -15%。在 μ=0、σ=σ̂ 的 2 万次模拟中，出现当前或更差三个月收益的概率是："
                           f"上证 {sim['上证综指']['p_return_le_observed']*100:.1f}%、沪深300 {sim['沪深300']['p_return_le_observed']*100:.1f}%、"
                           f"创业板 {sim['创业板指']['p_return_le_observed']*100:.1f}%、科创50 {sim['科创50']['p_return_le_observed']*100:.1f}%。"
                           f"这些概率并不“极端小”——三个月 -8% 到 -12% 在一个零漂移、高波动的世界里是常见结果。", y, size=9.1)
        self.finish(fig)

    def q2_judgement(self) -> None:
        fig = self.page_start("Question 2 · 判断", "从“预测趋势”转向“管理状态”")
        pairs = [
            ("跌了三个月，所以是下跌趋势", "漂移估计不显著；置信区间宽到无法排除零漂移；11 月政策后单日 +4%，方向可逆。"),
            ("找原因就是找利空", "把收益拆成贴现率、风险溢价、盈利三部分；本次主要是分母，不是分子。"),
            ("预测点位 / 趋势", "用波动率、杠杆、资金流的状态做仓位与风控；用规则替代叙事。"),
            ("“卖早”是判断错", "原操作 +19.4% 并不差；缺的是让利润奔跑的规则（见 Q3）。"),
        ]
        y = 0.862
        for old, new in pairs:
            fig.text(MARGIN, y, "旧：" + old, fontsize=9.2, color=GRAY, fontproperties=FONT)
            y -= 0.022
            y = self.para(fig, "新：" + new, y, size=9.2, leading=0.020, indent=0.012, color=GREEN)
            y -= 0.006
        y = self.para(fig, "一个具体的反例：11 月 27 日国常会提出优化中央汇金类“平准基金”功能，11 月 30 日创业板指 +4.02%、"
                           "电子 +6.40%、上证 +1.89%。如果只用 11 月前三周的收益去估计漂移，会得到深度负值；一个周末之后，"
                           "方向就变了。反过来，12 月 4 日微盘股急跌（中位数 -4.33%）又提醒：冲击可以随时出现，漂移估计随时会失效。",
                      y + 0.004, size=9.1)
        y -= 0.004
        y = self.para(fig, "这套认识适用于：短窗口、高波动、受政策与外部冲击驱动的市场（当前的 A 股就是）。它不适用于："
                           "长期估值判断（那需要盈利、利率、风险溢价的长期锚）、个股（跳跃与涨跌停更极端）、以及存在明显结构断点的样本"
                           "（政策换挡、交易制度变化）。", y, size=9.1)
        y -= 0.004
        y = self.para(fig, "需要承认模型的局限：正态 iid 假设低估了跳跃、涨跌停、流动性与波动率聚集，所以“尾部概率”可能被低估；"
                           "但即便用这么宽松的模型，漂移仍然不显著。下一步应该用 GARCH/EGARCH 刻画波动率聚集，用跳扩散或 regime switching "
                           "刻画政策冲击，而不是继续在 60 个点上估计一个漂移。", y, size=8.8, color=GRAY)
        y -= 0.006
        y = self.kpi(fig, [
            ("t 值（上证 / 创业板）", "-1.10 / -1.48", "均不显著"),
            ("μ 的 95% CI（创业板）", "[-332%, +47%]", "年化"),
            ("零漂移下 P(≤实际)", "14% / 7%", "上证 / 创业板"),
            ("20 日 μ 的翻转", "-265% → -58%", "10 月 → 11 月（创业板）"),
        ], y, height=0.078)
        self.finish(fig)

    def q3_experience(self) -> None:
        fig = self.page_start("Question 3 · 模拟交易", "一次“卖早”：卖出后又涨 16.7%，然后跌回去")
        y = self.image(fig, "fig_case_price.png", 0.862, width=TEXT_W)
        trade = self.s["q3"]["trade"]
        rows = [
            ["买入", trade["entry"], f"{trade['entry_price']:.2f}"],
            ["卖出（原操作）", trade["sell"], f"{trade['sell_price']:.2f}"],
            ["卖出后高点", trade["peak_date"], f"{trade['peak_price']:.2f}"],
            ["移动止损出场", trade["exit_date"], f"{trade['exit_price']:.2f}"],
            ["期末", trade["end"], f"{trade['end_price']:.2f}"],
        ]
        frame = pd.DataFrame(rows, columns=["节点", "日期", "复权价"])
        y = self.table(fig, frame, list(frame.columns), list(frame.columns), y,
                       widths=[0.3, 0.35, 0.35], fontsize=7.6, row_height=0.023)
        y = self.para(fig, f"2026 年 8 月 24 日，我们在模拟盘买入万科A（{trade['entry_price']:.2f}），9 月 21 日以 "
                           f"{trade['sell_price']:.2f} 卖出，浮盈 {trade['gain_to_sell']*100:.1f}%。卖出后它继续上涨到 9 月 30 日的 "
                           f"{trade['peak_price']:.2f}，又涨了 {trade['missed_gain']*100:.1f}%；随后在 10—11 月的调整中跌到 "
                           f"{trade['end_price']:.2f}，较卖出价 -21.4%，较买入价 -5.9%。", y, size=9.2)
        y -= 0.004
        y = self.para(fig, "当时想做什么：在政策预期升温时做一段波段，赚到 20% 左右就落袋为安。遇到了什么困难：模拟平台只有市价单，"
                           "没有条件单/移动止损；持仓页只显示浮动盈亏，不显示“继续持有 vs 换仓”的机会成本；T+1 让卖出后的资金"
                           "当天不能再买；信息滞后，卖出后只能盯盘，既怕追高又怕回撤。这直接影响了两步操作：一是在 9 月 21 日"
                           "一次性清仓；二是卖出后没有规则，既没有接回，也没有把资金转到更合适的方向，现金空转。", y, size=9.2)
        y -= 0.004
        y = self.para(fig, "这不是选股错误，而是交易规则与信息服务的缺失：平台没有把“卖早”的代价量化，也没有提供让利润奔跑的工具。"
                           "下面用同一段真实价格，比较五种处理方式。", y, size=9.2, color=GREEN)
        self.finish(fig)

    def q3_improvement(self) -> None:
        fig = self.page_start("Question 3 · 改进", "把“继续持有”变成条件单 + 机会成本面板")
        y = self.image(fig, "fig_case_equity.png", 0.862, width=TEXT_W)
        strategies = pd.DataFrame(self.s["q3"]["strategies"])
        rows = []
        for _, item in strategies.iterrows():
            rows.append([item["strategy"], f"{item['total_return']*100:.1f}%", f"{item['mdd']*100:.1f}%",
                         f"{item['final_value']:.3f}", f"{item['days_held']}"])
        frame = pd.DataFrame(rows, columns=["处理方式", "区间收益", "最大回撤", "期末净值", "持仓天数"])
        y = self.table(fig, frame, list(frame.columns), list(frame.columns), y,
                       widths=[0.36, 0.16, 0.16, 0.16, 0.16], fontsize=7.4, row_height=0.023)
        y = self.para(fig, "原操作（S0）+19.4%；一直持有（S1）-6.1%，最大回撤 -35.9%；持有 + 8% 移动止损（S2）+23.3%，"
                           "回撤 -11.6%；卖出 1/3 + 持有 2/3（S4）+22.0%，回撤 -8.1%；卖出后换仓到 20 日动量最强的药明康德（S3）"
                           "+8.3%，低于原操作。这个结果同时说明三件事：第一，原卖出并不算错（S0 远好于 S1）；第二，"
                           "“继续持有”如果只是无条件拿着，会把 16.7% 的浮盈全部回吐；第三，换到“看起来更强”的股票，事后未必更好——"
                           "机会成本是概率，不是必然。", y, size=9.1)
        y -= 0.004
        improvements = [
            ("条件单", "移动止损（回撤 8% 自动卖出）、分批止盈（+20% 卖 1/3、+30% 再卖 1/3，剩余移动止损）、时间止损。"),
            ("持仓机会成本面板", "每只持仓显示：继续持有 vs 换仓到前 3 名候选的 20 日预期收益/波动/相关性、T+1 资金可用时间、该规则的历史胜率。"),
            ("卖出后再评估", "卖出后 5 个交易日自动生成“错过收益/换仓对比”，把“卖早”变成可学习的反馈，而不是情绪记忆。"),
        ]
        for title, body in improvements:
            fig.text(MARGIN, y, "• " + title, fontsize=9.4, color=GREEN, fontproperties=FONT, fontweight="bold")
            y -= 0.021
            y = self.para(fig, body, y, size=8.9, leading=0.0195, indent=0.014)
        y -= 0.002
        y = self.para(fig, f"对应真实市场：券商的智能条件单/算法交易、交易所的 T+1 与涨跌停、以及信息披露/投顾服务。"
                           f"模拟平台缺的不是“更准的预测”，而是把真实市场已经存在的订单类型与信息服务补齐。", y, size=9.0)
        self.finish(fig)

    def q3_tradeoff(self) -> None:
        fig = self.page_start("Question 3 · 取舍", "谁受益、谁承担成本、会带来什么新问题")
        tradeoffs = [
            ("继续持有", "收益：短期更高（持有到峰值 +39.7%），少交一次交易成本。"
                         "成本：资金被占用 69 天、回撤 -35.9%、集中度上升。新问题：回吐、错过换仓。"),
            ("移动止损", "收益：保留大部分上行（S2 +23.3%），回撤降到 -11.6%。"
                         "成本：滑点、跳空；震荡市被反复触发（whipsaw）。新问题：跌停/停牌时无法执行。"),
            ("分批止盈", "收益：落袋为安，回撤最低（S4 -8.1%）。"
                         "成本：手续费；相对 S2 少赚。新问题：规则复杂、执行纪律要求高。"),
            ("机会成本面板", "收益：减少“卖早/换错”，把取舍量化。"
                              "成本：平台数据与算力成本；付费公平性。新问题：信息过载、过度交易。"),
            ("卖出后换仓", "收益：资金不闲置，可能抓住更强标的。"
                            "成本：双倍交易成本；S3 事后仅 +8.3%，低于原操作。新问题：追高、风格漂移。"),
        ]
        y = 0.862
        for title, body in tradeoffs:
            fig.text(MARGIN, y, "• " + title, fontsize=9.4, color=GREEN, fontproperties=FONT,
                     fontweight="bold")
            y -= 0.021
            y = self.para(fig, body, y, size=8.8, leading=0.0195, indent=0.014)
            y -= 0.006
        y = self.para(fig, "谁受益、谁承担成本：长期/低换手投资者受益于“有条件地持有”和更低的回撤；券商/平台受益于更多订单类型与更好的留存；"
                           "市场整体受益于更稳定的持仓行为。成本落在高频/短线交易者（竞争更激烈）、容易过度交易的散户（更多信号、更多交易）、"
                           "以及平台（数据、算力、合规）与交易所（更复杂的订单类型与监控）。", y, size=9.0)
        y -= 0.004
        y = self.para(fig, "可能出现的新问题：移动止损在跌停/停牌时无法执行，会在次日跳空时以更差价格成交；同一套规则被大量用户使用，"
                           "可能在关键点位形成“止损踩踏”；机会成本面板如果使用未来数据或口径不透明，会制造新的“假 alpha”；"
                           "过度提示可能诱发频繁交易，反而抬高成本。", y, size=9.0)
        y -= 0.004
        y = self.para(fig, "所以，改进的边界是：平台提供工具与信息，但不替用户做决定；条件单要有明确的失效/滑点提示；机会成本面板要披露口径、"
                           "样本与不确定性；监管要关注“同质化止损”与公平性。对个人投资者，最重要的不是“永远不卖”，而是“卖出/持有都有规则，"
                           "并且知道规则的成本”。", y, size=9.0, color=GREEN)
        self.finish(fig)

    def conclusion(self) -> None:
        fig = self.page_start("Conclusion", "结论、局限与下一步")
        y = 0.862
        y = self.para(fig, "Q1｜为什么跌：这不是一次由盈利崩塌驱动的下跌，而是一次“估值重置”。全球加息周期抬升贴现率（9 月美联储加息、"
                           "美债 2Y/10Y 上行），高估值成长与拥挤的 AI/有色交易先被压缩；10 月的两融去杠杆、固收+赎回与宁德时代业绩杀"
                           "把回撤放大；11 月的美国 CPI、英伟达、日韩科技股冲击触发最后一轮急跌；11 月 27 日国常会与汇金类平准基金预期"
                           "带来 V 型反弹，但 12 月 4 日微盘股急跌说明反弹是窄的。指数跌幅被银行/权重掩盖，个股中位数 -18.5%、88% 下跌。",
                      y, size=9.3)
        y -= 0.004
        y = self.para(fig, "Q2｜怎样理解：用 SDE 把三个月收益拆成漂移与波动后，四个指数的年化漂移都不显著（t = -1.58 到 -0.56），"
                           "95% 置信区间宽到无法排除零漂移；真正可识别的是波动率抬升与回撤。这让我从“预测趋势”转向“管理状态”："
                           "看波动率、杠杆、资金流与政策，而不是把三个月下跌外推成长期熊市；用波动率缩放仓位、用规则管理风险，"
                           "而不是用叙事管理情绪。", y, size=9.3)
        y -= 0.004
        y = self.para(fig, "Q3｜怎样改进：一次“卖早”的复盘说明，原卖出（+19.4%）并不差，无条件持有（-6.1%）才差；"
                           "持有 + 8% 移动止损（+23.3%）与分批止盈（+22.0%）更好；换仓到“看起来更强”的股票（+8.3%）反而更差。"
                           "因此，改进不是“永远不卖”，而是给模拟平台增加条件单与持仓机会成本面板，把“继续持有”的短期收益、"
                           "资金占用、回撤与机会成本显性化；取舍的边界是：平台提供工具与信息，但不替用户做决定。", y, size=9.3)
        y -= 0.020
        fig.text(MARGIN, y, "局限", fontsize=11, color=ORANGE, fontproperties=FONT, fontweight="bold",
                 va="top")
        y -= 0.030
        y = self.bullets(fig, [
            "样本：只看 2026-09-04 至 12-04 的 60 个交易日、一个市场；结论不能直接外推到更长周期或其他市场。",
            "数据：Tushare 日频快照，未使用日内、逐笔、ETF 申赎明细；北向资金的“全为正”说明该口径可能有毛流入/模拟成分，只作方向参考。",
            "案例：Q3 的万科A交易是按给定条件重建的“代表性案例”，不是用户账户的逐笔记录；参数（买入/卖出日、止损比例、费用）都可替换重算。",
            "模型：SDE 假设 iid 正态，低估跳跃、涨跌停、波动率聚集与结构断点；因此“不显著”是偏保守的证据，不是“下跌不存在”的证明。",
            "AI 使用：AI 参与数据整理、代码、图表与文字草稿；数据口径、公式、回测与数字由人工复核（见 checks.json）。",
        ], y, size=8.6, width=58)
        y -= 0.004
        y = self.para(fig, "下一步：把 60 天扩展到 1—3 年，用 GARCH/EGARCH 与跳扩散模型重估波动率与尾部；把 Q3 的条件单在更多股票、"
                           "更多参数上做样本外检验；把“机会成本面板”做成可回测的策略，而不是只做展示。", y, size=9.0, color=GREEN)
        self.finish(fig)

    def references(self) -> None:
        fig = self.page_start("References", "公开材料与数据来源")
        fig.text(MARGIN, 0.868, "标注“一手”的材料为监管/统计/公司公告或交易所发布；行情与资金数据来自 Tushare Pro；"
                                "检索时间 2026-12-04 至 12-06。",
                 fontsize=7.2, color=GRAY, fontproperties=FONT)
        columns = [REFERENCES[:13], REFERENCES[13:]]
        for column_index, entries in enumerate(columns):
            x = MARGIN + column_index * 0.445
            y = 0.832
            start = column_index * 13 + 1
            for offset, (key, text) in enumerate(entries):
                index = start + offset
                tag = "一手" if key in {"pmi", "sse1204", "sse1127", "fed", "nvidia", "statecouncil"} else "二手"
                color = GREEN if tag == "一手" else GRAY
                fig.text(x, y, f"[{index}]", fontsize=5.8, color=color, fontproperties=FONT)
                lines = _wrap(f"{tag} {text}", 40)
                fig.text(x + 0.022, y, lines[0], fontsize=5.6, color=INK, fontproperties=FONT, va="top")
                for line_index, line in enumerate(lines[1:4], start=1):
                    fig.text(x + 0.022, y - 0.0115 * line_index, line, fontsize=5.6, color=INK,
                             fontproperties=FONT, va="top")
                y -= 0.058
        self.finish(fig)

    def build(self) -> None:
        self.cover()
        self.summary_page()
        self.q1_phenomenon()
        self.q1_damage()
        self.q1_breadth()
        self.q1_structure()
        self.q1_external()
        self.q1_internal()
        self.q1_judgement()
        self.q2_method()
        self.q2_test()
        self.q2_judgement()
        self.q3_experience()
        self.q3_improvement()
        self.q3_tradeoff()
        self.conclusion()
        self.references()
        self.pdf.close()


def build(evidence: dict, path: Path) -> None:
    global TOTAL_PAGES
    TOTAL_PAGES = 17  # cover + 14 content pages + references
    report = Report(evidence, path)
    report.build()
