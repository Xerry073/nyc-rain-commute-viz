"""M2b: OD 结构（方向修正 + 稳定性 + 相似度）、暴露度排序、站级横截面回归。

修正上一版: cross_river 只数了「外区→曼哈顿」单向，导致 PM 严重偏低；本版分方向统计。
新增:
  - 逐月指标（检验 top-N 截断是否影响结论）
  - 目的地向量余弦相似度 / Spearman（周一 vs 周六）
  - 周末到站客流 × 站级雨敏 = 期望损失暴露排序
  - 424 站横截面回归: rain_pct ~ weekend_ratio + ln(avg_daily) + borough FE
"""
import json, os, glob, math
import numpy as np
from collections import defaultdict

ROOT = r"C:\Users\Book14\Desktop\可视化论文"
PROC = os.path.join(ROOT, "data", "processed")
RAW = os.path.join(ROOT, "data", "raw", "od", "daytype")
OUT = os.path.join(ROOT, "paper", "analysis")

stations = json.load(open(os.path.join(PROC, "stations.json"), encoding="utf-8"))
S = {s["id"]: s for s in stations}

CORE_LAT, CORE_W, CORE_E = 40.765, -74.020, -73.900
OUTER = {"Brooklyn", "Queens", "Bronx"}

def hav(a1, b1, a2, b2):
    r = 6371.0088
    p1, p2 = math.radians(b1), math.radians(b2)
    dp, dl = p2 - p1, math.radians(a2 - a1)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))

def boro(s): return S[s]["borough"] if s in S else "Unknown"
def core(s):
    if s not in S: return False
    return S[s]["lat"] <= CORE_LAT and CORE_W <= S[s]["lon"] <= CORE_E

# ---------- 结构指标 ----------
agg = defaultdict(lambda: defaultdict(float))
per_month = defaultdict(dict)
dest_vec = defaultdict(lambda: defaultdict(float))
dest_vec_m = defaultdict(lambda: defaultdict(lambda: defaultdict(float)))

for p in sorted(glob.glob(os.path.join(RAW, "od_2024_m*_*.json"))):
    d = json.load(open(p, encoding="utf-8"))
    m = d["month"]; key = (d["dow"].lower(), d["peak"])
    a = agg[key]
    a["total"] += float(d["total"])
    for o, dd, r in d["rows"]:
        r = float(r)
        a["riders"] += r
        bo, bd = boro(o), boro(dd)
        if bo != "Unknown" and bd != "Unknown":
            if bo != bd: a["cross_boro"] += r
            if bo in OUTER and bd == "Manhattan": a["inbound"] += r
            if bo == "Manhattan" and bd in OUTER: a["outbound"] += r
            if bo == bd: a["intra"] += r
        if core(dd): a["core"] += r
        if o in S and dd in S:
            a["km"] += r * hav(S[o]["lon"], S[o]["lat"], S[dd]["lon"], S[dd]["lat"])
        a["d_" + dd] += r
        dest_vec[key][dd] += r
        dest_vec_m[key][m][dd] += r
    per_month[key][m] = {"riders": a["riders"], "total": a["total"]}

def metrics(key):
    a = agg[key]; R = a["riders"]
    dn = sorted(((k[2:], v) for k, v in a.items() if k.startswith("d_")), key=lambda t: -t[1])
    top10 = sum(v for _, v in dn[:10])
    return {
        "riders": round(R),
        "coverage_pct": round(100 * R / a["total"], 1),
        "top10_dest_share_pct": round(100 * top10 / R, 1),
        "core_share_pct": round(100 * a["core"] / R, 1),
        "cross_boro_pct": round(100 * a["cross_boro"] / R, 1),
        "inbound_pct": round(100 * a["inbound"] / R, 1),
        "outbound_pct": round(100 * a["outbound"] / R, 1),
        "intra_boro_pct": round(100 * a["intra"] / R, 1),
        "mean_km": round(a["km"] / R, 2),
        "top10_dest": [{"name": S[i]["name"] if i in S else i,
                        "share_pct": round(100 * v / R, 1)} for i, v in dn[:10]],
    }

M = {f"{k[0]}_{k[1]}": metrics(k) for k in agg}

# 逐月稳定性
stab = {}
for key in agg:
    rows = []
    for m, pm in sorted(per_month[key].items()):
        R, T = pm["riders"], pm["total"]
        rows.append(round(100 * R / T, 1))
    stab[f"{key[0]}_{key[1]}"] = {"coverage_by_month": rows,
                                  "coverage_min": min(rows), "coverage_max": max(rows)}

# 相似度
def cos_sp(a, b):
    ids = sorted(set(a) | set(b))
    x = np.array([a.get(i, 0.0) for i in ids]); y = np.array([b.get(i, 0.0) for i in ids])
    cos = float(x @ y / (np.linalg.norm(x) * np.linalg.norm(y)))
    def ranks(v):
        order = np.argsort(np.argsort(v)).astype(float)
        # 平均秩处理并列
        s = pd.Series(v)
        return s.rank().values
    import pandas as pd  # noqa
    return cos

import pandas as pd
def cos_and_spear(a, b):
    ids = sorted(set(a) | set(b))
    x = np.array([a.get(i, 0.0) for i in ids]); y = np.array([b.get(i, 0.0) for i in ids])
    cos = float(x @ y / (np.linalg.norm(x) * np.linalg.norm(y)))
    rx = pd.Series(x).rank().values; ry = pd.Series(y).rank().values
    rho = float(np.corrcoef(rx, ry)[0, 1])
    return round(cos, 4), round(rho, 4)

