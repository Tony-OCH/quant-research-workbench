"""Verify the Project 3 submission manifest and frozen data hashes."""
from __future__ import annotations

import hashlib
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ARCHIVE = ROOT / "output" / "p3_submission.zip"


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def verify_manifest() -> list[str]:
    problems = []
    if not ARCHIVE.exists():
        return [f"缺少 {ARCHIVE}"]
    with zipfile.ZipFile(ARCHIVE) as archive:
        names = set(archive.namelist())
        if "MANIFEST.json" not in names:
            return ["压缩包缺少 MANIFEST.json"]
        manifest = json.loads(archive.read("MANIFEST.json"))
        for item in manifest["files"]:
            if item["path"] not in names:
                problems.append(f"清单文件不存在：{item['path']}")
                continue
            digest = sha256_bytes(archive.read(item["path"]))
            if digest != item["sha256"]:
                problems.append(f"哈希不一致：{item['path']}")
    return problems


def verify_frozen_data() -> list[str]:
    problems = []
    basic = ROOT / "data" / "seed" / "daily_basic.csv"
    metadata = ROOT / "data" / "seed" / "daily_basic_metadata.json"
    if basic.exists() and metadata.exists():
        expected = json.loads(metadata.read_text(encoding="utf-8")).get("sha256")
        digest = hashlib.sha256(basic.read_bytes()).hexdigest()
        if expected and digest != expected:
            problems.append("daily_basic.csv 与元数据哈希不一致")
    return problems


def main() -> None:
    problems = verify_manifest() + verify_frozen_data()
    if problems:
        print("VERIFY FAILED")
        for problem in problems:
            print(" -", problem)
        sys.exit(1)
    with zipfile.ZipFile(ARCHIVE) as archive:
        manifest = json.loads(archive.read("MANIFEST.json"))
    print(f"VERIFY OK：{ARCHIVE.name}，{len(manifest['files'])} 个文件，哈希全部一致。")


if __name__ == "__main__":
    main()
