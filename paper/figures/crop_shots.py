import os
from PIL import Image

src = r"C:\Users\Book14\Desktop\可视化论文\新建文件夹"
out = r"C:\Users\Book14\Desktop\可视化论文\paper\figures"
os.makedirs(out, exist_ok=True)

plan = [
    ("屏幕截图 2026-12-03 104902.png", "fig07_map.png",      (0.016, 0.186, 0.592, 0.975)),
    ("屏幕截图 2026-12-03 105201.png", "fig08_curve.png",    (0.587, 0.186, 0.974, 0.552)),
    ("屏幕截图 2026-12-03 105258.png", "fig12_scatter.png",  (0.587, 0.186, 0.974, 0.562)),
    ("屏幕截图 2026-12-03 105133.png", "fig13_rainsens.png", (0.016, 0.186, 0.592, 0.975)),
    ("屏幕截图 2026-12-03 105804.png", "fig14_agent.png",    (0.585, 0.372, 0.974, 0.785)),
]
for name, outname, box in plan:
    p = os.path.join(src, name)
    with Image.open(p) as im:
        im = im.convert("RGB")
        w, h = im.size
        crop = im.crop((int(w*box[0]), int(h*box[1]), int(w*box[2]), int(h*box[3])))
        crop.save(os.path.join(out, outname))
        print(outname, crop.size)
