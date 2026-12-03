"""M1: Citi Bike 日级降雨弹性，并与地铁同一 61 天做对照。

数据: data/raw/citibike_202404.zip / citibike_202410.zip（逐次记录，流式读，不解压）
      data/processed/daily.json（366 天：全网地铁日客流 + 日降雨）
输出: paper/analysis/out_m1.json

模型: log(y) = a + b*rain_mm + 月 FE + 星期 FE, HC1 稳健标准误
      报告 b 的百分比形式 (exp(b)-1)*100 与 t 值；另给「雨日(>=0.1mm) vs 晴日」的调整后比值。
分样本: 全部 / 工作日 / 周末 / 会员 / 散客 / 电单车 / 普通车 / 地铁(同窗口) / 地铁工作日 / 地铁周末
"""
import json, os, zipfile, sys
import numpy as np
import pandas as pd

ROOT = r"C:\Users\Book14\Desktop\可视化论文"
RAW = os.path.join(ROOT, "data", "raw")
PROC = os.path.join(ROOT, "data", "processed")
OUT = os.path.join(ROOT, "paper", "analysis")
os.makedirs(OUT, exist_ok=True)

ZIPS = ["citibike_202404.zip", "citibike_202410.zip"]
COLS = ["rideable_type", "started_at", "member_casual"]


def scan_zip(path):
    """返回 (date, hour, member_casual, rideable_type) 的计数表。"""
    parts = []
    with zipfile.ZipFile(path) as zf:
        names = sorted(n for n in zf.namelist() if n.lower().endswith(".csv"))
        for name in names:
            with zf.open(name) as fh:
                for chunk in pd.read_csv(fh, usecols=COLS, dtype=str, chunksize=1_000_000):
                    chunk["date"] = chunk["started_at"].str.slice(0, 10)
                    chunk["hour"] = chunk["started_at"].str.slice(11, 13).astype("int8")
                    g = (chunk.groupby(["date", "hour", "member_casual", "rideable_type"],
                                       observed=True).size().reset_index(name="n"))
                    parts.append(g)
            print("   done", os.path.basename(name), len(parts), "chunks", flush=True)
    return pd.concat(parts, ignore_index=True).groupby(
        ["date", "hour", "member_casual", "rideable_type"], observed=True)["n"].sum().reset_index()


def ols(y, X, names):
    y = np.asarray(y, dtype=float)
    X = np.asarray(X, dtype=float)
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ beta
    n, k = X.shape
    A = np.linalg.inv(X.T @ X)
    S = (X * (resid ** 2)[:, None]).T @ X
    V = (n / (n - k)) * A @ S @ A
    se = np.sqrt(np.diag(V))
    t = beta / se
    yhat = X @ beta
    r2 = 1 - ((y - yhat) ** 2).sum() / ((y - y.mean()) ** 2).sum()
    out = {}
    for i, nm in enumerate(names):
        out[nm] = {"coef": round(float(beta[i]), 5), "se": round(float(se[i]), 5),
                   "t": round(float(t[i]), 2), "pct": round(float((np.exp(beta[i]) - 1) * 100), 2)}
    return out, round(float(r2), 4), n


def design(df, month_col="month", dow_col="dow"):
    months = sorted(df[month_col].unique())
    dows = sorted(df[dow_col].unique())
    X = [np.ones(len(df))]
    names = ["const"]
    for m in months[1:]:
        X.append((df[month_col] == m).astype(float).values)
        names.append("m_" + str(m))
    for d in dows[1:]:
        X.append((df[dow_col] == d).astype(float).values)
        names.append("dow_" + str(d))
    return np.column_stack(X), names


def fit(df, label, ycol, controls=("month", "dow")):
    Xc, cnames = design(df, controls[0], controls[1])
    X = np.column_stack([Xc, df["rain_mm"].values])
    names = cnames + ["rain_mm"]
    y = np.log(df[ycol].values)
    coefs, r2, n = ols(y, X, names)
    r = coefs["rain_mm"]
    # 二值口径：用月×星期均值标准化的雨日/晴日比值
    key = df["month"].astype(str) + "_" + df["dow"].astype(str)
    adj = df[ycol] / df.groupby(key)[ycol].transform("mean")
    rain_day = df["rain_mm"] >= 0.1
    ratio = (adj[rain_day].mean() / adj[~rain_day].mean() - 1) * 100
    return {"label": label, "n": n, "r2": r2, "pct_per_mm": r["pct"],
            "t": r["t"], "rain_day_vs_dry_pct": round(float(ratio), 2),
            "rain_days": int(rain_day.sum())}


