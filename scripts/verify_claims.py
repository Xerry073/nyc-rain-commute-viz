"""核对 README / VERIFY.md 里的每个数字是否真的在产物里（避免文档与数据不一致）。

改口径后（未校正 → 校正），这里同步校验：
- by_hour 的四序列（工作日/周末 × 晴/雨）
- rain_effect_adj（校正后的分时雨效）
- 424 站可达性全覆盖、496 站 / 1,942 条边的线网
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

D = Path("web/public/data")


def load(n):
    return json.loads((D / f"{n}.json").read_text(encoding="utf-8"))


meta = load("meta")
st = load("stations")
el = load("elasticity")["main"]
nh = load("network_hourly")
bike = load("bike")
graph = load("gtfs_graph")
lines = load("lines")
landmarks = load("landmarks")


def mean(xs):
    return sum(xs) / len(xs)


def band(values, lo, hi):
    return all(lo <= v <= hi for v in values)


rows = []
rows.append(("17 个数据文件", len(list(D.glob("*.json"))) == 17, f"{len(list(D.glob('*.json')))} 个"))
rows.append(("站点 424", meta["station_count"] == 424, meta["station_count"]))
rows.append(("线路 29", meta["line_count"] == 29, meta["line_count"]))
rows.append(("GTFS 496 站", meta["gtfs_stations"] == 496, meta["gtfs_stations"]))
rows.append(("366 天", meta["daily_days"] == 366, meta["daily_days"]))
rows.append(("异常日 29", meta["anomaly_days"] == 29, meta["anomaly_days"]))
rows.append(("回归 n=337", el["n"] == 337, el["n"]))
rows.append(("R²=0.9614", abs(el["r2"] - 0.9614) < 1e-3, f"{el['r2']:.4f}"))
rows.append(("rain_day −0.02%", abs(el["rain_day"]["pct"] + 0.02) < 0.01, f"{el['rain_day']['pct']}%"))
rows.append(("rain_day p=0.98", abs(el["rain_day"]["p"] - 0.977) < 0.01, f"p={el['rain_day']['p']}"))
rows.append(("rain_mm −0.18%", abs(el["rain_mm"]["pct"] + 0.18) < 0.01, f"{el['rain_mm']['pct']}%"))
rows.append(("rain_mm p=0.016", abs(el["rain_mm"]["p"] - 0.0157) < 0.002, f"p={el['rain_mm']['p']}"))

peak = max(nh["by_hour"], key=lambda r: r["weekday_dry"] or 0)
rows.append(("工作日峰值 17 时", peak["hour"] == 17, peak["hour"]))
rows.append(("峰值 381,211", abs(peak["weekday_dry"] - 381211) < 5, f"{peak['weekday_dry']:,.0f}"))

need_keys = {"weekday_dry", "weekday_rain", "weekend_dry", "weekend_rain"}
rows.append(("by_hour 四序列", need_keys <= set(nh["by_hour"][0].keys()), sorted(need_keys & set(nh["by_hour"][0].keys()))))
am_d = mean([r["weekday_rain"] / r["weekday_dry"] - 1 for r in nh["by_hour"] if 7 <= r["hour"] <= 9])
pm_d = mean([r["weekday_rain"] / r["weekday_dry"] - 1 for r in nh["by_hour"] if 17 <= r["hour"] <= 19])
rows.append(("按天：早 −1.14%", abs(am_d * 100 + 1.14) < 0.05, f"{am_d * 100:+.2f}%"))
rows.append(("按天：晚 −1.08%", abs(pm_d * 100 + 1.08) < 0.05, f"{pm_d * 100:+.2f}%"))

adj = nh.get("rain_effect_adj") or []
am_a = mean([r["pct"] for r in adj if 7 <= r["hour"] <= 9])
pm_a = mean([r["pct"] for r in adj if 17 <= r["hour"] <= 19])
rows.append(("校正：早 ≈0", abs(am_a) < 0.05, f"{am_a:+.2f}%"))
rows.append(("校正：晚 −2.35%", abs(pm_a + 2.35) < 0.1, f"{pm_a:+.2f}%"))

reach = [s["reach_30"] for s in st if s.get("reach_30") is not None]
rows.append(("可达 424/424", len(reach) == 424, len(reach)))
rows.append(("可达均值 179.2", abs(mean(reach) - 179.2) < 0.5, f"{mean(reach):.1f}"))
rows.append(("可达最高 327", max(reach) == 327, max(reach)))
rows.append(("可达最低 20", min(reach) == 20, min(reach)))

rows.append(("图 496 站", len(graph["stations"]) == 496, len(graph["stations"])))
rows.append(("图 1,942 边", len(graph["edges"]) == 1942, len(graph["edges"])))
rows.append(("换乘 148", len(graph["transfers"]) == 148, len(graph["transfers"])))
rows.append(("39 条分支", sum(len(ln.get("branches") or [1]) for ln in lines) == 39, sum(len(ln.get("branches") or [1]) for ln in lines)))
rows.append(("16 个枢纽", sum(1 for s in st if s.get("is_hub")) == 16, sum(1 for s in st if s.get("is_hub"))))
rows.append(("27 处地标", len(landmarks) == 27, len(landmarks)))
rows.append(("Citi Bike 2 个月", len(bike["months"]) == 2, [m["month"] for m in bike["months"]]))

od = load("od")
rows.append(("OD 工作日早 85.5 万", abs(od["amTotal"] - 854840) < 3000, f"{od['amTotal']:,.0f}"))
rows.append(("OD 工作日晚 84.8 万", abs(od["pmTotal"] - 847953) < 3000, f"{od['pmTotal']:,.0f}"))
rows.append(("OD 周六/工作日早 31.5%", abs(od["weekend"]["amRatio"] - 0.315) < 0.01, od["weekend"]["amRatio"]))
rows.append(("OD 终点核心 74.9%", abs(od["coreShare"] - 0.749) < 0.01, od["coreShare"]))
rows.append(("OD 加权雨敏 −2.34%", abs(od["riderRain"] + 2.34) < 0.05, od["riderRain"]))

storm = load("storm")
heavy = next(b for b in storm["bins"] if b["key"] == "heavy")
rows.append(("暴雨日 −9.1%", abs(heavy["pct"] + 9.1) < 0.3, f"{heavy['pct']:+.1f}%"))
rows.append(("暴雨 10 天", len(storm["events"]) == 10, len(storm["events"])))

hetero = load("hetero")
rows.append(("站点雨敏中位 −3.95%", abs(hetero["overall"]["median"] + 3.95) < 0.05, f"{hetero['overall']['median']:+.2f}%"))

ci = load("ci")
main_ci = next(m for m in ci["models"] if m["id"] == "main")
mm = next(c for c in main_ci["coefs"] if c["key"] == "rain_mm")
rows.append(("CI 每 mm −0.18%", abs(mm["pct"] + 0.18) < 0.01, f"{mm['pct']:+.2f}%"))
rows.append(("CI 区间 [−0.33,−0.04]", abs(mm["lo"] + 0.33) < 0.02 and abs(mm["hi"] + 0.04) < 0.02, f"[{mm['lo']:+.2f},{mm['hi']:+.2f}]"))

bad = []
for name, ok, value in rows:
    print(f"{'✓' if ok else '✗'} {name:<20} = {value}")
    if not ok:
        bad.append(name)

print("\n" + ("✓ README / VERIFY 的数字全部与产物一致" if not bad else f"✗ 不一致项：{bad}"))
sys.exit(1 if bad else 0)
