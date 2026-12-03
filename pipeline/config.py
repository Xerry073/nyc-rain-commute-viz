"""全局配置：城市、时间窗、聚合口径、模型参数。换城市只改本文件。

当前案例：纽约市（NYC），2024 全年。
清洗口径见 data/CLEANING_RULES.md —— 那份文档是唯一权威，代码必须与之一致。
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RAW = DATA / "raw"
INTERIM = DATA / "interim"
PROCESSED = DATA / "processed"
MANUAL = DATA / "manual"
WEB_DATA = ROOT / "web" / "public" / "data"

for _d in (RAW, INTERIM, PROCESSED, MANUAL, WEB_DATA):
    _d.mkdir(parents=True, exist_ok=True)

CITY = {
    "name": "纽约",
    "name_en": "New York City",
    "center": (-73.9712, 40.7831),          # lon, lat（中央公园）
    # Overpass bbox 顺序: south, west, north, east（NYC 五区）
    "bbox": (40.477, -74.260, 40.917, -73.700),
    "timezone": "America/New_York",
}

# ---- 研究窗口 ----
YEAR = 2024
MONTHS = list(range(1, 13))

# ---- MTA 分时客流（Socrata）----
MTA_DOMAIN = "data.ny.gov"
MTA_DATASET = "wujg-7c2s"        # MTA Subway Hourly Ridership: 2020–2024
MTA_MODE = "subway"              # 决策 C：仅地铁，排除 SIR 与 tram

# ---- GTFS ----
GTFS_URL = "http://web.mta.info/developers/data/nyct/subway/google_transit.zip"

# ---- Citi Bike（决策 E：选了春/秋两个典型通勤月，避开暑期与暴雪季）----
CITIBIKE_MONTHS = ["202404", "202410"]
CITIBIKE_MIN_SECONDS = 60        # < 60s 视为换车/测试
CITIBIKE_MAX_SECONDS = 3 * 3600  # > 3h 视为未归还
BIKE_STATION_MATCH_M = 300       # 决策 F：地铁↔单车匹配半径

# ---- 气象 ----
WEATHER_VARS = ["temperature_2m", "precipitation", "snowfall",
                "relative_humidity_2m", "wind_speed_10m"]
RAIN_THRESHOLD_MM = 0.1          # 决策 I

# ---- 异常日阈值（决策 D）----
EXTREME_RAIN_MM = 25.0
EXTREME_SNOW_MM = 50.0
DISRUPTION_RATIO = 0.40          # 全网日客流 < 月中位数 × 0.40

# ---- 交通枢纽判定（复合站途经线路数阈值；用于地图上的枢纽标注）----
HUB_MIN_LINES = 5
HUB_MIN_DAILY = 30000

# ---- 可达性 ----
REACH_MINUTES = 30
WALK_ACCESS_MIN = 8              # 决策 L：含步行接驳的版本
TRANSFER_PENALTY_MIN = 3.0       # GTFS transfers.txt 中位值兜底

# ---- 分析时段 ----
HOURS = list(range(0, 24))
PEAK_HOURS = [7, 8, 9, 17, 18, 19]

# ---- 模型权重：站点脆弱性综合分（论文 3.5 节）----
WEIGHTS = {
    "demand": 0.40,        # 真实客流规模
    "peak_ratio": 0.30,    # 峰均比（越尖越脆弱）
    "rain_drop": 0.30,     # 降雨导致的客流下降幅度
}
