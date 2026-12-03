"""诊断：为什么 MoMA 与圣帕特里克教堂没被匹配到。"""
from __future__ import annotations

from pipeline.config import CITY
from pipeline.sources.base import OverpassSource

BBOX = "{:.4f},{:.4f},{:.4f},{:.4f}".format(
    CITY["bbox"][0], CITY["bbox"][1], CITY["bbox"][2], CITY["bbox"][3])

TESTS = {
    "模糊 Modern Art": 'nwr["name"~"Modern Art",i]',
    "模糊 Cathedral 附近": 'nwr["name"~"Patrick"]',
    "精确带 The": 'nwr["name"="The Museum of Modern Art"]',
    "精确无 The": 'nwr["name"="Museum of Modern Art"]',
    "模糊 apostrophe": 'nwr["name"~"Patrick.s Cathedral",i]',
}

for label, sel in TESTS.items():
    q = f"[out:json][timeout:90];{sel}({BBOX});out center tags 5;"
    try:
        p = OverpassSource("diag_lm", q).fetch(force=True, timeout=120, retries=1)
        els = p.get("elements", [])
        print(f"\n[{label}] 命中 {len(els)}")
        for e in els[:4]:
            t = e.get("tags") or {}
            c = e.get("center") or ({"lon": e.get("lon"), "lat": e.get("lat")})
            print(f"    {t.get('name')}  tourism={t.get('tourism')}  "
                  f"{c.get('lon')},{c.get('lat')}")
    except Exception as ex:  # noqa: BLE001
        print(f"\n[{label}] 失败 {type(ex).__name__}: {str(ex)[:80]}")
