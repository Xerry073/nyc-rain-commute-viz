"""前端静态自检：括号配对 + import 符号是否真实存在。

沙箱无法编译 JSX（esbuild 需要命名管道），所以用这个脚本兜住最常见的两类低级错误：
1. 括号/引号不配对导致解析失败
2. import 了某个模块里并不存在的导出
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path("web/src")
problems: list[str] = []


def strip_noise(src: str) -> str:
    """去掉注释与字符串内容，避免里面的括号干扰配对判断。"""
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    src = re.sub(r"^\s*//.*$", "", src, flags=re.M)
    src = re.sub(r"`(?:\\.|[^`\\])*`", "``", src, flags=re.S)
    src = re.sub(r"'(?:\\.|[^'\\])*'", "''", src)
    src = re.sub(r'"(?:\\.|[^"\\])*"', '""', src)
    return src


def check_balance(path: Path) -> None:
    src = strip_noise(path.read_text(encoding="utf-8"))
    pairs = {")": "(", "]": "[", "}": "{"}
    stack: list[tuple[str, int]] = []
    for i, ch in enumerate(src):
        if ch in "([{":
            stack.append((ch, i))
        elif ch in pairs:
            if not stack or stack[-1][0] != pairs[ch]:
                line = src[:i].count("\n") + 1
                problems.append(f"{path}:{line} 括号不匹配（多余 {ch}）")
                return
            stack.pop()
    if stack:
        ch, i = stack[-1]
        line = src[:i].count("\n") + 1
        problems.append(f"{path}:{line} 括号未闭合（{ch}）")


EXPORT_RE = re.compile(r"export\s+(?:const|function|let|class)\s+([A-Za-z_$][\w$]*)")
EXPORT_LIST_RE = re.compile(r"export\s*\{([^}]*)\}")
IMPORT_RE = re.compile(r"import\s+(?:[A-Za-z_$][\w$]*\s*,\s*)?\{([^}]*)\}\s*from\s*['\"]([^'\"]+)['\"]")


def exports_of(path: Path) -> set[str]:
    src = path.read_text(encoding="utf-8")
    names = set(EXPORT_RE.findall(src))
    for block in EXPORT_LIST_RE.findall(src):
        for part in block.split(","):
            part = part.strip()
            if not part:
                continue
            names.add(part.split(" as ")[-1].strip())
    if re.search(r"export\s+default", src):
        names.add("default")
    return names


def check_imports(path: Path) -> None:
    src = path.read_text(encoding="utf-8")
    for spec, mod in IMPORT_RE.findall(src):
        if not mod.startswith("."):
            continue
        target = (path.parent / mod).resolve()
        if not target.exists():
            problems.append(f"{path} 引用的模块不存在: {mod}")
            continue
        have = exports_of(target)
        for name in [s.strip() for s in spec.split(",") if s.strip()]:
            name = name.split(" as ")[0].strip()
            if name and name not in have:
                problems.append(f"{path} 从 {mod} 导入 `{name}`，但该模块未导出")


files = sorted(list(ROOT.rglob("*.jsx")) + list(ROOT.rglob("*.js")))
print(f"检查 {len(files)} 个前端文件\n")
for f in files:
    check_balance(f)
    check_imports(f)

# 数据文件是否齐备
data_dir = Path("web/public/data")
need = ["meta", "stations", "cells", "lines", "network_hourly", "station_hour",
        "daily", "elasticity", "bike", "landmarks", "gtfs_graph"]
missing = [n for n in need if not (data_dir / f"{n}.json").exists()]
print(f"数据文件：{len(need) - len(missing)}/{len(need)} 就绪" +
      (f"，缺 {missing}" if missing else ""))

if problems:
    print(f"\n发现 {len(problems)} 个问题：")
    for p in problems:
        print("  ✗ " + p)
else:
    print("\n✓ 括号配对与 import 符号检查全部通过")
