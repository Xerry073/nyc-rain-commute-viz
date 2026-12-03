"""高德开放平台：交通态势与路径规划（可选数据源）。

需要用户自行注册免费 key（https://lbs.amap.com），写入 .env 的 AMAP_KEY。
未配置 key 时本模块自动跳过，不影响主流程 —— 系统设计为「可降级」。
"""
from __future__ import annotations

import json
import os
import urllib.parse
from pathlib import Path

from pipeline.sources.base import Source, log_source

ENV_FILE = Path(__file__).resolve().parents[2] / ".env"


def get_key() -> str | None:
    key = os.environ.get("AMAP_KEY")
    if key:
        return key
    if ENV_FILE.exists():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            if line.strip().startswith("AMAP_KEY="):
                v = line.split("=", 1)[1].strip().strip('"').strip("'")
                if v and not v.startswith("your"):
                    return v
    return None


class AmapTraffic(Source):
    name = "amap_traffic"
    license = "高德开放平台服务条款（个人开发者免费额度）"
    note = "矩形区域实时交通态势：路况等级与速度；需 AMAP_KEY"

    def __init__(self):
        key = get_key()
        if not key:
            raise RuntimeError("未配置 AMAP_KEY，跳过高德数据源（系统进入降级模式）")
        # 深圳市中心约 5km 见方
        params = {"key": key, "level": "6",
                  "rectangle": "114.010,22.500;114.110,22.580",
                  "extensions": "all", "output": "json"}
        self.url = "https://restapi.amap.com/v3/traffic/status/rectangle?" + urllib.parse.urlencode(params)
        self.cached = False

    def fetch(self, **kw):
        try:
            return super().fetch(**kw)
        except RuntimeError as e:
            log_source({"name": self.name, "url": "amap", "status": "skipped", "note": str(e)})
            return None


def try_fetch():
    """返回 (是否成功, 数据或 None)。"""
    try:
        src = AmapTraffic()
    except RuntimeError as e:
        print(f"    [amap] {e}")
        return False, None
    data = src.fetch()
    return (data is not None), data
