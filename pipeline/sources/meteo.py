"""Open-Meteo 逐小时气象（免 API key）。

许可：CC BY 4.0 / Open-Meteo.com；底层为 ERA5 再分析（历史）与 GFS/IFS（预报）。
决策 I/J：降水与降雪分列保留，降水 ≥0.1mm 记为「有降水」。
"""
from __future__ import annotations

import urllib.parse
from datetime import date, timedelta

from pipeline.config import CITY, WEATHER_VARS, YEAR
from pipeline.sources.base import Source


def _query(base: str, start: str, end: str, hourly=None) -> str:
    lon, lat = CITY["center"]
    params = {
        "latitude": f"{lat:.4f}",
        "longitude": f"{lon:.4f}",
        "start_date": start,
        "end_date": end,
        "hourly": ",".join(hourly or WEATHER_VARS),
        "timezone": CITY["timezone"],
        "wind_speed_unit": "ms",
        "precipitation_unit": "mm",
    }
    return f"{base}?{urllib.parse.urlencode(params)}"


class YearWeather(Source):
    """研究年份的完整逐小时气象（历史再分析）。"""

    name = "meteo_year"
    license = "CC BY 4.0 / Open-Meteo.com (ERA5)"
    note = "逐小时气温、降水、降雪、湿度、风速；用于降雨弹性回归与异常天气判定"

    def __init__(self, year: int = YEAR):
        self.start = f"{year}-01-01"
        self.end = f"{year}-12-31"
        self.url = _query("https://archive-api.open-meteo.com/v1/archive", self.start, self.end)
        self.cached = False


class ForecastWeather(Source):
    name = "meteo_forecast"
    license = "CC BY 4.0 / Open-Meteo.com"
    note = "未来 7 天预报；用于「今天要不要提前出门」的实时建议"

    def __init__(self):
        today = date.today()
        self.url = _query("https://api.open-meteo.com/v1/forecast",
                          today.isoformat(), (today + timedelta(days=7)).isoformat())
        self.cached = False


def parse_hourly(payload: dict) -> list[dict]:
    h = payload.get("hourly", {})
    times = h.get("time", [])

    def at(key, i):
        arr = h.get(key) or []
        return arr[i] if i < len(arr) else None

    return [{
        "time": t,
        "temp_c": at("temperature_2m", i),
        "rh": at("relative_humidity_2m", i),
        "rain_mm": at("precipitation", i),
        "snow_mm": at("snowfall", i),
        "wind_ms": at("wind_speed_10m", i),
    } for i, t in enumerate(times)]
