"""Export regression coefficients with 95% confidence intervals for the UI.

elasticity.json already stores coef / se / t / p / pct for the two models.
The UI should not show a point estimate without its interval, so this script
adds `lo` / `hi` (pct +/- 1.96 * se * 100) and a significance flag.

Output: web/public/data/ci.json
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "web" / "public" / "data"
DIST = ROOT / "web" / "dist" / "data"
Z = 1.96

MODELS = [
    ("main", "主模型（工作日、剔除异常日）"),
    ("with_anomaly", "含异常日（敏感性）"),
]
COEFS = [("rain_mm", "每 1 mm 降水"), ("rain_day", "降雨日 vs 非降雨日"), ("temp", "每 1 °C")]


def main() -> None:
    src = json.loads((PUBLIC / "elasticity.json").read_text(encoding="utf-8"))
    models = []
    for key, label in MODELS:
        m = src.get(key)
        if not m:
            continue
        coefs = []
        for ck, clabel in COEFS:
            c = m.get(ck)
            if not c:
                continue
            lo = (c["coef"] - Z * c["se"]) * 100
            hi = (c["coef"] + Z * c["se"]) * 100
            coefs.append({
                "key": ck,
                "label": clabel,
                "pct": round(c["pct"], 3),
                "lo": round(lo, 3),
                "hi": round(hi, 3),
                "p": c["p"],
                "sig": bool(c["p"] < 0.05),
            })
        models.append({"id": key, "label": label, "n": m["n"], "r2": m["r2"], "coefs": coefs})

    payload = {
        "source": "web/public/data/elasticity.json (OLS on daily totals, controls incl. month/week FE)",
        "note": "95% CI = coef +/- 1.96*se; p<0.05 marked significant. The corrected peak effects "
                "(AM ~0%, PM -2.35%) are descriptive means, not regression coefficients, so they carry no CI.",
        "models": models,
    }
    for out in (PUBLIC / "ci.json", DIST / "ci.json"):
        out.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    for m in models:
        print(m["label"], "n=", m["n"], "r2=", m["r2"])
        for c in m["coefs"]:
            print(f"  {c['label']:<18} {c['pct']:+.2f}%  [{c['lo']:+.2f}, {c['hi']:+.2f}]  p={c['p']:.4f}")


if __name__ == "__main__":
    main()
