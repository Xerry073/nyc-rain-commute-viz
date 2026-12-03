# 数据清洗规则（决策记录）

> 本文件是论文 3.2 节的直接来源，也是代码中每一个 `if` 的依据。
> **所有规则由作者确认后执行**，决策日期 2026-11-09。

## 0. 数据对象

| 数据集 | 端点 | 粒度 | 覆盖 |
|---|---|---|---|
| MTA Subway Hourly Ridership | `data.ny.gov/resource/wujg-7c2s.json` | 站 × 小时 × 支付方式 × 票种 | 2020-01-01 – 2024-12-31（1.21 亿行） |
| MTA GTFS Static | `web.mta.info/.../google_transit.zip` | 班次 × 站序 × 时刻 | 5.35 MB，1,488 站 / 29 线 / 56 万条停站记录 |
| Citi Bike Trip Data | `tripdata.s3.amazonaws.com` | 单次行程 | 2024-04、2024-10 两个月 |
| Open-Meteo 气象 | `archive-api.open-meteo.com` | 小时 | NYC 中央公园点，2024 全年 |
| OSM 用地 | Overpass | 多边形质心 | NYC 五区 |

研究窗口：**2024-01-01 – 2024-12-31**。

---

## 1. 站点粒度（决策 A）

**决定：以 MTA 复合站（`station_complex`）为主分析单元，同时保留 GTFS 单站到复合站的映射表。**

理由：
- 复合站是 MTA 的官方计数单元，`ridership` 本身就按复合站统计，换成单站会引入无法还原的拆分误差。
- 复合站对应「我从哪个闸机口进站」这一实际决策，与论文的研究问题一致。
- 但换乘站会把多条线的客流合并，因此**必须**保留 `station_complex → GTFS parent_station` 映射，以便在案例讨论中下钻到线路层面。

实现：`pipeline/sources/mta.py::fetch_stations` 产出复合站表；`gtfs.py::station_complex_map` 以 300 m 半径匹配生成映射。

---

## 2. 客流口径（决策 B / C）

**决定：**
- 主指标 `ridership` = 闸机进站人次，按 (`station_complex_id`, `transit_timestamp`) 对 `payment_method × fare_class_category` **求和**。
- `transfers` **单独成列**，不并入主指标（避免免费换乘重复计数）。
- 仅保留 `transit_mode = 'subway'`。

理由：
- 原始数据每个小时被拆成多行（支付方式 × 票种），不求和会严重低估。
- `transfers` 是「免费换乘进站」，若与 `ridership` 相加，枢纽站会被系统性抬高，跨区比较失真；单列保留则额外得到「换乘依赖度」这一维度。
- 排除 `staten_island_railway`：SIR 与地铁网不连通（需在 St George 换渡轮），纳入会让可达性出现假连接。排除 `tram`：样本量仅 45 万行，且为独立缆车系统。

---

## 3. 异常日（决策 D）

**决定：剔除节假日、极端天气日、明显停运日参与主分析，但保留全部原始行并加 `is_anomaly` / `anomaly_reason` 列；论文中做「含/不含」两组敏感性对比。**

判定规则：

| 类型 | 判定 | 处理 |
|---|---|---|
| 法定节假日 | 美国联邦假日 + 纽约市主要假日（元旦、MLK、总统日、阵亡将士、六月节、独立日、劳动节、哥伦布日、退伍军人节、感恩节、圣诞） | `is_anomaly=1`, `anomaly_reason='holiday'` |
| 极端天气 | 日降水 ≥ 25 mm，或日降雪 ≥ 50 mm | `is_anomaly=1`, `anomaly_reason='extreme_weather'` |
| 停运/故障 | 全网日客流 < 该月中位数的 40% | `is_anomaly=1`, `anomaly_reason='service_disruption'` |

理由：暴雪停运日的「雨大且客流低」会把降雨弹性斜率污染成虚假的强负值；剔除后再做敏感性对比，既干净又诚实。

---

## 4. Citi Bike 行程过滤（决策 E）

**决定：剔除以下行程，并记录剔除数量。**

| 规则 | 阈值 | 理由 |
|---|---|---|
| 时长过短 | < 60 秒 | 多为换车、测试、误触 |
| 时长过长 | > 3 小时 | 多为未归还/丢失，非通勤行为 |
| 坐标缺失 | 起或终点经纬度为 0/空 | 无法进入 OD 矩阵 |
| 维修/测试站 | 站名含 `TEST`、`WAREHOUSE`、`Depot` | 非公共站点 |

保留字段：`started_at`、`ended_at`、起终点站名与坐标、`member_casual`、`rideable_type`。

---

## 5. 地铁↔单车空间匹配（决策 F）

**决定：300 m 半径匹配。** 一个 Citi Bike 站点归属到最近的地铁复合站，若最近站距离 > 300 m 则标记为「无地铁接驳」。

理由：纽约街区边长约 250–300 m，300 m 约等于「步行 4 分钟」，是接驳行为的合理上限；500 m 会把大量非接驳关系纳入。

---

## 6. 其余规则（默认执行）

| # | 规则 | 实现 |
|---|---|---|
| G | 零客流保留为 0，不插补；缺报通过「该站当日是否存在任何记录」判别 | 不做 ffill |
| H | DST 统一为 `America/New_York`；3 月缺失小时标 `dst_gap`，11 月重复小时合并 | 解析时用 zoneinfo |
| I | 降水 ≥ 0.1 mm 记为「有降水」，同时保留 `rain_mm` 连续值 | 双列 |
| J | 降雪 `snowfall` 单独成列，不并入降水 | 独立字段 |
| K | GTFS 可达性使用典型工作日时刻表（周一至周五，排除节假日特表） | 按 `service_id` 频次选主表 |
| L | 可达性起算点为「起点站列车发车」，不含步行；另提供含 8 分钟步行接驳的版本 | 双口径 |
| M | 按 (`station_complex_id`, `transit_timestamp`, `payment_method`, `fare_class_category`) 去重后累加 | 防分页重复 |
| N | 站点名保留原文，另建 `station_key`（去括号/大小写/空格）用于匹配 | 不改原文 |

---

## 7. 数据规模控制

原始 1.21 亿行不可全量下载。采用 Socrata 服务端聚合（`$group`）分层抽取：

| 层 | 聚合方式 | 预计行数 |
|---|---|---|
| L1 站点表 | 单日明细去重 | ~425 |
| L2 站×日 | `$group station, date` | ~155,000 |
| L3 站×小时 | `$group station, hour` | ~10,200 |
| L4 全网×日×小时 | `$group date, hour` | ~8,784 |

预计总下载量 < 60 MB。