sim = {}
for peak in ("am", "pm"):
    sim[peak] = dict(zip(("cosine", "spearman"), cos_and_spear(dest_vec[("monday", peak)], dest_vec[("saturday", peak)])))

# ---------- 暴露度 ----------
wk = defaultdict(float)
for peak in ("am", "pm"):
    for o, dd, r in (): pass
for peak in ("am", "pm"):
    p = os.path.join(RAW, f"od_2024_m03_sat_{peak}.json")
    d = json.load(open(p, encoding="utf-8"))
    for o, dd, r in d["rows"]:
        wk[dd] += float(r)
expo = []
for sid, v in wk.items():
    if sid not in S: continue
    s = S[sid]
    loss_rate = -float(s.get("rain_pct") or 0) / 100.0
    expo.append({"id": sid, "name": s["name"], "borough": s["borough"],
                 "wk_dest_riders": round(v), "rain_pct": s.get("rain_pct"),
                 "exp_loss_riders": round(v * max(loss_rate, 0)),
                 "exp_loss_pct_of_weekend": None})
expo.sort(key=lambda t: -t["exp_loss_riders"])
tot_wk = sum(e["wk_dest_riders"] for e in expo)
tot_loss = sum(e["exp_loss_riders"] for e in expo)
for e in expo:
    e["exp_loss_pct_of_weekend"] = round(100 * e["exp_loss_riders"] / tot_loss, 1)

# ---------- 站级横截面回归 ----------
df = pd.DataFrame([{
    "rain_pct": s["rain_pct"], "weekend_ratio": s["weekend_ratio"],
    "avg_daily": s["avg_daily"], "peak_ratio": s.get("peak_ratio"),
    "bike_ratio": s.get("bike_ratio"), "vulnerability": s.get("vulnerability"),
    "borough": s["borough"], "is_hub": s.get("is_hub"),
} for s in stations if s.get("rain_pct") is not None and s.get("avg_daily")])
df["ln_daily"] = np.log(df["avg_daily"])

def ols_hc(y, X, names):
    y = np.asarray(y, float); X = np.asarray(X, float)
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    e = y - X @ beta
    n, k = X.shape
    A = np.linalg.inv(X.T @ X)
    V = (n / (n - k)) * A @ ((X * e[:, None] ** 2).T @ X) @ A
    se = np.sqrt(np.diag(V))
    r2 = 1 - ((y - X @ beta) ** 2).sum() / ((y - y.mean()) ** 2).sum()
    return {nm: {"coef": round(float(beta[i]), 3), "t": round(float(beta[i] / se[i]), 2)}
            for i, nm in enumerate(names)}, round(float(r2), 3), n

boros = sorted(df["borough"].unique())
X = [np.ones(len(df)), df["weekend_ratio"].values, df["ln_daily"].values]
names = ["const", "weekend_ratio", "ln_daily"]
for b in boros[1:]:
    X.append((df["borough"] == b).astype(float).values); names.append("b_" + b)
reg1, r2_1, n1 = ols_hc(df["rain_pct"], np.column_stack(X), names)

X2 = [np.ones(len(df)), df["weekend_ratio"].values, df["ln_daily"].values, df["peak_ratio"].values]
reg2, r2_2, n2 = ols_hc(df["rain_pct"], np.column_stack(X2),
                        ["const", "weekend_ratio", "ln_daily", "peak_ratio"])

corr = df[["rain_pct", "weekend_ratio", "peak_ratio", "ln_daily", "bike_ratio", "vulnerability"]] \
    .corr(method="pearson").round(3).to_dict()

out = {
    "structure": M,
    "coverage_stability": stab,
    "similarity_monday_vs_saturday": sim,
    "exposure_top15": expo[:15],
    "exposure_totals": {"weekend_dest_riders_m03": round(tot_wk),
                        "exp_loss_riders": round(tot_loss),
                        "share_top10_pct": round(100 * sum(e["exp_loss_riders"] for e in expo[:10]) / tot_loss, 1)},
    "station_regression": {"model1_borough_fe": {"coefs": reg1, "r2": r2_1, "n": n1},
                           "model2_peak_ratio": {"coefs": reg2, "r2": r2_2, "n": n2}},
    "corr": corr,
}
json.dump(out, open(os.path.join(OUT, "out_m2b.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)

print("== structure ==")
cols = ["riders", "coverage_pct", "top10_dest_share_pct", "core_share_pct", "cross_boro_pct",
        "inbound_pct", "outbound_pct", "intra_boro_pct", "mean_km"]
print("key".ljust(12) + "".join(c[:9].rjust(11) for c in cols))
for k, v in M.items():
    print(k.ljust(12) + "".join(str(v[c]).rjust(11) for c in cols))
print("\n== coverage by month ==")
for k, v in stab.items():
    print(k.ljust(12), v["coverage_by_month"])
print("\n== monday vs saturday destination similarity ==", sim)
print("\n== station regression (n=%d, r2=%.3f) ==" % (n1, r2_1))
for k, v in reg1.items():
    print(f"  {k:16} coef={v['coef']:>8}  t={v['t']:>6}")
print("  model2 peak_ratio:", reg2["peak_ratio"])
print("\n== exposure top10 ==")
for e in expo[:10]:
    print(f"  {e['exp_loss_riders']:>6}  ({e['rain_pct']:>6}%)  {e['name']}")
print("  totals:", out["exposure_totals"])
print("\n== corr with rain_pct ==", {k: v["rain_pct"] for k, v in corr.items() if "rain_pct" in v})
