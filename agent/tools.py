"""智能体工具集：对分析宽表做只读查询与统计。

每个工具都是纯函数，输入结构化、输出结构化，便于被 LLM 调用也可被规则引擎直接使用。
"""
from __future__ import annotations

import json
import statistics
from pathlib import Path

from pipeline.config import PROCESSED


def _load(name: str):
    p = PROCESSED / name
    if not p.exists():
        raise FileNotFoundError(f"缺少 {name}，请先运行 python -m pipeline.build_dataset")
    return json.loads(p.read_text(encoding="utf-8"))


WEB_DATA = Path(__file__).resolve().parents[1] / "web" / "public" / "data"


def _load_network_hourly() -> dict:
    """processed 里的分时表可能比前端产物旧（缺 rain_effect_adj / 周末晴雨拆分），
    用 web/public/data 的新字段覆盖，保证 CLI 与界面口径一致。"""
    nh = _load("network_hourly.json")
    fresh_path = WEB_DATA / "network_hourly.json"
    if fresh_path.exists():
        try:
            fresh = json.loads(fresh_path.read_text(encoding="utf-8"))
        except Exception:
            fresh = {}
        for key, value in fresh.items():
            if value:
                nh[key] = value
    return nh


def load_context() -> dict:
    """一次性载入所有分析产物，作为智能体的「数据画像」底座。"""
    return {
        "meta": _load("meta.json"),
        "stations": _load("stations.json"),
        "network_hourly": _load_network_hourly(),
        "daily": _load("daily.json"),
        "elasticity": _load("elasticity.json"),
        "bike": _load("bike.json") if (PROCESSED / "bike.json").exists() else {"months": [], "od": []},
        "matrix": _load("station_hour.json"),
    }


# ---------------------------------------------------------------- 查询工具
def top_stations(ctx: dict, by: str = "vulnerability", n: int = 5, reverse: bool = True):
    rows = [s for s in ctx["stations"] if s.get(by) is not None]
    return sorted(rows, key=lambda s: s[by], reverse=reverse)[:n]


def station_by_name(ctx: dict, name: str):
    for s in ctx["stations"]:
        if name and (name in (s.get("name") or "")):
            return s
    return None


def peak_hours(ctx: dict, top: int = 2):
    bh = ctx["network_hourly"]["by_hour"]
    wd = sorted(((r["hour"], r["weekday_dry"] or 0) for r in bh), key=lambda x: -x[1])
    return wd[:top]


def rain_effect_by_hour(ctx: dict):
    return ctx["network_hourly"].get("rain_effect") or []


def rain_elasticity(ctx: dict, include_anomaly: bool = False):
    key = "with_anomaly" if include_anomaly else "main"
    return ctx["elasticity"].get(key, {})


def borough_summary(ctx: dict) -> list[dict]:
    acc: dict[str, dict] = {}
    for s in ctx["stations"]:
        b = s.get("borough") or "?"
        a = acc.setdefault(b, {"borough": b, "n": 0, "avg_daily": 0.0, "vuln": 0.0, "rain": []})
        a["n"] += 1
        a["avg_daily"] += s.get("avg_daily") or 0
        a["vuln"] += s.get("vulnerability") or 0
        if s.get("rain_pct") is not None:
            a["rain"].append(s["rain_pct"])
    out = []
    for a in acc.values():
        out.append({
            "borough": a["borough"],
            "stations": a["n"],
            "avg_daily_total": round(a["avg_daily"]),
            "vuln_mean": round(a["vuln"] / a["n"], 4),
            "rain_mean_pct": round(statistics.mean(a["rain"]), 2) if a["rain"] else None,
        })
    return sorted(out, key=lambda x: -x["avg_daily_total"])


def bike_leaders(ctx: dict, n: int = 5):
    rows = [s for s in ctx["stations"] if s.get("bike_ratio")]
    return sorted(rows, key=lambda s: -s["bike_ratio"])[:n]


def quantile(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    vs = sorted(values)
    i = min(len(vs) - 1, max(0, int(round((len(vs) - 1) * q))))
    return vs[i]
