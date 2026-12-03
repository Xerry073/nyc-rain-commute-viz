"""M1b: 逐时口径的双模式雨弹性对照（与论文 5.2 的 FE 模型同构）。

单车: data/raw/citibike_2024{04,10}.zip（逐次记录）→ 日×时计数
地铁: data/raw/mta__network_hourly_2024{04,10}.json（全网逐时客流）
气象: data/raw/meteo_year.json（全年逐时降水）
模型: log(y+1) = a + rain + hour FE + month FE + dow FE，按日聚类稳健标准误
      rain 分别用「雨时(>=0.1mm) 二值」与「mm 连续」两种口径。
"""
import json, os, zipfile
import numpy as np
import pandas as pd

ROOT = r"C:\Users\Book14\Desktop\可视化论文"
RAW = os.path.join(ROOT, "data", "raw")
OUT = os.path.join(ROOT, "paper", "analysis")
os.makedirs(OUT, exist_ok=True)
COLS = ["started_at"]

# ---------- 单车逐时 ----------
def scan(path):
    parts = []
    with zipfile.ZipFile(path) as zf:
        for name in sorted(n for n in zf.namelist() if n.lower().endswith(".csv")):
            with zf.open(name) as fh:
                for chunk in pd.read_csv(fh, usecols=COLS, dtype=str, chunksize=1_500_000):
                    chunk["date"] = chunk["started_at"].str.slice(0, 10)
                    chunk["hour"] = chunk["started_at"].str.slice(11, 13).astype("int8")
                    parts.append(chunk.groupby(["date", "hour"], observed=True).size()
                                 .reset_index(name="n"))
    return pd.concat(parts, ignore_index=True).groupby(["date", "hour"], observed=True)["n"].sum().reset_index()


bike = pd.concat([scan(os.path.join(RAW, z)) for z in ("citibike_202404.zip", "citibike_202410.zip")],
                 ignore_index=True)
dates = pd.date_range("2024-04-01", "2024-04-30").tolist() + pd.date_range("2024-10-01", "2024-10-31").tolist()
grid = pd.MultiIndex.from_product([[d.strftime("%Y-%m-%d") for d in dates], range(24)],
                                  names=["date", "hour"]).to_frame(index=False)
bike = grid.merge(bike, on=["date", "hour"], how="left").fillna({"n": 0})

# ---------- 地铁逐时 ----------
def mta_hourly(path):
    rows = json.load(open(path, encoding="utf-8"))
    df = pd.DataFrame(rows)
    df = df.rename(columns={"d": "ts", "hh": "hour", "r": "n"})
    df["date"] = df["ts"].str.slice(0, 10)
    df["hour"] = df["hour"].astype(int)
    df["n"] = df["n"].astype(float)
    return df.groupby(["date", "hour"], as_index=False)["n"].sum()


mta = pd.concat([mta_hourly(os.path.join(RAW, "mta__network_hourly_202404.json")),
                 mta_hourly(os.path.join(RAW, "mta__network_hourly_202410.json"))], ignore_index=True)

# ---------- 气象逐时 ----------
met = json.load(open(os.path.join(RAW, "meteo_year.json"), encoding="utf-8"))
wx = pd.DataFrame({"ts": met["hourly"]["time"], "precip": met["hourly"]["precipitation"]})
wx["date"] = wx["ts"].str.slice(0, 10)
wx["hour"] = wx["ts"].str.slice(11, 13).astype(int)
wx["precip"] = wx["precip"].fillna(0.0)

def prep(df, label):
    d = df.merge(wx[["date", "hour", "precip"]], on=["date", "hour"], how="left")
    d["precip"] = d["precip"].fillna(0.0)
    d["month"] = d["date"].str.slice(5, 7)
    d["dow"] = pd.to_datetime(d["date"]).dt.dayofweek
    d["weekend"] = d["dow"] >= 5
    d["rain_bin"] = (d["precip"] >= 0.1).astype(float)
    d["name"] = label
    return d

data = pd.concat([prep(bike, "bike"), prep(mta, "subway")], ignore_index=True)
data.to_csv(os.path.join(OUT, "hourly_panel.csv"), index=False, encoding="utf-8")

def fit(df, rain_col):
    y = np.log(df["n"].values + 1.0)
    X = [np.ones(len(df))]
    names = ["const"]
    for h in range(1, 24):
        X.append((df["hour"] == h).astype(float).values); names.append(f"h{h}")
    for m in sorted(df["month"].unique())[1:]:
        X.append((df["month"] == m).astype(float).values); names.append(f"m{m}")
    for d in sorted(df["dow"].unique())[1:]:
        X.append((df["dow"] == d).astype(float).values); names.append(f"d{d}")
    X.append(df[rain_col].values.astype(float)); names.append(rain_col)
    X = np.column_stack(X)
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    e = y - X @ beta
    A = np.linalg.inv(X.T @ X)
    # 按日聚类
    g = df["date"].values
    S = np.zeros((X.shape[1], X.shape[1]))
    for gid in np.unique(g):
        idx = g == gid
        Xg, eg = X[idx], e[idx]
        S += (Xg * eg[:, None]).T @ (Xg * eg[:, None])
    V = A @ S @ A
    se = np.sqrt(np.diag(V))
    i = names.index(rain_col)
    yhat = X @ beta
    r2 = 1 - ((y - yhat) ** 2).sum() / ((y - y.mean()) ** 2).sum()
    return {"coef": float(beta[i]), "se": float(se[i]), "t": float(beta[i] / se[i]),
            "pct": float((np.exp(beta[i]) - 1) * 100), "r2": float(r2), "n": len(df)}

res = []
for (name, sub), seg in [((k, v), k) for k, v in data.groupby("name")]:
    for label, s in [("all", sub), ("weekday", sub[~sub.weekend]), ("weekend", sub[sub.weekend])]:
        for rcol in ("rain_bin", "precip"):
            r = fit(s, rcol)
            r.update({"mode": name, "seg": label, "rain_spec": rcol,
                      "rain_units": "binary>=0.1mm" if rcol == "rain_bin" else "mm"})
            res.append(r)

print(f"{'mode':7}{'seg':9}{'spec':9}{'n':>6}{'r2':>7}{'pct':>9}{'t':>7}")
for r in res:
    print(f"{r['mode']:7}{r['seg']:9}{r['rain_spec']:9}{r['n']:>6}{r['r2']:>7.3f}{r['pct']:>9.2f}{r['t']:>7.2f}")

json.dump(res, open(os.path.join(OUT, "out_m1b.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("written out_m1b.json")
