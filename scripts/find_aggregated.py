"""查找 data.ny.gov 上是否有「站级日客流」的预聚合数据集，避免自己 GROUP BY。"""
from __future__ import annotations

import json
import urllib.parse
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (compatible; course-project/1.0)"}


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return json.loads(r.read())


QUERIES = ["subway ridership", "station ridership", "ridership station daily",
           "mta subway", "turnstile"]

for q in QUERIES:
    url = "https://data.ny.gov/api/views.json?" + urllib.parse.urlencode(
        {"limit": 40, "q": q, "only": "dataset"})
    try:
        rows = get(url)
    except Exception as e:  # noqa: BLE001
        print(f"\n[{q}] FAIL {str(e)[:80]}")
        continue
    print(f"\n=== 查询「{q}」→ {len(rows)} 条 ===")
    for r in rows:
        name = r.get("name", "")
        if any(k in name.lower() for k in ("ridership", "turnstile", "subway", "station")):
            print(f"  {r.get('id')}  {name[:74]}")
            desc = (r.get("description") or "").replace("\n", " ")[:130]
            if desc:
                print(f"        {desc}")
