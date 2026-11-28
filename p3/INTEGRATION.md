# Project 3 页面接入统一平台说明

本页文件为 `p3/app.py`，页面标题 **Project 3 · 换手率因子**。它只依赖 `streamlit`、`pandas`、`plotly`、
`numpy` 与 `p3/quantlab`，不访问网络；数据路径通过 `quantlab.data.ROOT`（即 `p3/`）定位，
因此与启动时的工作目录无关。

单页运行（在 `p3/` 目录下）：

```bash
C:\ProgramData\Anaconda3\python.exe -m streamlit run app.py
```

页面已为“被统一入口嵌入”做两件事：

1. 在 `import quantlab` 之前把 `p3/` 加入 `sys.path`，保证统一入口从其他目录加载时仍能找到 `p3/quantlab`；
2. `st.set_page_config(...)` 包在 `try/except` 中，统一入口已经设置过页面配置时不会报错。

**版本兼容性**：本页在 Streamlit **1.51** 上开发与验证。表格/图表的“撑满容器”参数由 app.py 顶部的
`STRETCH` 自动选择：Streamlit ≥ 1.49 用 `width="stretch"`，1.40–1.48 用 `use_container_width=True`，
因此在统一平台的任意 1.40+ 版本上都无需改代码（已在 1.45.1 与 1.51 上验证）。调仓周期用 `st.radio`
（而非 `st.segmented_control`），对低版本和 Streamlit 测试工具 `AppTest` 都更稳定。

> 重要：P1 / P2 / P3 各自带一个**同名** `quantlab` 包。同一个 Python 进程里 `sys.modules` 只会保留
> 第一次导入的版本，切换项目时若不重置，P3 可能拿到 P1 的 `quantlab`（缺少
> `load_turnover_snapshot` 等），表现为 AttributeError / 页面空白。下面“方式一完整版”和“方式二”
> 都会在切换前重置 `sys.path` 与 `sys.modules`。

---

## 方式一：`st.Page` / `st.navigation`（Streamlit >= 1.40，推荐）

目录约定（目录名不同时改下面的 `ROOT` 与 `PROJECTS` 即可）：

```
统一平台/
├─ app.py                  # 统一入口（本说明新增的内容都写在这里）
├─ p1/  app.py + quantlab/
├─ p2/  app.py + quantlab/
└─ p3/  app.py + quantlab/  # 本页
```

### 1.1 最小改法（统一入口已解决各项目包的路径/命名冲突时）

在统一入口已有的 `pages` 列表里加一行即可：

```python
st.Page("p3/app.py", title="Project 3 · 换手率因子", icon="🔄", url_path="p3")
```

### 1.2 完整版（推荐，含多项目 `quantlab` 命名空间隔离）

把统一入口 `app.py` 改成：

```python
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent

st.set_page_config(page_title="统一量化投研平台", page_icon="📊", layout="wide")

# slug -> (页面标题, 图标)
PROJECTS = {
    "p1": ("Project 1 · A股因子研究", "📈"),
    "p2": ("Project 2 · 论文复现", "📄"),
    "p3": ("Project 3 · 换手率因子", "🔄"),
}

entries = [
    st.Page(str(ROOT / slug / "app.py"), title=title, icon=icon, url_path=slug)
    for slug, (title, icon) in PROJECTS.items()
]
selected = st.navigation(entries)

# 只加载被选中项目自己的 quantlab：先重置 sys.path 与 sys.modules，再执行页面。
# 若当前 Streamlit 版本没有 selected.url_path，可改用 selected.title 反查 slug。
slug = selected.url_path.strip("/")
project_dir = ROOT / slug
if str(project_dir) not in sys.path:
    sys.path.insert(0, str(project_dir))
for module_name in [name for name in list(sys.modules)
                    if name == "quantlab" or name.startswith("quantlab.")]:
    del sys.modules[module_name]

selected.run()
```

说明：

- `url_path="p1"/"p2"/"p3"` 同时决定浏览器地址栏路径，刷新后仍停留在当前项目；
- 切换项目时页面脚本会重新执行，`st.cache_data` 缓存在进程内保留（P3 首次构建因子面板约
  10–20 秒，切回时走缓存）；
- 若你们的统一入口已经用“每个项目独立进程 / 独立端口”的方式部署，直接用 1.1 的最小改法即可。

---

## 方式二：侧边栏 radio 回退（Streamlit < 1.40，或希望保留单文件入口）

```python
import runpy
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent
st.set_page_config(page_title="统一量化投研平台", layout="wide")

PROJECTS = {
    "Project 1 · A股因子研究": "p1",
    "Project 2 · 论文复现": "p2",
    "Project 3 · 换手率因子": "p3",
}


def run_project(slug: str) -> None:
    """执行指定项目的页面脚本；切换前重置 quantlab，避免同名包互相污染。"""
    project_dir = ROOT / slug
    if str(project_dir) not in sys.path:
        sys.path.insert(0, str(project_dir))
    for module_name in [name for name in list(sys.modules)
                        if name == "quantlab" or name.startswith("quantlab.")]:
        del sys.modules[module_name]
    runpy.run_path(str(project_dir / "app.py"), run_name="__main__")


choice = st.sidebar.radio("选择项目", list(PROJECTS), key="unified_project")
with st.sidebar:
    st.caption("统一量化投研平台 · 三个项目共用同一套界面规范")

run_project(PROJECTS[choice])
```

说明：

- radio 在页面脚本执行之前渲染，切换选项会重新执行对应项目页面；
- P1 / P2 / P3 页面里只有 P3 会调用 `st.set_page_config`，且已捕获异常，不会与入口的配置冲突；
- `run_name="__main__"` 让项目脚本按 `streamlit run` 的方式执行（顶层代码直接运行）。

---

## 接入后验证

```bash
cd <统一平台>
C:\ProgramData\Anaconda3\python.exe -m streamlit run app.py --server.port 8501
```

打开 <http://127.0.0.1:8501>，检查：

1. 侧边栏出现三个项目，点击 **Project 3 · 换手率因子**；
2. 页面标题为 `Project 3 · 换手率因子`，侧边栏含因子选择、调仓周期、top_n、买卖 bp、日期区间与“重新计算”；
3. 六个中文标签页（总览 / 假设卡与因子卡 / A/B/C 对照 / 增量检验 / 稳健性 / 候选与复现）都有内容；
4. 浏览器刷新后仍停留在 P3（`st.navigation` 的 URL 路由）。

---

## 常见问题

| 现象 | 原因 / 处理 |
|---|---|
| `ModuleNotFoundError: No module named 'quantlab'` | 未把项目目录加入 `sys.path`，改用方式一 1.2 或方式二。 |
| P3 打开后显示 P1 的因子、或报 `load_turnover_snapshot` 不存在 | 拿到了别的项目的 `quantlab`，按项目重置 `sys.modules`。 |
| 页面提示“找不到 output/xxx.csv” | 正常降级路径：先运行 `python run.py` 生成 `p3/output/`，再刷新页面。 |
| 首屏较慢（10–20 秒） | 首次需要构建因子面板并跑一次回测，之后走 `st.cache_data` 缓存；点“重新计算”会清缓存重算。 |
| `set_page_config() can only be called once` | 统一入口与 P3 页面重复设置；P3 内已 `try/except`，若入口也报错，请删掉入口中的第二处调用。 |
| 端口被占用 | 改 `--server.port 8514` 等未占用端口。 |

---

## 交付文件

- `p3/app.py` —— 独立页面（标题 Project 3 · 换手率因子）；
- `p3/INTEGRATION.md` —— 本说明。