print("== scanning citibike ==", flush=True)
tabs = []
for z in ZIPS:
    print(" zip", z, flush=True)
    t = scan_zip(os.path.join(RAW, z))
    t["month"] = t["date"].str.slice(0, 7)
    tabs.append(t)
tab = pd.concat(tabs, ignore_index=True)
tab.to_parquet(os.path.join(OUT, "bike_scan.parquet")) if False else None

# 日级
daily = (tab.groupby("date")["n"].sum().rename("trips")
         .to_frame()
         .join(tab[tab.member_casual == "member"].groupby("date")["n"].sum().rename("member"))
         .join(tab[tab.member_casual == "casual"].groupby("date")["n"].sum().rename("casual"))
         .join(tab[tab.rideable_type == "electric_bike"].groupby("date")["n"].sum().rename("ebike"))
         .join(tab[tab.rideable_type == "classic_bike"].groupby("date")["n"].sum().rename("classic")))
daily = daily.reset_index()
daily["date"] = pd.to_datetime(daily["date"])
daily["month"] = daily["date"].dt.month
daily["dow"] = daily["date"].dt.dayofweek
daily["is_weekend"] = daily["dow"] >= 5

wx = pd.DataFrame(json.load(open(os.path.join(PROC, "daily.json"), encoding="utf-8")))
wx["date"] = pd.to_datetime(wx["date"])
m = daily.merge(wx[["date", "rain_mm", "temp_avg", "is_anomaly", "anomaly_reason"]], on="date", how="left")
m.to_csv(os.path.join(OUT, "bike_daily.csv"), index=False, encoding="utf-8")

# 地铁同窗口（Apr + Oct）
sub = wx[wx["date"].dt.month.isin([4, 10])].copy()
sub["month"] = sub["date"].dt.month
sub["dow"] = sub["date"].dt.dayofweek
sub["is_weekend"] = sub["dow"] >= 5

res = []
res.append(fit(m, "bike_all", "trips"))
res.append(fit(m[~m.is_weekend], "bike_weekday", "trips"))
res.append(fit(m[m.is_weekend], "bike_weekend", "trips"))
res.append(fit(m, "bike_member", "member"))
res.append(fit(m, "bike_casual", "casual"))
res.append(fit(m, "bike_ebike", "ebike"))
res.append(fit(m, "bike_classic", "classic"))
res.append(fit(sub, "subway_same_window", "total"))
res.append(fit(sub[~sub.is_weekend], "subway_weekday", "total"))
res.append(fit(sub[sub.is_weekend], "subway_weekend", "total"))

print("\n== elasticity (log-linear, month+dow FE, HC1) ==")
print("label".ljust(22), "n".rjust(4), "r2".rjust(6), "%/mm".rjust(8), "t".rjust(7), "rainday%".rjust(9), "raindays".rjust(8))
for r in res:
    print(r["label"].ljust(22), str(r["n"]).rjust(4), str(r["r2"]).rjust(6),
          str(r["pct_per_mm"]).rjust(8), str(r["t"]).rjust(7),
          str(r["rain_day_vs_dry_pct"]).rjust(9), str(r["rain_days"]).rjust(8))

# 小时曲线（雨日 vs 晴日，按工作日/周末拆分）
tab["date"] = pd.to_datetime(tab["date"])
tab = tab.merge(wx[["date", "rain_mm"]], on="date", how="left")
tab["rain_day"] = tab["rain_mm"] >= 0.1
tab["is_weekend"] = tab["date"].dt.dayofweek >= 5
prof = (tab.groupby(["is_weekend", "rain_day", "hour"])["n"].sum().reset_index())
prof.to_csv(os.path.join(OUT, "bike_hourly_profile.csv"), index=False, encoding="utf-8")

json.dump({"models": res,
           "bike_daily_total": int(m["trips"].sum()),
           "bike_days": len(m),
           "bike_rain_days": int((m["rain_mm"] >= 0.1).sum()),
           "subway_window_total": int(sub["total"].sum()),
           "daily_table": m[["date", "trips", "rain_mm", "is_weekend", "temp_avg"]].assign(
               date=lambda d: d["date"].dt.strftime("%Y-%m-%d")).to_dict("records")},
          open(os.path.join(OUT, "out_m1.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=2)
print("\nwritten", os.path.join(OUT, "out_m1.json"))
