"""把便携版 Node.js 装进项目内的 .tools/node（无需管理员、不改系统 PATH）。

用途：让前端无需在系统里安装 Node 也能启动。
"""
from __future__ import annotations

import json
import shutil
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / ".tools"
DEST = TOOLS / "node"
UA = {"User-Agent": "Mozilla/5.0"}


def get(url: str, timeout: int = 120) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


def main() -> int:
    import sys

    TOOLS.mkdir(exist_ok=True)
    # 默认装 Node 22（LTS），因为它与 Vite 5 的组合经过最广泛验证；
    # 最新的 Node 26 虽然也是 LTS，但与 Vite 5 / esbuild 0.21 的组合缺少实践检验。
    series = "22"
    for i, a in enumerate(sys.argv):
        if a == "--series" and i + 1 < len(sys.argv):
            series = sys.argv[i + 1]

    print(f"1) 查询 Node.js v{series} 的最新版本…")
    index = json.loads(get("https://nodejs.org/dist/index.json"))
    cand = [x for x in index if x["version"].startswith(f"v{series}.")]
    if not cand:
        print(f"   没有找到 v{series}.x")
        return 1
    ver = cand[0]["version"]
    print(f"   选定 {ver}")

    if (DEST / "node.exe").exists():
        print(f"   已存在 .tools/node/node.exe，先删除旧版本")
        shutil.rmtree(DEST, ignore_errors=True)

    name = f"node-{ver}-win-x64"
    url = f"https://nodejs.org/dist/{ver}/{name}.zip"
    print(f"2) 下载 {url}")
    data = get(url, timeout=300)
    print(f"   已下载 {len(data) / 1024 / 1024:.1f} MB")

    zip_path = TOOLS / f"{name}.zip"
    zip_path.write_bytes(data)

    print("3) 解压…")
    with zipfile.ZipFile(zip_path) as z:
        for item in z.infolist():
            parts = item.filename.split("/", 1)
            if len(parts) < 2 or not parts[1]:
                continue
            target = DEST / parts[1]
            if item.is_dir():
                target.mkdir(parents=True, exist_ok=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                with z.open(item) as src, open(target, "wb") as dst:
                    shutil.copyfileobj(src, dst)
    zip_path.unlink()
    print(f"   解压到 {DEST}")

    print("4) 校验")
    for exe in ("node.exe", "npm.cmd"):
        p = DEST / exe
        print(f"   {'OK ' if p.exists() else '缺失'} {p}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
