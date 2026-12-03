# -*- coding: utf-8 -*-
import json, os, datetime
from PIL import Image, ImageDraw, ImageFont

ROOT = r"C:\Users\Book14\Desktop\可视化论文"
DATA = os.path.join(ROOT, "web", "public", "data")
OUT = os.path.join(ROOT, "paper", "figures")
FONT = r"C:\Windows\Fonts\msyh.ttc"
INK = (28, 32, 38); MUT = (96, 104, 116); GRID = (222, 226, 232)
BLUE = (46, 92, 168); ORANGE = (222, 132, 58); RED = (186, 62, 62)

def f(sz):
    return ImageFont.truetype(FONT, sz)

def txt(d, xy, s, size=26, color=INK, anchor="la"):
    d.text(xy, s, font=f(size), fill=color, anchor=anchor)

daily = json.load(open(os.path.join(DATA, "daily.json"), encoding="utf-8"))
W, H = 1900, 830
im = Image.new("RGB", (W, H), "white")
d = ImageDraw.Draw(im)
x0, y0, x1, y1 = 140, 130, 1820, 660
lo, hi = 1.0e6, 4.8e6
n = len(daily)

def px(i): return x0 + (x1 - x0) * i / (n - 1)
def py(v): return y1 - (v - lo) / (hi - lo) * (y1 - y0)

for v in [1e6, 2e6, 3e6, 4e6]:
    d.line([(x0, py(v)), (x1, py(v))], fill=GRID, width=1)
    txt(d, (x0 - 16, py(v)), "%.0f 万" % (v / 1e4), 20, MUT, "rm")

for i, r in enumerate(daily):
    col = BLUE if r["dow"] < 5 else ORANGE
    d.ellipse([px(i) - 3.2, py(r["total"]) - 3.2, px(i) + 3.2, py(r["total"]) + 3.2], fill=col)

ma = []
for i in range(n):
    seg = daily[max(0, i - 6): i + 1]
    ma.append((px(i), py(sum(x["total"] for x in seg) / len(seg))))
d.line(ma, fill=(88, 88, 100), width=3)

marks = {"2024-12-12": "12-12  457 万", "2024-11-03": "11-03 马拉松 262 万", "2024-01-01": "01-01  166 万"}
for i, r in enumerate(daily):
    if r["date"] in marks:
        d.ellipse([px(i) - 10, py(r["total"]) - 10, px(i) + 10, py(r["total"]) + 10], outline=RED, width=3)
        txt(d, (px(i) + 16, py(r["total"]) - 4), marks[r["date"]], 19, RED, "lm")

for m in range(1, 13):
    dt = datetime.date(2024, m, 1)
    idx = (dt - datetime.date(2024, 1, 1)).days
    d.line([(px(idx), y1), (px(idx), y1 + 8)], fill=MUT, width=2)
    txt(d, (px(idx), y1 + 16), "%d月" % m, 18, MUT, "ma")

d.ellipse([x0 + 2, 74, x0 + 16, 88], fill=BLUE); txt(d, (x0 + 26, 66), "工作日", 21, MUT)
d.ellipse([x0 + 136, 74, x0 + 150, 88], fill=ORANGE); txt(d, (x0 + 160, 66), "周末", 21, MUT)
d.line([(x0 + 250, 81), (x0 + 298, 81)], fill=(88, 88, 100), width=3); txt(d, (x0 + 310, 66), "7 日均线", 21, MUT)
txt(d, (x0 + 450, 66), "红圈为 29 个异常日（节假日、暴雨、马拉松）", 21, RED)
txt(d, (x0, 22), "2024 年纽约地铁日客流：工作日的周节律与异常日", 26, INK)
im.save(os.path.join(OUT, "fig04_daily.png"))
print("ok", im.size)
