"""第四轮：盘点 2024 年 Citi Bike 月度文件体积、下载并解剖 GTFS、抽取 MTA 站点元数据。"""
from __future__ import annotations

import io
import json
import re
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

RAW = Path("data/raw")
RAW.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (compatible; course-project/1.0)"}


def get(url, timeout=120):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


print("=" * 76)
print(" 1. Citi Bike 2024 各月文件体积")
print("=" * 76)
total = 0
months = []
for m in range(1, 13):
    prefix = f"2024{m:02d}"
    try:
        b = get(f"https://tripdata.s3.amazonaws.com/?list-type=2&prefix={prefix}&max-keys=10")
        txt = b.decode("utf-8", "replace")
        keys = re.findall(r"<Key>([^<]+)</Key>", txt)
        sizes = re.findall(r"<Size>(\d+)</Size>", txt)
        for k, s in zip(keys, sizes):
            mb = int(s) / 1024 / 1024
            total += mb
            months.append((k, mb))
            print(f"   {k:<44} {mb:>8.1f} MB")
    except Exception as e:  # noqa: BLE001
        print(f"   {prefix}: 失败 {str(e)[:60]}")
print(f"\n   2024 全年合计 ≈ {total / 1024:.2f} GB")


print("\n" + "=" * 76)
print(" 2. MTA GTFS 解剖")
print("=" * 76)
gtfs_path = RAW / "gtfs_subway.zip"
if not gtfs_path.exists():
    b = get("http://web.mta.info/developers/data/nyct/subway/google_transit.zip")
    gtfs_path.write_bytes(b)
    print(f"   已下载 {len(b) / 1024 / 1024:.2f} MB → {gtfs_path}")

with zipfile.ZipFile(gtfs_path) as z:
    items = [(i.filename, i.file_size) for i in z.infolist() if i.filename.endswith(".txt")]
    print(f"   含 {len(items)} 个表：")
    for n, s in sorted(items, key=lambda x: -x[1])[:12]:
        print(f"     {n:<24} {s / 1024:>9.1f} KB")

    def head(name, n=3):
        with z.open(name) as f:
            lines = io.TextIOWrapper(f, encoding="utf-8-sig").read().splitlines()
        return lines[0], lines[1 : n + 1], len(lines) - 1

    for t in ["stops.txt", "routes.txt", "trips.txt", "stop_times.txt"]:
        try:
            h, rows, cnt = head(t)
            print(f"\n   {t}  ({cnt:,} 行)")
            print(f"     列: {h}")
            for r in rows:
                print(f"     · {r[:150]}")
        except KeyError:
            print(f"   {t}: 不存在")


print("\n" + "=" * 76)
print(" 3. MTA 2024 站点元数据（真实经纬度 / borough）")
print("=" * 76)
params = {
    "$select": "station_complex_id, station_complex, borough, latitude, longitude",
    "$group": "station_complex_id, station_complex, borough, latitude, longitude",
    "$limit": 600,
}
url = "https://data.ny.gov/resource/wujg-7c2s.json?" + urllib.parse.urlencode(params)
rows = json.loads(get(url))
print(f"   站点数 = {len(rows)}")
for r in rows[:6]:
    print(f"     {r.get('station_complex_id'):<12} {r.get('station_complex','')[:40]:<42} "
          f"{r.get('borough'):<12} {r.get('latitude')}, {r.get('longitude')}")
boroughs = {}
for r in rows:
    boroughs[r.get("borough")] = boroughs.get(r.get("borough"), 0) + 1
print(f"   borough 分布: {boroughs}")
Path("data/raw/mta_stations.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
print("   已保存 data/raw/mta_stations.json")
