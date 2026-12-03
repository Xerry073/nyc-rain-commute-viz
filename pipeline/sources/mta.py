"""MTA Subway Hourly Ridership 抽取（Socrata 服务端聚合）。

口径严格遵守 data/CLEANING_RULES.md：
- 仅 transit_mode = 'subway'
- ridership 求和为主指标，transfers 单独成列
- 按月分批聚合，避免单次查询超时
"""
from __future__ import annotations

from pipeline.config import MTA_DATASET, MTA_DOMAIN, MTA_MODE, YEAR
from pipeline.sources.socrata import Socrata

api = Socrata(MTA_DOMAIN, MTA_DATASET, "mta")

MODE_FILTER = f"transit_mode = '{MTA_MODE}'"


def month_window(year: int, month: int) -> tuple[str, str]:
    start = f"{year}-{month:02d}-01T00:00:00"
    ny, nm = (year + 1, 1) if month == 12 else (year, month + 1)
    return start, f"{ny}-{nm:02d}-01T00:00:00"


def _where(year: int, month: int, extra: str = "") -> str:
    a, b = month_window(year, month)
    w = f"transit_timestamp >= '{a}' AND transit_timestamp < '{b}' AND {MODE_FILTER}"
    return f"{w} AND {extra}" if extra else w


# ---------------------------------------------------------------- L1 站点表
def fetch_stations(force: bool = False):
    def prod():
        rows = api.get(**{
            "$select": "station_complex_id, station_complex, borough, latitude, longitude",
            "$where": _where(YEAR, 6, "transit_timestamp >= '2024-06-03T00:00:00' "
                                      "AND transit_timestamp < '2024-06-04T00:00:00'"),
            "$limit": 50000,
        })
        seen: dict[str, dict] = {}
        for r in rows:
            seen.setdefault(r["station_complex_id"], r)
        return list(seen.values())

    return api.cached("stations", prod, force=force)


# ---------------------------------------------------------------- L2 站 × 日
# 实测：整月 GROUP BY 在无 app token 时会被 Socrata 限流（连续 TimeoutError）。
# 拆成半月区间，单次负载减半；同时去掉代价高的 count(*)，只保留两个 sum。
def fetch_station_daily_range(start: str, end: str, force: bool = False):
    key = f"station_daily_{start.replace('-', '')}"

    def prod():
        return api.get(**{
            "$select": "station_complex_id, date_trunc_ymd(transit_timestamp) as d, "
                       "sum(ridership) as r, sum(transfers) as t",
            "$where": f"transit_timestamp >= '{start}T00:00:00' AND "
                      f"transit_timestamp < '{end}T00:00:00' AND {MODE_FILTER}",
            "$group": "station_complex_id, d",
            "$limit": 40000,
        })

    return api.cached(key, prod, force=force)


def chunk_ranges(year: int, chunk_days: int = 3):
    """把一年切成 N 天一片。实测：1 天≈1.7s，3 天≈2.5s，半月则超时。

    瓶颈在单次扫描的行数，不在分组本身。3 天是耗时与请求数的折中：
    约 122 次请求、每次 2–3 秒，全程 ~7 分钟且可断点续跑（按分片缓存）。
    """
    from datetime import date, timedelta

    d = date(year, 1, 1)
    out = []
    while d.year == year:
        e = d + timedelta(days=chunk_days)
        out.append((d.isoformat(), e.isoformat()))
        d = e
    return out


def fetch_station_hour_day(day: str, force: bool = False):
    """单日的 站×小时（424×24 行）。逐日取再本地求和，避开大窗口超时。"""
    from datetime import date, timedelta

    end = (date.fromisoformat(day) + timedelta(days=1)).isoformat()
    key = f"station_hour_{day.replace('-', '')}"

    def prod():
        return api.get(**{
            "$select": "station_complex_id, date_extract_hh(transit_timestamp) as hh, "
                       "sum(ridership) as r",
            "$where": f"transit_timestamp >= '{day}T00:00:00' AND "
                      f"transit_timestamp < '{end}T00:00:00' AND {MODE_FILTER}",
            "$group": "station_complex_id, hh",
            "$limit": 20000,
        })

    return api.cached(key, prod, force=force)


# ---------------------------------------------------------------- L3 站 × 小时
# 整月分组的代价过高（实测超时），改为取 4 个代表性周（四季各一周）：
# 站点×小时的日内曲线在周内是稳定的，用代表性周估「典型日曲线」统计上足够，
# 而全年季节差异由 L2/L4 的全年数据承担。此设计写进论文 3.3 节。
STATION_HOUR_WEEKS = [
    ("2024-03-04", "2024-03-11"),
    ("2024-06-03", "2024-06-10"),
    ("2024-09-02", "2024-09-09"),
    ("2024-12-02", "2024-12-09"),
]


def fetch_station_hour(start: str, end: str, force: bool = False):
    key = f"station_hour_{start.replace('-', '')}"

    def prod():
        return api.get(**{
            "$select": "station_complex_id, date_extract_hh(transit_timestamp) as hh, "
                       "sum(ridership) as r, count(*) as n",
            "$where": f"transit_timestamp >= '{start}T00:00:00' AND "
                      f"transit_timestamp < '{end}T00:00:00' AND {MODE_FILTER}",
            "$group": "station_complex_id, hh",
            "$limit": 30000,
        })

    return api.cached(key, prod, force=force)


# ---------------------------------------------------------------- L4 全网 × 日 × 时
def fetch_network_hourly(year: int, month: int, force: bool = False):
    def prod():
        return api.get(**{
            "$select": "date_trunc_ymd(transit_timestamp) as d, "
                       "date_extract_hh(transit_timestamp) as hh, "
                       "sum(ridership) as r, sum(transfers) as t",
            "$where": _where(year, month),
            "$group": "d, hh",
            "$limit": 30000,
        })

    return api.cached(f"network_hourly_{year}{month:02d}", prod, force=force)


# ---------------------------------------------------------------- 体量探查
def count_rows(year: int, month: int) -> dict:
    rows = api.get(**{
        "$select": "count(*) as n, min(transit_timestamp) as t0, max(transit_timestamp) as t1",
        "$where": _where(year, month),
    })
    return rows[0] if rows else {}
