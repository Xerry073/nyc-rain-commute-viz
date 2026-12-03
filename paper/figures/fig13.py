# -*- coding: utf-8 -*-
"""图 13：站级雨敏的空间分布（自绘：NYC DCP 简化边界 + 发散色散点）"""
import json, os, math
from PIL import Image, ImageDraw, ImageFont

ROOT = r"C:\Users\Book14\Desktop\可视化论文"
DATA = os.path.join(ROOT, "web", "public", "data")
OUT = os.path.join(ROOT, "paper", "figures")
FONT = r"C:\Windows\Fonts\msyh.ttc"
FONTB = r"C:\Windows\Fonts\msyhbd.ttc"

def f(sz, b=False): return ImageFont.truetype(FONTB if b else FONT, sz)
def txt(d, xy, s, size=22, color=(40, 44, 50), anchor="la", b=False):
    d.text(xy, s, font=f(size, b), fill=color, anchor=anchor)

st = json.load(open(os.path.join(DATA, "stations.json"), encoding="utf-8"))
gj = json.load(open(os.path.join(DATA, "boroughs.json"), encoding="utf-8"))

lons = [s["lon"] for s in st]; lats = [s["lat"] for s in st]
lo_lon, hi_lon = min(lons), max(lons); lo_lat, hi_lat = min(lats), max(lats)
pad = 0.015

W, H = 1500, 1240
L, R, T, B = 70, 1440, 150, 1010
k = math.cos(math.radians((lo_lat + hi_lat) / 2))
span_lon = (hi_lon - lo_lon + 2 * pad) * k
span_lat = (hi_lat - lo_lat + 2 * pad)
scale = min((R - L) / span_lon, (B - T) / span_lat)
offx = L + ((R - L) - span_lon * scale) / 2
offy = T + ((B - T) - span_lat * scale) / 2

def X(lon): return offx + (lon - lo_lon + pad) * k * scale
def Y(lat): return offy + span_lat * scale - (lat - lo_lat + pad) * scale

im = Image.new("RGB", (W, H), "white")
d = ImageDraw.Draw(im)

for b in gj["boroughs"]:
    for poly in b["polygons"]:
        pts = [(X(x), Y(y)) for x, y in poly["outer"]]
        if len(pts) > 2:
            d.polygon(pts, fill=(242, 244, 248), outline=(203, 209, 220))
        for hole in poly.get("holes", []) or []:
            hpts = [(X(x), Y(y)) for x, y in hole]
            if len(hpts) > 2:
                d.polygon(hpts, fill=(255, 255, 255), outline=(203, 209, 220))
    lx, ly = b.get("label", [None, None])
    if lx is not None:
        txt(d, (X(lx), Y(ly)), b["name"], 20, (168, 176, 190), "mm", True)

vals = [s["rain_pct"] for s in st]
vmin, vmax = min(vals), max(vals)

def ramp(t):
    a = (252, 238, 233); b = (178, 24, 43)
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))

def ramp_b(t):
    a = (232, 240, 248); b = (33, 102, 172)
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))

def color(v):
    if v >= 0:
        return ramp_b(min(1.0, v / max(1e-6, vmax)) ** 0.7)
    return ramp(min(1.0, -v / 10.0) ** 0.7)

mx = max(s["avg_daily"] for s in st)
for s in sorted(st, key=lambda s: -s["avg_daily"]):
    r = 3.5 + 11 * math.sqrt(max(0, s["avg_daily"]) / mx)
    x, y = X(s["lon"]), Y(s["lat"])
    d.ellipse([x - r, y - r, x + r, y + r], fill=color(s["rain_pct"]), outline=(255, 255, 255))

notes = [("Times Sq-42 St", 14, -14), ("Mets-Willets Point", 12, 26), ("Coney Island-Stillwell Av", -12, 22)]
for nm, dx, dy in notes:
    s = next((x for x in st if x["name"].startswith(nm)), None)
    if not s:
        continue
    x, y = X(s["lon"]), Y(s["lat"])
    short = s["name"].split("(")[0].split("/")[0].strip()
    txt(d, (x + dx, y + dy), short, 19, (30, 34, 40), "mm" if dx < 0 else "lm", True)
    d.line([(x, y), (x + dx, y + dy)], fill=(120, 126, 136), width=1)

# 色标
bx, by, bw, bh = L, H - 120, 420, 20
for i in range(bw):
    t = i / bw
    v = vmin + (vmax - vmin) * t
    d.line([(bx + i, by), (bx + i, by + bh)], fill=color(v))
d.rectangle([bx, by, bx + bw, by + bh], outline=(200, 206, 216))
txt(d, (bx, by - 30), "站级雨敏：雨时相对晴时的客流变化", 19, (90, 96, 104))
txt(d, (bx, by + bh + 8), "≤ −10%", 18, (90, 96, 104))
txt(d, (bx + bw / 2, by + bh + 8), "−5%", 18, (90, 96, 104), "ma")
txt(d, (bx + bw, by + bh + 8), "+9.3%", 18, (90, 96, 104), "ra")

txt(d, (L, 44), "424 个复合站的雨敏空间分布（点面积 ∝ 日均进站量）", 27, (26, 30, 36), b=True)
txt(d, (L, 88), "越深越红：雨天客流下降越多；越蓝：雨天反而略高。规模最大的枢纽雨敏接近零。", 20, (96, 104, 116))
im.save(os.path.join(OUT, "fig13_rainsens.png"))
print("ok", im.size)
