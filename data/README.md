# 数据说明

本仓库提交**分析后的数据**与**前端静态数据**，不提交 1.56 GB 的 Citi Bike 原始 zip。

## 仓库内包含

| 路径 | 内容 | 体积 |
|---|---|---|
| `data/processed/*.json` | 清洗、聚合后的 18 个分析数据文件 | 约 2.3 MB |
| `web/public/data/*.json` | 前端直接读取的 17 个静态数据文件 | 约 1.2 MB |
| `data/DATA_SOURCES.md` | 每个数据集的来源、字段、许可与抓取模块 | — |
| `data/CLEANING_RULES.md` | 清洗规则与口径 | — |

`data/processed/` 与 `web/public/data/` 足以直接运行前端 Demo；重跑完整管道时需要下载原始数据。

## 未提交的原始数据

`data/raw/` 下有三类内容，合计约 1.61 GB：

- `citibike_202404.zip`、`citibike_202410.zip`：Citi Bike 原始行程，约 1.56 GB；
- `mta__station_hour_*.json`、`mta__station_daily_*.json`：MTA 小时/日客流分片；
- `od/`：MTA O-D 日型切片。

这些文件都可由 `pipeline/sources/` 重新抓取，且体积超过普通 GitHub 仓库的舒适范围，因此通过 `.gitignore` 排除。

## 重新下载与重建

```bash
# 项目根目录，Python 3.10+
$env:PYTHONPATH="."              # PowerShell
python -m pipeline.build_dataset  # MTA / GTFS / 气象 / 边界，缓存命中约 2 分钟
python -m pipeline.sources.citibike  # Citi Bike，约 1.56 GB
python -m pipeline.export_web     # 导出到 web/public/data
```

原始数据的端点、许可与字段见 [`DATA_SOURCES.md`](DATA_SOURCES.md)；清洗口径见 [`CLEANING_RULES.md`](CLEANING_RULES.md)。

## 数据许可

- MTA / NY Open Data：NY Open Data 公开许可；
- MTA GTFS：MTA Open Data；
- Citi Bike：Citi Bike 公开数据许可；
- Open-Meteo（ERA5）：CC BY 4.0；
- NYC DCP 行政区边界：NYC Open Data；
- OpenStreetMap：ODbL 1.0。

使用时请保留上述来源与许可说明。
