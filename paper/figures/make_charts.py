# -*- coding: utf-8 -*-
"""论文图表：用 Pillow 直接绘制（本机无 matplotlib、无外网）"""
import json, os, glob, math, datetime
from PIL import Image, ImageDraw, ImageFont

ROOT = r"C:\Users\Book14\Desktop\可视化论文"
DATA = os.path.join(ROOT, "web", "public", "data")
OUT = os.path.join(ROOT, "paper", "figures")
os.makedirs(OUT, exist_ok=True)

FONT = r"C:\Windows\Fonts\msyh.ttc"
FONTB = r"C:\Windows\Fonts\msyhbd.ttc"

def f(sz, bold=False):
    return ImageFont.truetype(FONTB if bold else FONT, sz)

INK = (28, 32, 38)
MUT = (96, 104, 116)
GRID = (222, 226, 232)
BLUE = (46, 92, 168)
BLUE_L = (168, 196, 232)
ORANGE = (222, 132, 58)
RED = (186, 62, 62)
GREEN = (52, 128, 104)

def txt(d, xy, s, size=26, color=INK, bold=False, anchor="la"):
    d.text(xy, s, font=f(size, bold), fill=color, anchor=anchor)

def canvas(w, h, bg="white"):
    im = Image.new("RGB", (w, h), bg)
    return im, ImageDraw.Draw(im)

def arrow(d, x1, y1, x2, y2, color=MUT, w=3, head=10):
    d.line([(x1, y1), (x2, y2)], fill=color, width=w)
    ang = math.atan2(y2 - y1, x2 - x1)
    for s in (0.42, -0.42):
        d.line([(x2, y2), (x2 - head * math.cos(ang - s), y2 - head * math.sin(ang - s))], fill=color, width=w)

def rbox(d, box, fill, outline=None, r=10, w=2):
    d.rounded_rectangle(box, radius=r, fill=fill, outline=outline, width=w)

def save(im, name):
    p = os.path.join(OUT, name)
    im.save(p)
    print("saved", name, im.size)

