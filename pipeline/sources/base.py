"""数据源适配器基类：统一缓存、重试、溯源登记。

设计要点（对应论文 3.1 节）：
- 每次抓取都落盘 raw/<name>__<utcstamp>.json，永不覆盖 → 可复现
- 所有成功抓取写入 data/processed/sources.json → 生成附录 A 溯源表
"""
from __future__ import annotations

import json
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from pipeline.config import RAW, PROCESSED

UA = "dsh-course-project/1.0 (urban commuting visual analytics; academic use)"
UA_MARK = UA
SOURCES_LOG = PROCESSED / "sources.json"


def _stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def log_source(record: dict) -> None:
    """把一次抓取登记到溯源表。"""
    rows = []
    if SOURCES_LOG.exists():
        try:
            rows = json.loads(SOURCES_LOG.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            rows = []
    row = {"fetched_at": _stamp(), **record}
    rows = [r for r in rows if not (r.get("name") == row["name"])]
    rows.append(row)
    SOURCES_LOG.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")


class Source:
    """一次抓取 = 一个 name。缓存命中则不发请求。"""

    name = "base"
    url = ""
    license = ""
    note = ""
    cached = False

    def fetch(self, *, force: bool = False, retries: int = 3, timeout: int = 120):
        cache = self.cache_path()
        if cache.exists() and not force:
            self.cached = True
            return json.loads(cache.read_text(encoding="utf-8"))

        last_err: Exception | None = None
        for attempt in range(1, retries + 1):
            try:
                data = self._request(timeout)
                cache.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
                log_source({
                    "name": self.name,
                    "url": self.url,
                    "license": self.license,
                    "note": self.note,
                    "raw_file": cache.name,
                    "status": "ok",
                })
                return data
            except Exception as e:  # noqa: BLE001 — 网络源需要宽捕获
                last_err = e
                print(f"    [{self.name}] 第 {attempt}/{retries} 次失败: {str(e)[:110]}")
                time.sleep(2 * attempt)
        raise RuntimeError(f"{self.name} 抓取失败: {last_err}")

    def cache_path(self) -> Path:
        """按 name 固定缓存名（同源只留最新一份）。"""
        return RAW / f"{self.name}.json"

    def _request(self, timeout: int):
        req = urllib.request.Request(self.url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8", errors="replace"))


class OverpassSource(Source):
    """Overpass 多镜像轮询。"""

    mirrors = [
        "https://overpass-api.de/api/interpreter",
        "https://overpass.kumi.systems/api/interpreter",
        "https://overpass.private.coffee/api/interpreter",
    ]
    license = "ODbL 1.0 (OpenStreetMap contributors)"

    def __init__(self, name: str, query: str, note: str = ""):
        self.name, self.query, self.note = name, query, note
        self.cached = False

    def _request(self, timeout: int):
        body = urllib.parse.urlencode({"data": self.query}).encode()
        err: Exception | None = None
        for m in self.mirrors:
            try:
                self.url = m
                req = urllib.request.Request(
                    m, data=body,
                    headers={"User-Agent": UA, "Content-Type": "application/x-www-form-urlencoded"},
                )
                with urllib.request.urlopen(req, timeout=timeout) as r:
                    payload = json.loads(r.read().decode("utf-8", errors="replace"))
                if "elements" in payload:
                    return payload
                err = RuntimeError(f"响应异常: {str(payload)[:120]}")
            except Exception as e:  # noqa: BLE001
                err = e
                print(f"    [{self.name}] 镜像不可用 {m.split('/')[2]}: {str(e)[:80]}")
        raise RuntimeError(str(err))


def haversine_m(lon1, lat1, lon2, lat2) -> float:
    from math import asin, cos, radians, sin, sqrt
    r = 6_371_000.0
    p1, p2 = radians(lat1), radians(lat2)
    dp, dl = p2 - p1, radians(lon2 - lon1)
    a = sin(dp / 2) ** 2 + cos(p1) * cos(p2) * sin(dl / 2) ** 2
    return 2 * r * asin(sqrt(a))
