"""Citi Bike 月度行程数据：下载 + 流式聚合。

决策 E 的过滤规则在此实现：
- 剔除 < 60 秒（换车/测试）与 > 3 小时（未归还）的行程
- 剔除起终点坐标缺失的记录
- 剔除维修/测试站（站名含 TEST / WAREHOUSE / Depot）

不做单条行程入库，只保留聚合结果（站点客流、OD 对、小时曲线），
避免 1.5 GB 原始数据进入仓库。
"""
from __future__ import annotations

import csv
import io
import json
import urllib.request
import zipfile
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

from pipeline.config import CITIBIKE_MAX_SECONDS, CITIBIKE_MIN_SECONDS, CITY, PROCESSED, RAW
from pipeline.sources.base import UA, haversine_m, log_source

URL = "https://tripdata.s3.amazonaws.com/{month}-citibike-tripdata.zip"
BAD_STATION_TOKENS = ("TEST", "WAREHOUSE", "DEPOT", "DEPOT ")


def zip_path(month: str) -> Path:
    return RAW / f"citibike_{month}.zip"


def download(month: str, force: bool = False) -> Path:
    p = zip_path(month)
    if p.exists() and not force and p.stat().st_size > 10_000_000:
        print(f"    [cache] {p.name}  {p.stat().st_size / 1024 / 1024:.1f} MB")
        return p
    url = URL.format(month=month)
    print(f"    [down] {url}")
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=300) as r, open(p, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        done = 0
        while True:
            chunk = r.read(1024 * 1024)
            if not chunk:
                break
            f.write(chunk)
            done += len(chunk)
            if total and done % (64 * 1024 * 1024) < 1024 * 1024:
                print(f"        {done / 1024 / 1024:>7.0f} / {total / 1024 / 1024:.0f} MB")
    log_source({
        "name": f"citibike_{month}", "url": url,
        "license": "Citi Bike / Lyft 公开行程数据（NYC Bike Share）",
        "note": f"月度行程明细 {p.stat().st_size / 1024 / 1024:.0f} MB",
        "raw_file": p.name, "status": "ok",
    })
    return p


def _bad(name: str) -> bool:
    n = (name or "").upper()
    return any(t in n for t in BAD_STATION_TOKENS)


def aggregate(month: str, force: bool = False) -> dict:
    out_path = PROCESSED / f"citibike_{month}.json"
    if out_path.exists() and not force:
        return json.loads(out_path.read_text(encoding="utf-8"))

    p = download(month, force=force)
    stations: dict[str, dict] = {}
    hourly = Counter()
    weekday_hourly = Counter()
    od = Counter()
    member = Counter()
    rideable = Counter()
    dur_sum = 0.0
    dist_sum = 0.0
    kept = 0
    dropped = Counter()

    zf = zipfile.ZipFile(p)
    members = [n for n in zf.namelist() if n.lower().endswith(".csv")]
    print(f"    [read] {len(members)} 个 CSV：{members[:3]}")

    for name in members:
        with zf.open(name) as f:
            reader = csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig", newline=""))
            for row in reader:
                s_name = (row.get("start_station_name") or "").strip()
                e_name = (row.get("end_station_name") or "").strip()
                if _bad(s_name) or _bad(e_name):
                    dropped["bad_station"] += 1
                    continue

                try:
                    t0 = datetime.fromisoformat(row["started_at"].replace("Z", ""))
                    t1 = datetime.fromisoformat(row["ended_at"].replace("Z", ""))
                    secs = (t1 - t0).total_seconds()
                except Exception:  # noqa: BLE001
                    dropped["bad_time"] += 1
                    continue

                if secs < CITIBIKE_MIN_SECONDS:
                    dropped["too_short"] += 1
                    continue
                if secs > CITIBIKE_MAX_SECONDS:
                    dropped["too_long"] += 1
                    continue

                try:
                    slat, slon = float(row["start_lat"]), float(row["start_lng"])
                    elat, elon = float(row["end_lat"]), float(row["end_lng"])
                except (TypeError, ValueError):
                    dropped["bad_coord"] += 1
                    continue
                if (slat == 0 and slon == 0) or (elat == 0 and elon == 0):
                    dropped["bad_coord"] += 1
                    continue

                sid = row.get("start_station_id") or s_name
                eid = row.get("end_station_id") or e_name
                kept += 1
                dur_sum += secs
                dist_sum += haversine_m(slon, slat, elon, elat)

                st = stations.get(sid)
                if st is None:
                    stations[sid] = st = {"id": sid, "name": s_name, "lon": slon,
                                          "lat": slat, "starts": 0, "ends": 0,
                                          "member": 0, "casual": 0, "ebike": 0}
                st["starts"] += 1
                if row.get("rideable_type") == "electric_bike":
                    st["ebike"] += 1
                if row.get("member_casual") == "member":
                    st["member"] += 1
                    member["member"] += 1
                else:
                    st["casual"] += 1
                    member["casual"] += 1

                en = stations.get(eid)
                if en is None:
                    stations[eid] = en = {"id": eid, "name": e_name, "lon": elon,
                                          "lat": elat, "starts": 0, "ends": 0,
                                          "member": 0, "casual": 0, "ebike": 0}
                en["ends"] += 1

                hh = t0.hour
                hourly[hh] += 1
                if t0.weekday() < 5:
                    weekday_hourly[hh] += 1
                od[(sid, eid)] += 1
                rideable[row.get("rideable_type") or "unknown"] += 1

    result = {
        "month": month,
        "kept": kept,
        "dropped": dict(dropped),
        "avg_duration_min": round(dur_sum / kept / 60, 1) if kept else None,
        "avg_distance_m": round(dist_sum / kept, 0) if kept else None,
        "hourly": [{"hour": h, "trips": hourly.get(h, 0),
                    "weekday_trips": weekday_hourly.get(h, 0)} for h in range(24)],
        "member_split": dict(member),
        "rideable": dict(rideable),
        "stations": sorted(stations.values(), key=lambda s: -s["starts"]),
        "od_top": [{"a": a, "b": b, "n": n} for (a, b), n in od.most_common(4000)],
    }
    out_path.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    print(f"    [ok] {month}: 保留 {kept:,} 行程，剔除 {dict(dropped)}，"
          f"站点 {len(stations)}，OD 对 {len(od):,} → {out_path.name}")
    return result


if __name__ == "__main__":
    from pipeline.config import CITIBIKE_MONTHS

    for m in CITIBIKE_MONTHS:
        print(f"\n=== Citi Bike {m} ===")
        aggregate(m)