# ---------------- 图 1 系统架构 ----------------
def fig01():
    W, H = 2000, 1180
    im, d = canvas(W, H)
    layers = [
        ("L6  智能体编排", "Profiler → ChartSelector → Diagnostician → Narrator", (236, 228, 246)),
        ("L5  视图与交互", "地图 / 日内曲线 / 站×时矩阵 / 四象限 / 可达条形 / 双模式散点", (226, 236, 246)),
        ("L4  前端数据契约", "17 个 JSON · parse.mjs 24 项校验 · 1.25 MB", (226, 242, 234)),
        ("L3  静态预聚合", "424×24 矩阵 · 4 个代表周 · 站级指标 · GTFS 图 · OD 切片", (246, 240, 226)),
        ("L2  特征与模型", "四套口径 · 弹性回归 · 分型 · Moran's I", (250, 234, 226)),
        ("L1  清洗与对齐", "闸机→复合站 · 时区对齐 · 异常日 · GTFS 并站", (240, 240, 240)),
        ("L0  原始数据", "MTA 小时客流 · GTFS · ERA5 · Citi Bike · OD 切片", (232, 232, 232)),
    ]
    x0, x1 = 120, 1420
    top, hgt, gap = 90, 120, 18
    for i, (name, desc, col) in enumerate(layers):
        y = top + i * (hgt + gap)
        rbox(d, (x0, y, x1, y + hgt), col, outline=(200, 200, 200))
        txt(d, (x0 + 28, y + 24), name, 34, INK, True)
        txt(d, (x0 + 28, y + 74), desc, 24, (60, 66, 74))
        if i < len(layers) - 1:
            arrow(d, (x0 - 34), y + hgt // 2, (x0 - 34), y + hgt + gap // 2 + 6, (150, 150, 150), 2, 8)
    # 右侧注解
    notes = [
        ("离线阶段", "L0–L3 全部在构建时完成，浏览器只做渲染"),
        ("无后端", "静态站点，无瓦片服务、无外部 API key"),
        ("可复现", "一条命令重建 17 个 JSON，校验失败即中断"),
    ]
    y = top
    for t, s in notes:
        rbox(d, (1500, y, 1900, y + 200), (248, 248, 250), outline=(214, 214, 220))
        txt(d, (1524, y + 22), t, 28, BLUE, True)
        yy = y + 66
        line = ""
        for ch in s:
            if len(line) >= 12:
                txt(d, (1524, yy), line, 22, (70, 74, 80)); yy += 30; line = ""
            line += ch
        if line:
            txt(d, (1524, yy), line, 22, (70, 74, 80))
        y += 240
    save(im, "fig01_arch.png")

# ---------------- 图 2 数据流程 ----------------
def fig02():
    W, H = 2000, 760
    im, d = canvas(W, H)
    cols = [
        ("① 采集", ["MTA 小时闸机", "GTFS 时刻表", "ERA5 逐时气象", "Citi Bike 行程", "OD 切片"]),
        ("② 清洗", ["复合站映射", "时区与空值", "29 个异常日", "单站设备窗口"]),
        ("③ 特征", ["小时雨时标记", "日级 rain_mm", "站级雨敏", "可达性与脆弱性"]),
        ("④ 打包", ["17 个 JSON", "24 项契约校验", "静态站点构建"]),
    ]
    x = 90
    w = 400
    for i, (title, items) in enumerate(cols):
        rbox(d, (x, 110, x + w, 640), (249, 250, 252), outline=(206, 210, 218))
        rbox(d, (x, 110, x + w, 178), BLUE, r=10)
        txt(d, (x + w // 2, 144), title, 32, "white", True, "mm")
        for j, it in enumerate(items):
            rbox(d, (x + 26, 210 + j * 78, x + w - 26, 268 + j * 78), "white", outline=(206, 210, 218), r=8)
            txt(d, (x + w // 2, 239 + j * 78), it, 24, INK, False, "mm")
        if i < 3:
            arrow(d, x + w + 6, 375, x + w + 88, 375, MUT, 4, 14)
        x += w + 94
    txt(d, (90, 660), "离线一次，前端只读；同一份数据同时喂给图表与智能体", 24, MUT)
    save(im, "fig02_pipeline.png")

# ---------------- 图 3 月 × 星期热力 ----------------
def fig03():
    daily = json.load(open(os.path.join(DATA, "daily.json"), encoding="utf-8"))
    months = list(range(1, 13))
    wk = ["一", "二", "三", "四", "五", "六", "日"]
    acc = {(m, w): [] for m in months for w in range(7)}
    for r in daily:
        dt = datetime.date.fromisoformat(r["date"])
        acc[(dt.month, dt.weekday())].append(r["total"])
    grid = [[sum(acc[(m, w)]) / max(1, len(acc[(m, w)])) for w in range(7)] for m in months]
    lo = min(min(row) for row in grid); hi = max(max(row) for row in grid)
    W, H = 1200, 820
    im, d = canvas(W, H)
    x0, y0, cw, ch = 150, 120, 120, 48
    for i, w in enumerate(wk):
        txt(d, (x0 + i * cw + cw // 2, y0 - 36), w, 24, MUT, False, "mm")
    txt(d, (x0 + 3 * cw + cw // 2, y0 - 74), "星期", 24, MUT, False, "mm")
    for r, m in enumerate(months):
        y = y0 + r * ch
        txt(d, (x0 - 18, y + ch // 2), "%d 月" % m, 22, MUT, False, "rm")
        for c in range(7):
            v = grid[r][c]
            t = (v - lo) / (hi - lo)
            col = (int(238 - 150 * t), int(243 - 120 * t), int(250 - 70 * t))
            d.rectangle([x0 + c * cw, y, x0 + (c + 1) * cw - 3, y + ch - 3], fill=col)
    # 色标
    bx, by, bw, bh = x0, y0 + 12 * ch + 40, 420, 22
    for i in range(bw):
        t = i / bw
        d.line([(bx + i, by), (bx + i, by + bh)], fill=(int(238 - 150 * t), int(243 - 120 * t), int(250 - 70 * t)))
    txt(d, (bx, by + bh + 10), "低", 20, MUT)
    txt(d, (bx + bw, by + bh + 10), "高", 20, MUT, anchor="ra")
    txt(d, (bx + bw // 2, by + bh + 10), "月均日客流", 20, MUT, anchor="ma")
    save(im, "fig03_heatmap.png")

# ---------------- 图 4 日序列 ----------------
def fig04():
    daily = json.load(open(os.path.join(DATA, "daily.json"), encoding="utf-8"))
    W, H = 1900, 820
    im, d = canvas(W, H)
    x0, y0, x1, y1 = 140, 110, 1820, 650
    lo, hi = 1.0e6, 4.8e6
    n = len(daily)
    def px(i): return x0 + (x1 - x0) * i / (n - 1)
    def py(v): return y1 - (v - lo) / (hi - lo) * (y1 - y0)
    for v in [1e6, 2e6, 3e6, 4e6]:
        d.line([(x0, py(v)), (x1, py(v))], fill=GRID, width=1)
        txt(d, (x0 - 16, py(v)), "%.0f 万" % (v / 1e4), 20, MUT, False, "rm")
    pts = [(px(i), py(r["total"])) for i, r in enumerate(daily)]
    d.line(pts, fill=BLUE_L, width=3)
    for i, r in enumerate(daily):
        if r.get("is_anomaly"):
            d.ellipse([px(i) - 4, py(r["total"]) - 4, px(i) + 4, py(r["total"]) + 4], fill=RED)
    # 标注
    marks = {"2024-12-12": "12-12  457 万", "2024-11-03": "11-03 马拉松  262 万", "2024-01-01": "01-01  166 万"}
    for i, r in enumerate(daily):
        if r["date"] in marks:
            d.ellipse([px(i) - 7, py(r["total"]) - 7, px(i) + 7, py(r["total"]) + 7], outline=RED, width=3)
            txt(d, (px(i), py(r["total"]) - 22), marks[r["date"]], 20, RED, True, "mb")
    for m in range(1, 12):
        dt = datetime.date(2024, m, 1)
        idx = (dt - datetime.date(2024, 1, 1)).days
        d.line([(px(idx), y1), (px(idx), y1 + 8)], fill=MUT, width=2)
        txt(d, (px(idx), y1 + 16), "%d月" % m, 18, MUT, False, "ma")
    txt(d, (x0, 60), "日客流（蓝）与 29 个异常日（红点）；两条尖峰是节假日与马拉松", 24, MUT)
    save(im, "fig04_daily.png")

# ---------------- 图 5 秩相关 ----------------
def rank(v):
    order = sorted(range(len(v)), key=lambda i: v[i])
    r = [0.0] * len(v)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
            j += 1
        avg = (i + j) / 2 + 1
        for k in range(i, j + 1):
            r[order[k]] = avg
        i = j + 1
    return r

def pearson(a, b):
    n = len(a); ma = sum(a) / n; mb = sum(b) / n
    num = sum((a[i] - ma) * (b[i] - mb) for i in range(n))
    da = math.sqrt(sum((x - ma) ** 2 for x in a)); db = math.sqrt(sum((x - mb) ** 2 for x in b))
    return num / (da * db) if da * db else 0.0

def fig05():
    st = json.load(open(os.path.join(DATA, "stations.json"), encoding="utf-8"))
    keys = [("avg_daily", "日均客流"), ("peak_ratio", "峰均比"), ("rain_pct", "雨敏"),
            ("weekend_ratio", "周末比"), ("vulnerability", "脆弱性")]
    cols = [[r[k] for r in st] for k, _ in keys]
    ranks = [rank(c) for c in cols]
    m = [[pearson(ranks[i], ranks[j]) for j in range(len(keys))] for i in range(len(keys))]
    W, H = 1000, 900
    im, d = canvas(W, H)
    x0, y0, cs = 220, 130, 120
    for j, (_, lab) in enumerate(keys):
        txt(d, (x0 + j * cs + cs // 2, y0 - 26), lab, 24, MUT, False, "mm")
    for i, (_, lab) in enumerate(keys):
        txt(d, (x0 - 18, y0 + i * cs + cs // 2), lab, 24, MUT, False, "rm")
        for j in range(len(keys)):
            v = m[i][j]
            t = (v + 1) / 2
            col = (int(250 - 120 * abs(v)) if v >= 0 else 250, int(250 - 140 * abs(v)), int(250 - 40 * abs(v)) if v < 0 else 250)
            if v >= 0:
                col = (int(250 - 150 * v), int(250 - 90 * v), int(250 - 60 * v))
            d.rectangle([x0 + j * cs, y0 + i * cs, x0 + (j + 1) * cs - 4, y0 + (i + 1) * cs - 4], fill=col)
            txt(d, (x0 + j * cs + cs // 2 - 2, y0 + i * cs + cs // 2), "%.2f" % v, 22,
                "white" if abs(v) > 0.55 else INK, False, "mm")
    txt(d, (220, 60), "站级指标的 Spearman 秩相关（n = 424）", 26, INK, True)
    save(im, "fig05_corr.png")

# ---------------- 图 6 智能体四阶段 ----------------
def fig06():
    W, H = 1900, 620
    im, d = canvas(W, H)
    stages = [("Profiler", "解析问题\n识别站点/小时/日类型"), ("ChartSelector", "按任务选视图\n输出结构化「规格」"),
              ("Diagnostician", "检查口径/样本量/异常\n给出结论与置信提示"), ("Narrator", "写成可读结论\n每个数字带证据 chip")]
    x = 80; w = 400
    for i, (name, desc) in enumerate(stages):
        rbox(d, (x, 150, x + w, 430), (248, 250, 253), outline=(200, 206, 216))
        rbox(d, (x, 150, x + w, 216), BLUE, r=10)
        txt(d, (x + w // 2, 183), name, 30, "white", True, "mm")
        yy = 250
        for line in desc.split("\n"):
            txt(d, (x + w // 2, yy), line, 23, (60, 66, 74), False, "ma"); yy += 34
        if i < 3:
            arrow(d, x + w + 8, 290, x + w + 78, 290, MUT, 4, 14)
        x += w + 86
    txt(d, (80, 500), "每一步的输出都可被复查：规格、诊断理由与数据字段一并留在面板里", 24, MUT)
    save(im, "fig06_agent.png")

# ---------------- 图 9 四套口径 ----------------
def fig09():
    W, H = 1500, 860
    im, d = canvas(W, H)
    x0, y0, x1, y1 = 150, 120, 1420, 640
    vmax, vmin = 3.0, -12.0
    def py(v): return y1 - (v - vmin) / (vmax - vmin) * (y1 - y0)
    d.line([(x0, py(0)), (x1, py(0))], fill=(120, 124, 132), width=2)
    for v in [0, -3, -6, -9, -12]:
        d.line([(x0, py(v)), (x1, py(v))], fill=GRID, width=1)
        txt(d, (x0 - 14, py(v)), "%d%%" % v, 20, MUT, False, "rm")
    groups = ["R0 未校正", "R1 工作日+剔异常", "R2 月分层", "R3 固定效应"]
    early = [-10.26, -0.01, 1.00, 2.12]
    late = [-1.86, -2.35, -0.35, -1.91]
    gw = (x1 - x0) / 4
    for i, g in enumerate(groups):
        cx = x0 + gw * i + gw / 2
        bw = 70
        for k, (v, col, lab) in enumerate([(early[i], BLUE, "早高峰"), (late[i], ORANGE, "晚高峰")]):
            bx = cx - bw - 6 + k * (bw + 12)
            top = py(max(v, 0)); bot = py(min(v, 0))
            d.rectangle([bx, top, bx + bw, bot], fill=col)
            txt(d, (bx + bw // 2, top - 10 if v >= 0 else bot + 10), "%+.2f%%" % v, 20, col, True,
                "ma" if v >= 0 else "ma")
        txt(d, (cx, y1 + 26), g, 22, INK, False, "ma")
    txt(d, (x0, 60), "同一份数据，四套口径下的早晚高峰效应", 26, INK, True)
    txt(d, (1500 - 40, 60), "R3 不显著（t = 0.9 / −1.0）", 22, RED, True, "ra")
    d.rectangle([1120, 96, 1148, 118], fill=BLUE); txt(d, (1156, 90), "早高峰", 21, MUT)
    d.rectangle([1250, 96, 1278, 118], fill=ORANGE); txt(d, (1286, 90), "晚高峰", 21, MUT)
    # 周末参照
    rbox(d, (150, 700, 1420, 800), (252, 246, 244), outline=(232, 214, 208))
    txt(d, (176, 720), "对照：周末固定效应  早 −5.61%（t = −3.8）、晚 −6.91%（t = −3.2），两者 95% 区间均不跨 0",
        22, RED, True)
    save(im, "fig09_ladder.png")

# ---------------- 图 10 跨模式 ----------------
def fig10():
    W, H = 1500, 820
    im, d = canvas(W, H)
    x0, y0, x1, y1 = 150, 130, 1380, 620
    vmax, vmin = 10.0, -50.0
    def py(v): return y1 - (v - vmin) / (vmax - vmin) * (y1 - y0)
    d.line([(x0, py(0)), (x1, py(0))], fill=(120, 124, 132), width=2)
    for v in [0, -10, -20, -30, -40, -50]:
        d.line([(x0, py(v)), (x1, py(v))], fill=GRID, width=1)
        txt(d, (x0 - 14, py(v)), "%d%%" % v, 20, MUT, False, "rm")
    bars = [("共享单车\n全样本", -38.1, "t = −9.8", RED), ("共享单车\n工作日", -41.2, "t = −11.1", RED),
            ("地铁\n全样本", 0.5, "t = 0.2", BLUE), ("地铁\n工作日", 1.5, "t = 1.9", BLUE)]
    gw = (x1 - x0) / 4
    for i, (lab, v, t, col) in enumerate(bars):
        cx = x0 + gw * i + gw / 2
        bw = 130
        top = py(max(v, 0)); bot = py(min(v, 0))
        d.rectangle([cx - bw / 2, top, cx + bw / 2, bot], fill=col)
        txt(d, (cx, (top - 34) if v < 0 else (bot + 14)), "%+.1f%%" % v, 24, col, True, "ma")
        txt(d, (cx, y1 + 18), lab, 21, INK, False, "ma")
        txt(d, (cx, y1 + 86), t, 20, MUT, False, "ma")
    txt(d, (150, 62), "同一场雨：共享单车与地铁的小时级雨时响应（61 天 × 24 时面板）", 26, INK, True)
    txt(d, (150, 706), "连续口径：单车 −22.8% / mm（t = −3.8），地铁 +0.7% / mm（t = 1.9）；模型已控小时、月、星期固定效应",
        21, MUT)
    save(im, "fig10_crossmode.png")

# ---------------- 图 11 目的地份额 ----------------
def fig11():
    base = os.path.join(ROOT, "data", "raw", "od", "daytype")
    def dest_share(kind):
        tot = {}
        for p in glob.glob(os.path.join(base, "od_2024_m*_%s_am.json" % kind)):
            o = json.load(open(p, encoding="utf-8"))
            rows = o["rows"] if isinstance(o, dict) else o
            for row in rows:
                d_id, riders = row[1], row[2]
                tot[d_id] = tot.get(d_id, 0) + riders
        s = sum(tot.values())
        return {k: v / s for k, v in tot.items()}
    mon = dest_share("mon"); sat = dest_share("sat")
    ids = sorted(set(mon) & set(sat))
    pts = [(mon[i] * 100, sat[i] * 100) for i in ids if mon[i] > 0 and sat[i] > 0]
    W, H = 1100, 900
    im, d = canvas(W, H)
    x0, y0, x1, y1 = 150, 110, 1000, 780
    lo, hi = 0.02, 5.0
    def lx(v): return x0 + (math.log10(v) - math.log10(lo)) / (math.log10(hi) - math.log10(lo)) * (x1 - x0)
    def ly(v): return y1 - (math.log10(v) - math.log10(lo)) / (math.log10(hi) - math.log10(lo)) * (y1 - y0)
    for t in [0.05, 0.1, 0.2, 0.5, 1, 2, 5]:
        d.line([(lx(t), y0), (lx(t), y1)], fill=GRID, width=1)
        d.line([(x0, ly(t)), (x1, ly(t))], fill=GRID, width=1)
        txt(d, (lx(t), y1 + 10), ("%.2f" % t).rstrip("0").rstrip(".") + "%", 18, MUT, False, "ma")
        txt(d, (x0 - 10, ly(t)), ("%.2f" % t).rstrip("0").rstrip(".") + "%", 18, MUT, False, "rm")
    d.line([(lx(lo), ly(lo)), (lx(hi), ly(hi))], fill=(150, 150, 150), width=2)
    for a, b in pts:
        d.ellipse([lx(a) - 4, ly(b) - 4, lx(a) + 4, ly(b) + 4], fill=(72, 112, 176))
    txt(d, (x0, 56), "工作日早高峰目的地份额（横） vs 周六早高峰（纵），对数坐标；灰线为 y = x", 22, INK, True)
    txt(d, (x0 + 40, ly(hi) + 40), "y = x", 20, (120, 120, 120))
    save(im, "fig11_share.png")

for fn in (fig01, fig02, fig03, fig04, fig05, fig06, fig09, fig10, fig11):
    fn()
