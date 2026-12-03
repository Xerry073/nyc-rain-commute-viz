# -*- coding: utf-8 -*-
"""图 19：同一系统在四种视角下的答复（2×2 合成）"""
import os
from PIL import Image, ImageDraw, ImageFont

src = r"C:\Users\Book14\Desktop\可视化论文\新建文件夹"
out = r"C:\Users\Book14\Desktop\可视化论文\paper\figures"
FONT = r"C:\Windows\Fonts\msyhbd.ttc"

panels = [
    ("105703", "(a) 乘客视角"),
    ("105733", "(b) 运营视角"),
    ("105746", "(c) 规划视角"),
    ("105804", "(d) 研究者视角"),
]
W = 760
crops = []
for name, label in panels:
    im = Image.open(os.path.join(src, "屏幕截图 2026-12-03 %s.png" % name)).convert("RGB")
    w, h = im.size
    c = im.crop((int(w*0.585), int(h*0.243), int(w*0.975), int(h*0.730)))
    ratio = W / c.width
    c = c.resize((W, int(c.height * ratio)))
    crops.append((c, label))

H = max(c.height for c, _ in crops)
pad, gap, bar = 16, 18, 40
canvas = Image.new("RGB", (W*2 + pad*3, (H + bar)*2 + pad*3), "white")
d = ImageDraw.Draw(canvas)
font = ImageFont.truetype(FONT, 26)
for i, (c, label) in enumerate(crops):
    x = pad + (i % 2) * (W + pad)
    y = pad + (i // 2) * (H + bar + pad)
    d.text((x, y + 6), label, font=font, fill=(28, 32, 38))
    canvas.paste(c, (x, y + bar))
    d.rectangle([x, y + bar, x + W - 1, y + bar + c.height - 1], outline=(220, 224, 232))
canvas.save(os.path.join(out, "fig19_roles.png"))
print(canvas.size)
