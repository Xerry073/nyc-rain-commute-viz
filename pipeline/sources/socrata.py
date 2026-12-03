"""Socrata 数据集客户端：分页、重试、落盘缓存、溯源登记。

只做「取数」这一件事，聚合逻辑留给调用方，便于在论文里逐条说明口径。
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from pipeline.config import RAW
from pipeline.sources.base import log_source

UA = "Mozilla/5.0 (compatible; dsh-course-project/1.0; academic use)"


class Socrata:
    def __init__(self, domain: str, dataset: str, name: str):
        self.domain = domain
        self.dataset = dataset
        self.name = name
        self.base = f"https://{domain}/resource/{dataset}.json"

    def _url(self, **params) -> str:
        return self.base + "?" + urllib.parse.urlencode(params)

    def get(self, timeout: int = 180, retries: int = 4, **params) -> list[dict]:
        url = self._url(**params)
        last: Exception | None = None
        for attempt in range(1, retries + 1):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": UA})
                with urllib.request.urlopen(req, timeout=timeout) as r:
                    return json.loads(r.read())
            except urllib.error.HTTPError as e:
                last = e
                # 429 限流 / 5xx 服务端问题才值得重试
                if e.code in (429, 500, 502, 503, 504):
                    wait = 5 * attempt
                    print(f"      [{self.name}] HTTP {e.code}，{wait}s 后重试 ({attempt}/{retries})")
                    time.sleep(wait)
                    continue
                raise
            except Exception as e:  # noqa: BLE001 — 超时等网络问题
                last = e
                wait = 5 * attempt
                print(f"      [{self.name}] {type(e).__name__}，{wait}s 后重试 ({attempt}/{retries})")
                time.sleep(wait)
        raise RuntimeError(f"{self.name} 取数失败: {last}")

    def cached(self, key: str, producer, *, force: bool = False):
        """按 key 缓存聚合结果；force=True 时重新取数。"""
        path: Path = RAW / f"{self.name}__{key}.json"
        if path.exists() and not force:
            return json.loads(path.read_text(encoding="utf-8"))
        data = producer()
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        log_source({
            "name": f"{self.name}__{key}",
            "url": self.base,
            "license": "NY Open Data / NYC MTA（公开数据）",
            "note": f"聚合层 {key}；{len(data)} 行",
            "raw_file": path.name,
            "status": "ok",
        })
        return data
