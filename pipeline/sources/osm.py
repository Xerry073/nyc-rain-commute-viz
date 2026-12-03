"""Overpass / OpenStreetMap：地铁网络、居住与就业空间分布。

许可：ODbL 1.0 © OpenStreetMap contributors（论文附录需注明）。
"""
from __future__ import annotations

from pipeline.config import CITY
from pipeline.sources.base import OverpassSource

BBOX = "{:.4f},{:.4f},{:.4f},{:.4f}".format(
    CITY["bbox"][0], CITY["bbox"][1], CITY["bbox"][2], CITY["bbox"][3]
)

# 站点与线路：relation 的 member 顺序即站序，用于构建邻接图
SUBWAY_QUERY = f"""
[out:json][timeout:300];
(
  relation["route"="subway"]["type"="route"]({BBOX});
  node["station"="subway"]({BBOX});
  node["railway"="station"]["subway"="yes"]({BBOX});
);
out body;
"""

# 居住用地（多边形取质心）—— 通勤需求的"源"
RESIDENTIAL_QUERY = f"""
[out:json][timeout:300];
(
  way["landuse"="residential"]({BBOX});
  relation["landuse"="residential"]({BBOX});
);
out center tags;
"""

# 就业用地（办公/商业/工业）—— 通勤需求的"汇"
# 注意：不要在城市级 bbox 上扫 node["office"]，深圳市域内 office 节点数量级过大，
# Overpass 会长时间排队甚至超时。这里只取面状用地 + 建筑物标签，规模可控。
EMPLOYMENT_QUERY = f"""
[out:json][timeout:200];
(
  way["landuse"="commercial"]({BBOX});
  way["landuse"="industrial"]({BBOX});
  way["landuse"="retail"]({BBOX});
  relation["landuse"="commercial"]({BBOX});
  relation["landuse"="industrial"]({BBOX});
  way["building"="office"]({BBOX});
);
out center tags;
"""


def subway_network() -> OverpassSource:
    return OverpassSource("osm_subway", SUBWAY_QUERY,
                          "地铁线路关系（含站序）与站点节点；构建换乘可达性图")


# 站台停靠点：route relation 的 role="stop" 成员指向这类节点。
# 不抓它，线路与站点就对不上（论文 3.2 节记录了这个问题）。
STOPS_QUERY = f"""
[out:json][timeout:200];
(
  node["public_transport"="stop_position"]["subway"="yes"]({BBOX});
  node["railway"="stop"]["subway"="yes"]({BBOX});
  node["public_transport"="stop_position"]["train"="yes"]({BBOX});
);
out body;
"""


def subway_stops() -> OverpassSource:
    return OverpassSource("osm_stops", STOPS_QUERY,
                          "地铁停靠点节点；用于把 route relation 的 stop 成员映射到站名")


def residential() -> OverpassSource:
    return OverpassSource("osm_residential", RESIDENTIAL_QUERY,
                          "居住用地多边形质心；通勤需求源")


def employment() -> OverpassSource:
    return OverpassSource("osm_employment", EMPLOYMENT_QUERY,
                          "商业/工业用地与办公 POI；通勤需求汇")


# ---------------------------------------------------------------- 分象限抓取
# 深圳市域整体查询 `landuse=commercial|industrial` 会让 Overpass 超时（实测 3 个镜像均 504）。
# 拆成 4 个象限 + 输出条数上限，既降低单次负载，也让部分失败不至于拖垮整条流水线。
_EMP_Q = """
[out:json][timeout:120];
(
  way["landuse"="commercial"]({bbox});
  way["landuse"="industrial"]({bbox});
  relation["landuse"="commercial"]({bbox});
);
out center 6000;
"""


def _quad_bboxes():
    s, w, n, e = CITY["bbox"]
    mlat, mlon = (s + n) / 2, (w + e) / 2
    return [
        (s, w, mlat, mlon),
        (s, mlon, mlat, e),
        (mlat, w, n, mlon),
        (mlat, mlon, n, e),
    ]


def employment_quadrants() -> list[OverpassSource]:
    out = []
    for i, (s, w, n, e) in enumerate(_quad_bboxes()):
        bbox = f"{s:.4f},{w:.4f},{n:.4f},{e:.4f}"
        out.append(OverpassSource(
            f"osm_employment_q{i}", _EMP_Q.format(bbox=bbox),
            f"就业/工业用地质心（象限 {i}）"))
    return out
