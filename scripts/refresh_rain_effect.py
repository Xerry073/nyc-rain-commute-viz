"""只重算 network_hourly.json 的两个雨效字段，不跑全量 build_dataset。

用途：修正「未校正 / 已校正」两套分时雨效口径，并把结果回写 web 产物。
全量重建仍然用 `python -m pipeline.build_dataset`（本脚本与其算法一致）。
"""
from __future__ import annotations

import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from pipeline import features as F  # noqa: E402


def main() -> None:
    net: dict[str, dict[int, float]] = {}
    for path in sorted(glob.glob(os.path.join(ROOT, "data", "raw", "mta__network_hourly_*.json"))):
        for row in json.load(open(path, encoding="utf-8")):
            d, h = row["d"][:10], int(row["hh"])
            net.setdefault(d, {})[h] = net.get(d, {}).get(h, 0.0) + float(row["r"])

    meteo = json.load(open(os.path.join(ROOT, "data", "raw", "meteo_year.json"), encoding="utf-8"))["hourly"]
    w_hour: dict[str, dict[int, dict]] = {}
    for t, p in zip(meteo["time"], meteo["precipitation"]):
        w_hour.setdefault(t[:10], {})[int(t[11:13])] = {"rain_mm": p or 0.0}

    daily = json.load(open(os.path.join(ROOT, "web", "public", "data", "daily.json"), encoding="utf-8"))
    flags = {row["date"]: {"is_anomaly": bool(row.get("is_anomaly")),
                           "anomaly_reason": row.get("anomaly_reason")} for row in daily}

    naive = F.hourly_rain_effect(net, w_hour)
    adj = F.hourly_rain_effect_adjusted(net, w_hour, flags)

    path = os.path.join(ROOT, "web", "public", "data", "network_hourly.json")
    data = json.load(open(path, encoding="utf-8"))
    data["rain_effect"] = naive
    data["rain_effect_adj"] = adj
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, separators=(",", ":"))

    def ampm(rows: list[dict], key: str) -> tuple[float, float]:
        m = {r["hour"]: r[key] for r in rows if r.get(key) is not None}
        am = sum(m[h] for h in (7, 8, 9)) / 3
        pm = sum(m[h] for h in (17, 18, 19)) / 3
        return am, pm

    for name, rows in (("未校正(全部日)", naive), ("已校正(工作日/非异常)", adj)):
        am, pm = ampm(rows, "pct")
        print(f"{name}: AM {am:+.2f}%  PM {pm:+.2f}%  比值 {am / pm:.2f}")
    am2, pm2 = ampm(adj, "pct_month")
    print(f"已校正+月份分层: AM {am2:+.2f}%  PM {pm2:+.2f}%  比值 {am2 / pm2:.2f}")
    print(f"已写入 {os.path.relpath(path, ROOT)}：rain_effect={len(naive)} 项，rain_effect_adj={len(adj)} 项")


if __name__ == "__main__":
    main()
