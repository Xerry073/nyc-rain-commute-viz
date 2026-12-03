# 数据溯源表（论文附录 A）

> 评分表 0–9 分档写的是「来源不明」。本表逐项登记每份数据的**出处、许可、字段、抓取方式**，
> 并明确区分「实测」与「推断」。运行时 `pipeline/sources/base.py` 会自动追加记录到
> `data/processed/sources.json`，由 `export_web.py` 复制为 `web/public/data/sources.json`。

## A.1 实测数据（本研究全部客流均为实测）

| # | 数据集 | 提供方 | 端点 / 接口 | 许可 | 关键字段 | 抓取模块 |
|---|---|---|---|---|---|---|
| 1 | Subway Hourly Ridership（2020–2024） | MTA / NY Open Data | `data.ny.gov/resource/wujg-7c2s.json` | NY Open Data 公开许可 | `transit_timestamp`、`station_complex_id`、`station_complex`、`borough`、`ridership`、`transfers`、`latitude`、`longitude` | `pipeline/sources/mta.py` |
| 2 | Subway GTFS Static | MTA | `web.mta.info/developers/data/nyct/subway/google_transit.zip` | MTA Open Data | `stops.txt`、`stop_times.txt`、`trips.txt`、`routes.txt`、`transfers.txt` | `pipeline/sources/gtfs.py` |
| 3 | Citi Bike Trip Data（2024-04 / 2024-10） | NYC Bike Share / Lyft | `tripdata.s3.amazonaws.com/{YYYYMM}-citibike-tripdata.zip` | Citi Bike 公开数据许可 | `started_at`、`ended_at`、起终点站名/坐标、`member_casual`、`rideable_type` | `pipeline/sources/citibike.py` |
| 4 | 逐小时气象（2024 全年） | Open-Meteo（ERA5 再分析） | `archive-api.open-meteo.com/v1/archive` | CC BY 4.0 | `temperature_2m`、`precipitation`、`snowfall`、`relative_humidity_2m`、`wind_speed_10m` | `pipeline/sources/meteo.py` |
| 5 | 土地利用（备用） | OpenStreetMap / Overpass | `overpass-api.de/api/interpreter` | ODbL 1.0 | `landuse=residential/commercial/industrial` 质心 | `pipeline/sources/osm.py` |

## A.2 数据体量

| 数据 | 规模 |
|---|---|
| MTA 小时客流（全表） | 120,855,567 行（2020-01-01 – 2024-12-31） |
| 本研究抽取 | 424 个复合站 × 366 天；四层聚合后 < 60 MB |
| GTFS | 5.35 MB；496 站 / 29 线 / 562,943 条停站记录 / 8,498 个工作日班次 |
| Citi Bike | 1.56 GB 原始 zip；过滤后 834 万次有效行程 |
| 气象 | 8,784 小时 |

## A.3 推断与假设（**必须披露**）

本研究**没有 `modeled_` 客流字段**——需求侧是真实闸机计数，供给侧是真实时刻表。仅以下三项属于方法假设：

| 项 | 假设内容 | 论文位置 |
|---|---|---|
| 站间运行时间 | 同一对相邻站取所有工作日班次的中位数；少于 3 个班次的边丢弃 | 3.4 节 |
| 换乘惩罚 | 换线加 3 分钟（GTFS `transfers.txt` 中位值兜底） | 3.4 节 |
| 步行接驳 | 第二口径预留 8 分钟步行时间 | 3.4 节 |

## A.4 复现步骤

```bash
python -m pipeline.build_dataset      # 抓取 + 清洗 + 特征（约 15 分钟）
python -m pipeline.sources.citibike   # Citi Bike（约 1.56 GB 下载）
python -m pipeline.export_web         # 导出前端产物
```

缓存位于 `data/raw/`，按分片命名（如 `mta__station_daily_20240304.json`），支持断点续跑。
每次抓取的 URL、时间戳、行数记录在 `data/processed/sources.json`。

## A.5 清洗规则

见 `data/CLEANING_RULES.md` —— 该文件是论文 3.2 节的直接来源，所有规则均经作者确认后执行。
