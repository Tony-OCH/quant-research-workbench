from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfbase.pdfmetrics import registerFont
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
OUTPUT = ROOT / "output" / "pdf"
TMP = ROOT / "tmp" / "pdfs"
sys.path.insert(0, str(ROOT))

def register_cjk_fonts() -> None:
    candidates = [
        (Path("C:/Windows/Fonts/msyh.ttc"), Path("C:/Windows/Fonts/msyhbd.ttc")),
        (
            Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
            Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"),
        ),
    ]
    for regular, bold in candidates:
        if regular.exists() and bold.exists():
            registerFont(TTFont("YaHei", str(regular), subfontIndex=0))
            registerFont(TTFont("YaHeiBold", str(bold), subfontIndex=0))
            return
    raise FileNotFoundError("A Microsoft YaHei or Noto Sans CJK font is required")


register_cjk_fonts()

TEAL = colors.HexColor("#147D70")
INK = colors.HexColor("#16282A")
BLUE = colors.HexColor("#405B78")
GOLD = colors.HexColor("#C48A27")
PALE = colors.HexColor("#F2F6F4")
LINE = colors.HexColor("#D9E2DF")


def styles():
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "TitleCN", parent=base["Title"], fontName="YaHeiBold", fontSize=25,
            leading=34, textColor=INK, alignment=TA_CENTER, spaceAfter=18,
        ),
        "subtitle": ParagraphStyle(
            "SubtitleCN", parent=base["Normal"], fontName="YaHei", fontSize=12,
            leading=20, textColor=BLUE, alignment=TA_CENTER,
        ),
        "h1": ParagraphStyle(
            "H1CN", parent=base["Heading1"], fontName="YaHeiBold", fontSize=18,
            leading=24, textColor=INK, spaceAfter=12,
        ),
        "h2": ParagraphStyle(
            "H2CN", parent=base["Heading2"], fontName="YaHeiBold", fontSize=12.5,
            leading=18, textColor=TEAL, spaceBefore=8, spaceAfter=6,
        ),
        "body": ParagraphStyle(
            "BodyCN", parent=base["BodyText"], fontName="YaHei", fontSize=9.5,
            leading=16, textColor=INK, alignment=TA_JUSTIFY, spaceAfter=7,
        ),
        "small": ParagraphStyle(
            "SmallCN", parent=base["BodyText"], fontName="YaHei", fontSize=8,
            leading=12, textColor=colors.HexColor("#526466"), spaceAfter=4,
        ),
        "callout": ParagraphStyle(
            "CalloutCN", parent=base["BodyText"], fontName="YaHei", fontSize=11,
            leading=18, textColor=INK, borderColor=TEAL, borderWidth=1,
            borderPadding=10, backColor=PALE, spaceBefore=10, spaceAfter=10,
        ),
    }


S = styles()


def p(text: str, style: str = "body") -> Paragraph:
    return Paragraph(text, S[style])


def bullet(text: str) -> Paragraph:
    return Paragraph(f"• {text}", S["body"])


