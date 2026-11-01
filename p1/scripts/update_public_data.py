from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

P1_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = P1_ROOT.parent
sys.path.insert(0, str(P1_ROOT))

from quantlab.data import (  # noqa: E402
    DEFAULT_CODES,
    RAW,
    SEED,
    clean_prices,
    load_saved_token,
    sync_tushare,
)

SEED_CSV = SEED / "tushare_daily.csv"
SEED_METADATA = SEED / "metadata.json"
RAW_CSV = RAW / "tushare_daily.csv"
RAW_METADATA = RAW / "metadata.json"
PUBLISH_PATHS = [SEED_CSV, SEED_METADATA]


def run(command: list[str], *, cwd: Path = REPO_ROOT, capture: bool = False) -> str:
    result = subprocess.run(
        command,
        cwd=cwd,
        check=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=capture,
    )
    return result.stdout.strip() if capture else ""


def git(*args: str, capture: bool = False) -> str:
    return run(["git", *args], capture=capture)


def ensure_publishable_repository() -> None:
    detected_root = Path(git("rev-parse", "--show-toplevel", capture=True)).resolve()
    if detected_root != REPO_ROOT.resolve():
        raise RuntimeError("当前目录不是预期的 quant-research-workbench Git 仓库。")
    branch = git("branch", "--show-current", capture=True)
    if branch != "main":
        raise RuntimeError(f"当前分支为 {branch or 'detached HEAD'}；请切换到 main 后再发布。")
    staged = git("diff", "--cached", "--name-only", capture=True)
    if staged:
        raise RuntimeError("Git 暂存区已有其他改动，请先提交或取消暂存，避免混入数据发布。")
    git("fetch", "origin", "main")
    counts = git("rev-list", "--left-right", "--count", "HEAD...origin/main", capture=True).split()
    ahead, behind = map(int, counts)
    if behind:
        raise RuntimeError("远端 main 含有本地尚未取得的提交，请先执行 git pull。")
    if ahead:
        raise RuntimeError("本地 main 含有尚未推送的提交，请先执行 git push。")


def validate_raw_snapshot() -> dict:
    if not RAW_CSV.exists() or not RAW_METADATA.exists():
        raise RuntimeError("Tushare 同步未生成完整的 CSV 和 metadata.json。")
    import pandas as pd

    raw = pd.read_csv(RAW_CSV, dtype={"trade_date": str})
    metadata = json.loads(RAW_METADATA.read_text(encoding="utf-8"))
    _, quality = clean_prices(raw, metadata)
    if quality["assets"] != len(DEFAULT_CODES):
        raise RuntimeError(f"资产数量异常：预期 {len(DEFAULT_CODES)}，实际 {quality['assets']}。")
    if quality["invalid_rows"] or quality["duplicate_keys"]:
        raise RuntimeError("数据含非法记录或重复键，拒绝发布。")
    if quality["coverage"] < 0.99:
        raise RuntimeError(f"数据覆盖率仅为 {quality['coverage']:.2%}，拒绝发布。")
    return quality


def snapshots_match() -> bool:
    if not SEED_CSV.exists() or not SEED_METADATA.exists():
        return False
    return RAW_CSV.read_bytes() == SEED_CSV.read_bytes()


def copy_snapshot() -> None:
    SEED.mkdir(parents=True, exist_ok=True)
    shutil.copy2(RAW_CSV, SEED_CSV)
    shutil.copy2(RAW_METADATA, SEED_METADATA)


def restore_snapshot(backup: Path) -> None:
    for target in PUBLISH_PATHS:
        source = backup / target.name
        if source.exists():
            shutil.copy2(source, target)


def run_tests() -> None:
    run([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"], cwd=P1_ROOT)


def sync_progress(done: int, total: int, code: str) -> None:
    print(f"  [{done:02d}/{total:02d}] {code}", flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="同步 Tushare 并发布 Project 1 公开数据快照")
    parser.add_argument("--start", default="2023-01-01", help="快照开始日期，默认 2023-01-01")
    parser.add_argument("--end", default=date.today().isoformat(), help="请求截止日期，默认今天")
    parser.add_argument("--dry-run", action="store_true", help="完成同步和测试，但不提交或推送 GitHub")
    args = parser.parse_args()

    print("1/6 检查 Git 仓库状态...")
    ensure_publishable_repository()

    token = load_saved_token()
    if not token:
        raise RuntimeError(
            "未找到本机 Tushare token。请先运行本地平台，在 A股因子研究页面保存 token。"
        )

    print(f"2/6 从 Tushare 同步 {args.start} 至 {args.end}...")
    sync_tushare(token, args.start, args.end, DEFAULT_CODES, progress=sync_progress)

    print("3/6 校验行情、复权因子和覆盖率...")
    quality = validate_raw_snapshot()
    print(
        f"  验证通过：{quality['start']} 至 {quality['end']}，"
        f"{quality['assets']} 只股票，{quality['clean_rows']:,} 条记录。"
    )

    if snapshots_match():
        print("公开快照已经包含相同的行情数据，无需提交或重新部署。")
        return 0

    with tempfile.TemporaryDirectory(prefix="quant-seed-backup-") as folder:
        backup = Path(folder)
        for target in PUBLISH_PATHS:
            if target.exists():
                shutil.copy2(target, backup / target.name)
        try:
            print("4/6 更新版本化公开快照...")
            copy_snapshot()
            print("5/6 运行 Project 1 自动测试...")
            run_tests()
            if args.dry_run:
                restore_snapshot(backup)
                print("6/6 Dry run 完成：公开快照已恢复，未提交、未推送 GitHub。")
                return 0
        except Exception:
            restore_snapshot(backup)
            raise

    reference_date = json.loads(SEED_METADATA.read_text(encoding="utf-8"))["reference_date"]
    formatted_date = f"{reference_date[:4]}-{reference_date[4:6]}-{reference_date[6:]}"
    print("6/6 提交并推送 GitHub，等待 Streamlit 自动部署...")
    relative_paths = [str(path.relative_to(REPO_ROOT)) for path in PUBLISH_PATHS]
    if git("diff", "--cached", "--name-only", capture=True):
        raise RuntimeError("发布过程中暂存区出现了其他改动，已中止提交。")
    git("add", "--", *relative_paths)
    staged_paths = set(git("diff", "--cached", "--name-only", capture=True).splitlines())
    expected_paths = {path.replace("\\", "/") for path in relative_paths}
    if staged_paths != expected_paths:
        git("restore", "--staged", "--", *relative_paths)
        raise RuntimeError("暂存文件不符合预期，已取消本次数据文件暂存。")
    git("commit", "-m", f"Refresh Project 1 market data through {formatted_date}")
    git("push", "origin", "main")
    print(f"发布完成：公开平台将使用截至 {formatted_date} 的快照。")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except subprocess.CalledProcessError as exc:
        print(f"命令执行失败：{' '.join(exc.cmd)}", file=sys.stderr)
        raise SystemExit(exc.returncode or 1)
    except Exception as exc:
        print(f"更新失败：{exc}", file=sys.stderr)
        raise SystemExit(1)
