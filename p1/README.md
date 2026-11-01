# 衡量：量化投研工作台

对应《Project 1：AI 辅助搭建量化投研框架》的可运行实现：A 股日频数据、质量检查与复权、三类因子、IC/Rank IC 与五分组诊断、含双边成本的现金/持仓回测、5/20 日调仓对照、交互工作台和 8 页 PDF 报告。

本模块已作为统一公开平台的 **A股因子研究** 页面接入根目录 `app.py`；根目录同时提供 Project 2 的 **论文复现** 页面。下面的命令仍可用于单独调试 Project 1。

## 快速启动

在 PowerShell 中运行（Python 3.11+）：

    python -m venv .venv
    .venv/Scripts/Activate.ps1
    pip install -r requirements.txt
    streamlit run app.py

打开终端显示的地址（通常是 http://localhost:8501）。本提交版内置 `data/seed/` 的 Tushare 真实只读快照，无 token 也可离线复现；若移除快照且未同步数据，才回退到固定种子的模拟样例，模拟绩效不能当作 A 股实证结果。

最终作业交付、架构职责、数据字典及离线验包步骤分别见 [SUBMISSION.md](SUBMISSION.md) 与 [DATA_DICTIONARY.md](DATA_DICTIONARY.md)。构建离线 ZIP：`python scripts/build_submission.py`。

面向首次使用者的逐步说明见 [USER_GUIDE.md](USER_GUIDE.md)，工作台内也新增了“操作指南”页。

公开快照日常更新可在仓库根目录双击 `update_public_data.bat`。脚本会读取本地保存的 token，完成同步、质量检查、自动测试、指定文件提交与 GitHub 推送；公开 Streamlit 应用随后自动部署。

## Tushare 真实数据

在侧边栏填入 token，先点击“测试连接”，成功后点击“保存到本机”；再调整日期和股票代码，点击“从 Tushare 同步”。私密凭证只保存在 `.streamlit/secrets.toml`，已被 Git 忽略。也可从命令行运行：

    $env:TUSHARE_TOKEN = "你的 token"
    python run.py sync --start 2024-01-01 --end 2025-12-31
    python run.py study --factor momentum20 --rebalance 5 --top-n 5 --buy-bps 10 --sell-bps 12

同步调用 trade_cal、daily、adj_factor，每只资产分别获取日线和复权因子。权限不足、超频、空数据、复权因子缺失会报错，不生成半成品快照。用 --codes 000001.SZ,600519.SH 指定股票池。完整原始快照及元数据在 data/raw/；清洗结果在 data/processed/；研究输出在 output/。token 不落盘。更换日期或股票池后应重新同步。同步期间如有错误，原快照保持不变。

## 研究口径和局限

- 固定手工股票池，日频。trade_date 与 ts_code 唯一标识记录；去重并剔除非法价格、负成交量和缺失复权因子。覆盖率用资产数乘实际出现的交易日数作分母，全市场一起缺少某日时无法单独识别。
- 复权价为原价乘当日因子除以每只资产快照最后观测日因子，开盘和收盘同口径。不可混合不同参考日的快照；理论复权份额并非真实成交股数。
- 20 日动量、5 日负收益反转、20 日收益率负标准差，统一高分预期高收益；每日截面 2.5%/97.5% 缩尾与 Z-score。窗口不足的值留空。
- IC/Rank IC 使用横截面 Pearson/Spearman。收益标签是从当日收盘到每只资产未来第 5 个观测日收盘的复权收益；停牌时未必等于 5 个市场交易日。重叠标签的均值仅为描述性统计。
- 当日收盘信号在下一个市场交易日开盘执行；持仓按收盘估值，现金不计息。仅交易有开盘报价的资产，费用分别按实际买卖金额计算。无报价持仓沿用最近价格且不能交易。初始资金 100 万，rf=0，252 日年化。等权基准按当日可观测资产的收盘收益计算，未扣费。
- 调仓频率以回测首日为锚，每 5 或 20 个交易日；对照只改变周期。未建模滑点、冲击、涨跌停、税务细分、ST/退市、历史成分和完整停牌成交限制。固定当前上市股票回溯可能产生幸存者偏差，零成交量日也未禁止交易，不应视为可执行投资收益。

## 复现与文件

运行 python run.py study 后生成 output/research_report.pdf、summary.json、nav.csv、trades.csv、positions.csv、ic.csv 和 groups.csv。配置、质量统计、报告和账本均来自同一运行。更新真实数据后重新运行 study 以替换旧报告。PDF 在 Windows 优先使用 SimHei；其他平台需安装 Noto CJK 中文字体（`packages.txt` 给出云端依赖）。

运行 python -m unittest discover -s tests -v 检查拆分复权、未来信息隔离、次日开盘执行及费用账本。