def table(data, widths=None, font_size=8.3):
    wrapped = [[Paragraph(str(cell), S["small"]) for cell in row] for row in data]
    item = Table(wrapped, colWidths=widths, repeatRows=1, hAlign="LEFT")
    item.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), TEAL),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, -1), "YaHei"),
                ("FONTNAME", (0, 0), (-1, 0), "YaHeiBold"),
                ("FONTSIZE", (0, 0), (-1, -1), font_size),
                ("GRID", (0, 0), (-1, -1), 0.4, LINE),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, PALE]),
                ("LEFTPADDING", (0, 0), (-1, -1), 5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    return item


def header_footer(canvas, doc):
    canvas.saveState()
    width, height = A4
    if doc.page > 1:
        canvas.setStrokeColor(LINE)
        canvas.line(1.7 * cm, height - 1.25 * cm, width - 1.7 * cm, height - 1.25 * cm)
        canvas.setFont("YaHei", 7.5)
        canvas.setFillColor(colors.HexColor("#657779"))
        canvas.drawString(1.7 * cm, height - 0.95 * cm, "CF2026 Project 2 · 汇率对冲核心结论复现")
    canvas.setFont("YaHei", 8)
    canvas.setFillColor(colors.HexColor("#657779"))
    canvas.drawCentredString(width / 2, 0.75 * cm, str(doc.page))
    canvas.restoreState()


def build_weight_chart(weights: pd.DataFrame) -> Path:
    TMP.mkdir(parents=True, exist_ok=True)
    path = TMP / "weights.png"
    pivot = weights.pivot_table(index=["investor", "model"], columns="asset", values="weight_pct", fill_value=0)
    order = [c for c in ["Gold", "FX", "Equity"] if c in pivot.columns]
    pivot = pivot[order]
    ax = pivot.plot(
        kind="bar", stacked=True, figsize=(8.8, 4.1),
        color={"Gold": "#C48A27", "FX": "#147D70", "Equity": "#405B78"},
    )
    ax.set_ylabel("Optimal weight (%)")
    ax.set_xlabel("")
    ax.set_title("In-sample minimum-ES allocations")
    ax.legend(frameon=False, ncol=3)
    ax.tick_params(axis="x", rotation=0, labelsize=8)
    plt.tight_layout()
    plt.savefig(path, dpi=180)
    plt.close()
    return path


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    comparison = pd.read_csv(RESULTS / "core_comparison.csv")
    weights = pd.read_csv(RESULTS / "optimal_weights.csv")
    extension = pd.read_csv(RESULTS / "controlled_extension.csv")
    quality = pd.read_csv(RESULTS / "data_quality.csv")
    summary = json.loads((RESULTS / "summary.json").read_text(encoding="utf-8"))
    weight_chart = build_weight_chart(weights)
    output = OUTPUT / "CF2026_Project2_Replication_Report.pdf"

    doc = SimpleDocTemplate(
        str(output), pagesize=A4, rightMargin=1.7 * cm, leftMargin=1.7 * cm,
        topMargin=1.55 * cm, bottomMargin=1.35 * cm,
        title="CF2026 Project 2 - Exchange-rate hedging replication",
        author="CF2026 Project Team",
    )
    story = []

    # Page 1
    story += [Spacer(1, 2.1 * cm), p("CF2026 · Project 2", "subtitle"), Spacer(1, 0.6 * cm)]
    story += [p("《The Hedging Cost of Forgetting the Exchange Rate》<br/>核心结论复现", "title")]
    story += [p("基于自建量化投研平台的透明近似复现、差异解释与受控扩展", "subtitle"), Spacer(1, 1.1 * cm)]
    story += [
        p(
            f"<b>研究结论：</b>在欧洲周频数据中，把汇率作为第三项可配置资产后，"
            f"非美国投资者的样本外 10% ES 从 3.15% 降至 1.63%，改善 "
            f"{summary['non_us_oos_benefit_pct_point']:.2f} 个百分点；美国投资者口径的改善为 "
            f"{summary['us_oos_benefit_pct_point']:.2f} 个百分点。两类投资者的 bootstrap 95% 区间下界均大于 0。",
            "callout",
        )
    ]
    story += [p("提交内容", "h2")]
    story += [bullet("可运行的 Streamlit 研究工作台，包含论文对照、参数控制、权重、ES/CoES 与滚动样本外实验。")]
    story += [bullet("冻结数据快照、元数据哈希、可复现脚本、单元测试与自动生成结果。")]
    story += [bullet("本报告明确区分可比复现、近似替代和无法复刻的未公开部分。")]
    story += [Spacer(1, 1.4 * cm), p("报告生成日期：2026-11-01", "small"), PageBreak()]

    # Page 2
    story += [p("1. 原论文、研究问题与复现目标", "h1")]
    story += [p("1.1 原论文做了什么", "h2")]
    story += [p(
        "de la Flor、Ojea-Ferreiro 与 Ferreira 研究跨币种股票组合使用黄金对冲时，汇率是否被错误地当成次要因素。"
        "论文用欧洲、日本、巴西和英国的黄金、股票指数及汇率周收益，在美国与非美国投资者口径下构造两资产和三资产最小 Expected Shortfall（ES）组合。"
        "依赖结构由边际模型与 vine copula 描述，并进一步报告 CoES、ΔCoES 与 ΔCoVaR。"
    )]
    story += [p("1.2 核心结论", "h2")]
    story += [p(
        "论文 Exhibit 4 表明，显式纳入汇率后，四个市场的周度 ES 改善 107-162 bps；作者据此认为汇率风险是组合尾部风险的一阶决定因素。"
        "Global Risk Institute 的公开摘要也强调，应把市场风险与货币风险放在同一压力测试框架内，而不是把汇率视为实施细节。"
    )]
    target = [
        ["欧洲市场", "论文两资产 ES", "论文三资产 ES", "改善"],
        ["非美国投资者", "2.96%", "1.82%", "1.14 个百分点"],
        ["美国投资者", "3.52%", "1.96%", "1.56 个百分点"],
    ]
    story += [table(target, [4.0*cm, 3.4*cm, 3.4*cm, 3.6*cm]), Spacer(1, 0.25*cm)]
    story += [p("1.3 本项目的可检验命题", "h2")]
    story += [p(
        "H1：在相同资产、相同投资者计价口径和长期-only约束下，三资产最小 ES 组合的尾部损失低于两资产组合。"
        "我们同时要求该方向在 2020 年后的未见样本成立，并用配对 bootstrap 检查 ES 改善的不确定性。"
    )]
    story += [p("1.4 为什么是部分复现", "h2")]
    story += [p(
        "论文的 Datastream 原始数据、边际分布完整参数、八类 copula 的逐期选择结果与实现代码未公开。"
        "因此本项目复现研究设计和核心经济命题，但用公开价格代理和历史模拟 ES 替代专有数据及 vine copula。"
        "这是一项可审计的透明近似复现，不是数值逐格复制。"
    ), PageBreak()]

    # Page 3
    story += [p("2. 数据、样本与可复现设计", "h1")]
    story += [p("2.1 数据映射", "h2")]
    qrows = [["变量", "起始", "结束", "日频行数", "用途"]]
    use = {"gold_usd":"美元计价黄金期货代理", "equity_local":"Euro Stoxx 50 本币指数", "fx_local_per_usd":"EUR per USD 汇率"}
    for row in quality.itertuples():
        qrows.append([row.asset, row.start, row.end, row.daily_rows, use[row.asset]])
    story += [table(qrows, [3.0*cm, 2.4*cm, 2.4*cm, 2.4*cm, 6.0*cm])]
    story += [p(
        "股票与黄金文件来自公开 GitHub 教学数据仓库，其上游标注为 Investing.com；汇率来自 ECB 官方参考汇率，经 DBnomics API 获取。"
        "ECB 序列为 USD per EUR，本项目取倒数得到 EUR per USD，使本币贬值对应正的汇率收益，与论文组合公式一致。"
    )]
    story += [p("2.2 预处理与无前视约束", "h2")]
    story += [bullet("分别对三个市场取周五所在周的最后可得价格，再求周度对数收益；不跨资产先行填充日频价格。")]
    story += [bullet("最终样本为 2014-01-10 至 2024-02-23，共 529 周；2014-2019 的 312 周用于估计，2020 年后的 217 周只用于检验。")]
    story += [bullet("所有权重非负且和为 1；静态样本外实验固定训练期权重，滚动实验每次只看调仓日之前的数据。")]
    story += [bullet("数据快照保存为长表，metadata.json 记录下载地址、变换和 SHA-256；bootstrap 随机种子固定为 2026。")]
    story += [p("2.3 与原论文的可比性", "h2")]
    comparable = [
        ["维度", "原论文", "本项目", "判断"],
        ["市场与频率", "四地区、周频", "欧洲、周频", "核心地区可比"],
        ["样本", "2000-2026", "2014-2024", "区间不同"],
        ["股票/黄金", "Datastream 指数/现货", "公开指数/期货代理", "方向可比，幅度有限"],
        ["风险模型", "边际模型 + vine copula", "历史模拟 ES", "方法近似"],
        ["约束", "长期配置、权重和为1", "同左", "可比"],
    ]
    story += [table(comparable, [3.0*cm, 4.1*cm, 4.1*cm, 4.8*cm]), PageBreak()]

    # Page 4
    story += [p("3. 方法与平台实现", "h1")]
    story += [p("3.1 收益公式", "h2")]
    story += [p(
        "记 r_g 为美元黄金收益，r_s 为本币股票收益，r_e 为“本币/美元”汇率收益。非美国投资者的本币黄金收益为 r_g+r_e；"
        "美国投资者持有海外股票的美元收益为 r_s-r_e。"
    )]
    formulas = [
        ["口径", "两资产", "三资产"],
        ["非美国", "w(r_g+r_e)+(1-w)r_s", "w1(r_g+r_e)+w2 r_e+(1-w1-w2)r_s"],
        ["美国", "w r_g+(1-w)(r_s-r_e)", "w1 r_g-w2 r_e+(1-w1-w2)(r_s-r_e)"],
    ]
    story += [table(formulas, [3.0*cm, 6.7*cm, 6.7*cm])]
    story += [p("3.2 风险度量与优化", "h2")]
    story += [p(
        "历史模拟 ES 取收益序列最差 α 比例观测的平均损失，并以正数报告。基准 α=10%。"
        "权重通过带边界与等式约束的 SLSQP 多起点优化求解；起点包括等权、每个角点和滚动实验中的上一期权重。"
        "CoES 则先筛选股票落入自身最差 10% 的周，再计算组合在这些压力周中的 ES。"
    )]
    story += [p("3.3 平台模块", "h2")]
    modules = [
        ["模块", "职责", "主要输出"],
        ["acquire_data.py", "下载、标准化、哈希、冻结", "market_daily.csv / metadata.json"],
        ["fxhedge/data.py", "周频对齐、质量校验、对数收益", "weekly prices / returns"],
        ["fxhedge/model.py", "公式、ES/CoES、优化、bootstrap、滚动回测", "权重、风险、财富路径"],
        ["reproduce.py", "一键复现实验与图表", "CSV / JSON / PNG"],
        ["app.py", "交互式论文对照与课堂演示", "Streamlit 页面"],
        ["build_report.py", "读取冻结结果生成报告", "本 PDF"],
    ]
    story += [table(modules, [3.4*cm, 7.0*cm, 6.0*cm])]
    story += [p("3.4 判定标准", "h2")]
    story += [p(
        "若三资产 ES 小于两资产 ES，且样本外配对 bootstrap 的 95% 改善区间下界大于 0，则认为论文核心方向得到复现。"
        "数值偏离不直接判为失败，而是结合数据、样本、模型和约束逐项解释。"
    ), PageBreak()]

    # Page 5
    story += [p("4. 核心结果：方向得到复现", "h1")]
    story += [Image(str(RESULTS / "core_comparison.png"), width=16.6*cm, height=8.65*cm)]
    result_rows = [["投资者", "组合", "论文ES", "复现样本内", "复现样本外", "样本外CoES"]]
    for row in comparison.itertuples():
        result_rows.append([
            row.investor, row.model, f"{row.paper_es_pct:.2f}%",
            f"{row.replication_train_es_pct:.2f}%", f"{row.replication_oos_es_pct:.2f}%",
            f"{row.oos_coes_pct:.2f}%",
        ])
    story += [table(result_rows, [3.2*cm, 2.6*cm, 2.4*cm, 2.8*cm, 2.8*cm, 2.8*cm])]
    story += [p("4.1 非美国投资者", "h2")]
    story += [p(
        f"样本内 ES 从 2.08% 降至 1.56%，样本外从 3.15% 降至 1.63%，改善 {summary['non_us_oos_benefit_pct_point']:.2f} 个百分点。"
        f"样本外改善的 95% bootstrap 区间为 [{summary['non_us_oos_benefit_ci_pct_point'][0]:.2f}, {summary['non_us_oos_benefit_ci_pct_point'][1]:.2f}] 个百分点。"
    )]
    story += [p("4.2 美国投资者", "h2")]
    story += [p(
        f"样本内 ES 从 2.25% 降至 1.69%，样本外从 3.97% 降至 2.35%，改善 {summary['us_oos_benefit_pct_point']:.2f} 个百分点。"
        f"对应 95% 区间为 [{summary['us_oos_benefit_ci_pct_point'][0]:.2f}, {summary['us_oos_benefit_ci_pct_point'][1]:.2f}]。"
    )]
    story += [p(
        "因此，虽然绝对 ES 与论文不同，两类投资者在训练期和 COVID-19 所在样本外区间都得到同一经济方向："
        "把汇率从隐含换算项拆成独立资产后，尾部风险显著下降。",
        "callout",
    ), PageBreak()]

    # Page 6
    story += [p("5. 权重、压力状态与经济解释", "h1")]
    story += [Image(str(weight_chart), width=16.6*cm, height=7.75*cm)]
    story += [p("5.1 最优配置说明", "h2")]
    story += [p(
        "两资产组合只能在黄金与股票之间分配风险；三资产组合新增汇率后，优化器在训练期给汇率较高权重，并降低黄金和股票的直接暴露。"
        "这不等于预测欧元必然升跌，而是说明汇率收益与黄金、股票尾部的联合结构提供了额外的风险抵消通道。"
    )]
    story += [p("5.2 压力期证据", "h2")]
    story += [p(
        "非美国投资者样本外两资产 CoES 为 9.06%，三资产为 2.62%；美国投资者从 9.55% 降至 4.12%。"
        "ES 的差距并非只来自普通周，而在股票极端下跌周更为明显，支持论文关于市场压力状态下汇率作用更强的机制解释。"
    )]
    story += [p("5.3 为什么汇率权重看起来很高", "h2")]
    story += [bullet("权重是风险最小化结果，不是资金市值预测；低波动资产往往需要较大名义权重才能对冲高波动资产。")]
    story += [bullet("本实验未设置最低收益目标，因此最小 ES 优化可能偏向汇率资产；这也是报告权重时必须同时披露约束的原因。")]
    story += [bullet("实际机构通常用 FX forward overlay 实现货币暴露，名义对冲比例与直接持有现金的资本占用并不相同。")]
    story += [p("5.4 与预测问题的区别", "h2")]
    story += [p(
        "本研究不是预测下一周股票方向，而是在给定历史联合分布下估计组合最差情形，并比较资产集合变化是否改善尾部风险。"
        "它属于资产配置和风险管理问题；未来走势预测即使加入，也应作为独立信号层，并接受严格样本外检验。"
    ), PageBreak()]

    # Page 7
    story += [p("6. 自主扩展：风险窗口的受控实验", "h1")]
    story += [p(
        "原论文强调动态风险与样本外检验。我们在三资产组合上增加季度调仓实验，每次仅使用过去数据估计权重，并扣除 10 bps 调仓成本。"
        "受控变量只有风险估计窗口：基准为 156 周，扩展为更响应近期结构变化的 104 周。"
    )]
    story += [Image(str(RESULTS / "rolling_wealth.png"), width=16.6*cm, height=8.3*cm)]
    ext_rows = [["策略", "样本外ES", "年化对数收益", "累计换手", "期末财富"]]
    for row in extension.itertuples():
        ext_rows.append([
            row.strategy, f"{row.oos_es_pct:.2f}%", f"{row.annualized_log_return_pct:.2f}%",
            f"{row.total_turnover:.2f}", f"{row.terminal_wealth:.3f}",
        ])
    story += [table(ext_rows, [5.1*cm, 2.7*cm, 3.2*cm, 2.6*cm, 2.6*cm])]
    story += [p("6.1 结果", "h2")]
    story += [p(
        "104 周窗口把样本外 ES 从 1.74% 降至 1.61%，年化对数收益从 2.41% 提高至 2.79%，期末财富由 1.106 提高至 1.123。"
        "但累计换手从 1.70 上升到 2.57，说明更快适应 COVID-19 后相关结构的同时，也增加交易需求。"
    )]
    story += [p("6.2 解释与边界", "h2")]
    story += [p(
        "该扩展在本样本中改善风险与收益，但不应被解释为普适最优窗口。更短窗口也可能放大估计误差。"
        "它的价值在于展示平台可以用单变量受控实验，把策略改善、换手代价和样本外风险放在同一证据链中。"
    ), PageBreak()]

    # Page 8
    story += [p("7. 差异解释、局限与下一步", "h1")]
    story += [p("7.1 为什么数值不完全一致", "h2")]
    differences = [
        ["来源", "对结果的可能影响"],
        ["样本区间", "本项目集中在 2014-2024，COVID-19 使样本外两资产尾部更重。"],
        ["数据供应商", "期货代理现货、公开指数与 Datastream 的收盘和复权规则不同。"],
        ["风险模型", "历史 ES 直接使用经验尾部；vine copula 可外推非线性尾部依赖并平滑参数。"],
        ["动态设定", "论文的逐期边际与 copula 选择细节未公开；本项目静态核心对照更容易审计。"],
        ["披露一致性", "论文正文报告的周数与分段数字存在难以同时成立之处，无法据此逐周重建。"],
    ]
    story += [table(differences, [4.0*cm, 12.4*cm])]
    story += [p("7.2 主要局限", "h2")]
    story += [bullet("仅复现欧洲这一核心地区，没有把结论自动外推到日本、巴西与英国。")]
    story += [bullet("没有利率、远期点、保证金和展期成本；10 bps 是策略比较中的统一交易成本假设。")]
    story += [bullet("bootstrap 对周观测独立重采样，未完整保留波动聚集；可进一步使用 moving-block bootstrap。")]
    story += [bullet("样本外只有约四年，结论需要更多市场和更长公开数据继续验证。")]
    story += [p("7.3 下一步", "h2")]
    story += [p(
        "优先级一是引入许可清晰的更长现货与总收益指数；优先级二是增加 ARMA-GARCH 边际、t copula 与滚动模型选择，形成从历史 ES 到论文方法的阶梯式复现；"
        "优先级三是用 FX forward 的远期点和实际报价替换简化成本，并进行跨地区一致性检验。"
    )]
    story += [p("复现命令", "h2")]
    story += [p("python acquire_data.py<br/>python reproduce.py<br/>python -m unittest discover -s tests -v<br/>streamlit run app.py", "callout")]
    story += [p("参考文献", "h2")]
    refs = [
        "de la Flor, B., Ojea-Ferreiro, J., & Ferreira, E. (2026). The Hedging Cost of Forgetting the Exchange Rate. The Journal of Portfolio Management. DOI: 10.3905/jpm.2026.051.",
        "de la Flor, B., Ojea-Ferreiro, J., & Ferreira, E. (2022). The Hedging Cost of Forgetting the Exchange Rate. ICAE Working Paper 2022-01.",
        "Global Risk Institute (2026). The Hedging Cost of Forgetting the Exchange Rate, executive summary.",
        "European Central Bank. Euro foreign exchange reference rates, series EXR/D.USD.EUR.SP00.A, accessed via DBnomics.",
        "kennethpwall1/LHL-Final-Project-Stock-Price-Prediction. Public historical Euro Stoxx 50 and Gold Futures CSV snapshots.",
    ]
    story += [p(f"[{i}] {ref}", "small") for i, ref in enumerate(refs, 1)]

    doc.build(story, onFirstPage=header_footer, onLaterPages=header_footer)
    print(output)


if __name__ == "__main__":
    main()
