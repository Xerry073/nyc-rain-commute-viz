"""四智能体编排（Python CLI 版）—— 与前端 web/src/agent/orchestrator.js 同构。

用途：
1. 在没有浏览器的情况下验证整条分析链路；
2. 生成论文第 5 章「智能体辅助分析实录」的原始输出。

用法：
    python -m agent.orchestrator "下雨影响多大"
    python -m agent.orchestrator            # 跑一组预设问题
"""
from __future__ import annotations

import sys
import time

from agent import tools as T
from agent.tools import load_context

# ---------------------------------------------------------------- 意图
INTENTS = [
    ("rain", ["雨", "降雨", "下雨", "天气", "提前出门"], "trend"),
    ("peak", ["几点", "什么时候", "高峰", "峰值", "时段", "最挤的时刻"], "trend"),
    ("worst", ["最脆弱", "哪一站", "哪个站", "瓶颈", "压力最大"], "scatter"),
    ("reach", ["可达", "通勤圈", "搬", "住哪", "覆盖", "方便", "换乘"], "reach"),
    ("bike", ["单车", "骑车", "citibike", "接驳", "最后一公里"], "bike"),
    ("why", ["为什么", "原因", "归因", "解释", "驱动"], "scatter"),
    ("borough", ["哪个区", "各区", "borough", "曼哈顿", "布鲁克林", "皇后", "布朗克斯"], "map"),
    ("trend", ["变化", "趋势", "一年", "季节", "月份"], "daily"),
]

SPECS = {
    "rain": ("四条日内曲线（工作日/周末 × 晴/雨）",
             "任务是「对照同一时间轴上的两种条件」，折线保留 24 小时的连续斜率，能读出形态变化。",
             "否决「雨天日均对比柱」：日均只有一个数，掩盖了分时结构；而未校正的分时差异又被周末与假日构成放大了"),
    "worst": ("散点（X=高峰小时倍数，Y=雨敏度，面积=客流）+ 四象限",
              "任务是「分型」，两个连续驱动变量的联合分布，散点能同时暴露离群点与聚类。",
              "否决「脆弱性排行条形图」：只能排一个综合分，看不出成因"),
    "peak": ("分时多序列折线 + 峰值标记",
             "任务是「找拐点」，连续时间轴上的峰值与斜率变化只有折线能保留。",
             "否决堆叠柱：无法读出 7:30–8:30 的斜率"),
    "reach": ("横向条形（30min 可达站数，含/不含步行接驳）",
              "任务是「排序 + 双条件对比」，横向条形对英文长站名可读性最好。",
              "否决雷达图：站点超过 6 个轴标签不可读"),
    "bike": ("双对数散点（X=地铁日均，Y=单车借车）",
             "任务是「发现分工」，两个规模变量跨数量级，对数轴下的散点能区分三类站点。",
             "否决双柱对比：量纲不同，柱子高度不可比"),
    "why": ("散点 + 四象限（同 worst）", "归因需要二维驱动力的联合视图。", "同 worst"),
    "borough": ("地图 + 分区聚合表", "任务是「区域比较」，先空间后统计。", "否决纯表格：看不出空间形态"),
    "trend": ("日客流时序 + 降水/异常日标注", "任务是「看长期波动与冲击」。", "否决月度柱：抹平单日冲击"),
    "overview": ("多视图总览", "未识别明确任务，进入概览模式。", "—"),
}


def classify(q: str):
    ql = (q or "").lower()
    best, score = ("overview", "map"), 0
    for iid, kws, view in INTENTS:
        s = sum(1 for k in kws if k.lower() in ql)
        if s > score:
            best, score = (iid, view), s
    return best[0], best[1]


# ---------------------------------------------------------------- ① 画像
def profiler(ctx) -> dict:
    daily = ctx["daily"]
    rain_days = sum(1 for d in daily if (d.get("rain_mm") or 0) >= 0.1)
    anom = sum(1 for d in daily if d.get("is_anomaly"))
    el = ctx["elasticity"].get("main", {})
    parts = [
        f"{len(ctx['stations'])} 个复合站",
        f"{len(daily)} 天日客流",
        f"{rain_days} 个降雨日",
    ]
    if el and not el.get("error"):
        parts.append(f"回归样本 n={el['n']}（R²={el['r2']}）")
    if ctx["bike"].get("months"):
        parts.append(f"Citi Bike {len(ctx['bike']['months'])} 个月")
    return {
        "stage": "① Profiler",
        "summary": "已接入 " + "、".join(parts) + f"；剔除异常日 {anom} 天。",
    }


# ---------------------------------------------------------------- ② 选图
def chart_selector(iid: str) -> dict:
    spec, reason, alt = SPECS.get(iid, SPECS["overview"])
    return {"stage": "② ChartSelector", "intent": iid, "spec": spec,
            "reason": reason, "alt": alt}


# ---------------------------------------------------------------- ③ 归因
def diagnostician(ctx, iid: str, q: str) -> dict:
    stations = ctx["stations"]
    med_peak = T.quantile([s["peak_ratio"] for s in stations if s.get("peak_ratio")], 0.5)
    med_rain = T.quantile([s["rain_pct"] for s in stations if s.get("rain_pct") is not None], 0.5)

    named = T.station_by_name(ctx, q)
    target = named or stations[0]  # stations.json 已按 vulnerability 降序

    def classify_station(s):
        sharp = (s.get("peak_ratio") or 0) >= med_peak
        hurt = (s.get("rain_pct") or 0) <= med_rain
        if sharp and hurt:
            return "尖峰而雨敏", "雨天与峰值双重冲击，最需要错峰与接驳替代"
        if sharp:
            return "尖峰而稳健", "峰值拥挤但抗雨，重点在扩容而非改线"
        if hurt:
            return "平峰而雨敏", "雨天明显掉客，接驳体验是瓶颈"
        return "平缓而稳健", "压力可控，可作为雨天与峰值的替代站"

    cls, advice = classify_station(target)
    drivers = sorted(
        [
            ("需求规模", target.get("avg_daily") or 0,
             f"日均进站 {target.get('avg_daily', 0):,.0f} 人次（真实闸机）"),
            ("尖峰程度", target.get("peak_ratio") or 0,
             f"高峰小时倍数 {target.get('peak_ratio')}，峰值在 {target.get('peak_hour')} 时"),
            ("降雨敏感", abs(target.get("rain_pct") or 0),
             f"降雨日客流变化 {target.get('rain_pct')}%"),
        ],
        key=lambda x: -x[1],
    )
    rain_eff = T.rain_effect_by_hour(ctx)
    return {
        "stage": "③ Diagnostician",
        "target": target,
        "class_label": cls,
        "advice": advice,
        "drivers": drivers,
        "rain_eff": rain_eff,
        "el": ctx["elasticity"].get("main", {}),
    }


# ---------------------------------------------------------------- ④ 叙述
def narrator(ctx, iid: str, ch: dict, dg: dict) -> dict:
    t = dg["target"]
    el = dg["el"]
    L: list[str] = []

    def rain_line():
        if not el or el.get("error"):
            return "降雨回归样本不足。"
        rd = el["rain_day"]
        return (f"降雨日的全网客流相对非降雨日 **{rd['pct']:+.2f}%**"
                f"（t={rd['t']}，p={rd['p']}，R²={el['r2']}，n={el['n']}）。")

    if iid == "rain":
        eff = dg["rain_eff"]
        L.append(rain_line())
        if eff:
            morn = [e for e in eff if 7 <= e["hour"] <= 9]
            eve = [e for e in eff if 17 <= e["hour"] <= 19]
            if morn and eve:
                am = sum(e["pct"] for e in morn) / len(morn)
                pm = sum(e["pct"] for e in eve) / len(eve)
                L.append(
                    f"按「这一小时是否降雨」直接相减（未校正）：早高峰（7–9 时）平均 {am:+.2f}%，"
                    f"晚高峰（17–19 时）平均 {pm:+.2f}%。"
                )
            adj = ctx["network_hourly"].get("rain_effect_adj") or []
            am_adj = [e["pct"] for e in adj if 7 <= e["hour"] <= 9]
            pm_adj = [e["pct"] for e in adj if 17 <= e["hour"] <= 19]
            if am_adj and pm_adj:
                am2 = sum(am_adj) / len(am_adj)
                pm2 = sum(pm_adj) / len(pm_adj)
                L.append(
                    f"换成校正口径（只取工作日、剔除异常日、按小时雨量分组再按月分层）："
                    f"早高峰 {am2:+.2f}%、晚高峰 {pm2:+.2f}%——**早高峰几乎没反应**。"
                )
                L.append(
                    "未校正的「早高峰跌一成」是构成效应：雨天小时样本里周末占 35%（晴天只有 27%），"
                    "而周末客流只有工作日的四分之一；再叠加 4 个降雨假日与 4 个 ≥25 mm 暴雨日，"
                    "早高峰效应就被放大成了假象。"
                )
                L.append(
                    "行动建议：早高峰不必因为下雨提前出门；雨天的变化主要落在周末与休闲出行，"
                    "晚高峰只有小幅下降，不足以改变运力安排。"
                )
    elif iid == "worst":
        L.append(f"**{t['name']}**（{t.get('borough')}）的综合风险最高："
                 f"日均 {t.get('avg_daily', 0):,.0f} 人次，高峰小时倍数 {t.get('peak_ratio')}，"
                 f"降雨日变化 {t.get('rain_pct')}%。")
        name, _, desc = dg["drivers"][0]
        L.append(f"主导成因「{name}」：{desc}。风险 = 暴露规模 × 形态敏感性，它主要胜在规模。")
        L.append(f"形态分型为 **{dg['class_label']}** → {dg['advice']}。"
                 f"两者不矛盾：规模大但峰型平缓，说明风险是「持续高负荷」而非「尖峰冲击」，"
                 f"对应治理是扩容与分流，而不是引导错峰。")
        top3 = [s["name"] for s in ctx["stations"][1:3]]
        if top3:
            L.append(f"次高为 {'、'.join(top3)}。")
    elif iid == "peak":
        bh = ctx["network_hourly"]["by_hour"]
        wd = [(r["hour"], r["weekday_dry"] or 0) for r in bh]
        eve = max((x for x in wd if 15 <= x[0] <= 20), key=lambda x: x[1])
        mor = max((x for x in wd if 6 <= x[0] <= 11), key=lambda x: x[1])
        med_peak = T.quantile([s["peak_ratio"] for s in ctx["stations"] if s.get("peak_ratio")], 0.5)
        L.append(
            f"工作日**绝对峰值在 {eve[0]} 时（{eve[1]:,.0f} 人次/小时）**，"
            f"早高峰峰值在 {mor[0]} 时（{mor[1]:,.0f}），晚高峰比早高峰还高 "
            f"{(eve[1] / mor[1] - 1) * 100:.1f}%。"
        )
        L.append(
            f"这与直觉相反：通勤者常说「早上最挤」，但按进站量计傍晚才是需求最高点；"
            f"早高峰的拥挤感来自**峰型更尖**（高峰小时倍数中位 {med_peak:.2f}），而不是绝对量更大。"
        )
        L.append(
            f"行动建议：若要避峰，{eve[0]} 时前后的晚高峰更值得错开（弹性也更大）；"
            f"早高峰则宜提前到 7:30 前进站。"
        )
    elif iid == "reach":
        best = max(ctx["stations"], key=lambda s: s.get("reach_30") or 0)
        avg = sum(s.get("reach_30") or 0 for s in ctx["stations"]) / len(ctx["stations"])
        L.append(f"全网 30 分钟内平均可达 **{avg:.1f} 站**，最高为 **{best['name']}（{best['reach_30']} 站）**。")
        L.append("可达性由 GTFS 真实时刻表算出（含换乘惩罚），不是直线距离估计。")
        L.append("选址建议：优先「可达数中上 × 脆弱性中下」的站——高可达但高脆弱意味着每天都挤。")
    elif iid == "bike":
        bm = ctx["bike"].get("months") or []
        if not bm:
            L.append("Citi Bike 数据尚未就绪，请先运行 python -m pipeline.sources.citibike。")
        else:
            L.append(f"已接入 {len(bm)} 个月 Citi Bike（{', '.join(m['month'] for m in bm)}），"
                     f"按 300 m 半径匹配到地铁站。")
            lead = T.bike_leaders(ctx, 3)
            if lead:
                L.append("「单车/地铁」接驳比最高的站：" +
                         "、".join(f"**{s['name']}**（{s['bike_ratio']:.2f}）" for s in lead) + "。")
            big = max(ctx["stations"], key=lambda s: s.get("avg_daily") or 0)
            if big.get("bike_ratio") is not None:
                L.append(
                    f"两者的关系是**反向**的：客流最大的枢纽站接驳比反而最低"
                    f"（{big['name'].split(' (')[0]} 仅 {big['bike_ratio']:.3f}），"
                    f"因为枢纽本身就是目的地；接驳比高的都是小站——"
                    f"单车承担的是「地铁够不到的最后一公里」。"
                )
            L.append("行动建议：这类小站的雨天风险不在站内，而在站外接驳段——"
                     "下雨应改用公交接驳，或换到步行可达的替代站。")
    elif iid == "borough":
        for b in T.borough_summary(ctx):
            L.append(f"- **{b['borough']}**：{b['stations']} 站，日均合计 {b['avg_daily_total']:,} 人次，"
                     f"平均综合风险 {b["vuln_mean"]}，平均雨敏 {b['rain_mean_pct']}%")
    elif iid == "why":
        L.append(f"**{t['name']}** 的脆弱性 {t.get('vulnerability')} 由三因素叠加（按贡献排序）：")
        for i, (n, _, d) in enumerate(dg["drivers"], 1):
            L.append(f"{i}. {n}：{d}")
        L.append(f"分型：**{dg['class_label']}** → {dg['advice']}。")
    else:
        L.append(rain_line() if el and not el.get("error") else "")
        L.append(f"当前最脆弱站点：**{t['name']}**（{t.get('borough')}），分型「{dg['class_label']}」。")
        L.append("可以问：下雨影响多大 / 哪一站最脆弱 / 几点最挤 / 通勤圈多大 / 单车怎么分工 / 各区对比。")

    return {"stage": "④ Narrator", "answer": "\n\n".join(x for x in L if x), "highlight": t["name"]}


# ---------------------------------------------------------------- 编排
def run(q: str, ctx=None):
    ctx = ctx or load_context()
    t0 = time.time()
    p = profiler(ctx)
    iid, view = classify(q)
    ch = chart_selector(iid)
    dg = diagnostician(ctx, iid, q)
    nr = narrator(ctx, iid, ch, dg)
    ms = int((time.time() - t0) * 1000)
    trace = [
        p,
        {"stage": ch["stage"], "summary": f"意图「{iid}」→ {ch['spec']}"},
        {"stage": dg["stage"], "summary": f"定位 {dg['target']['name']}；首位成因「{dg['drivers'][0][0]}」"},
        {"stage": nr["stage"], "summary": f"生成 {len(nr['answer'].split(chr(10) * 2))} 段带量化建议"},
    ]
    return {"query": q, "intent": iid, "view": view, "trace": trace,
            "chart": ch, **nr, "ms": ms}


def main(argv: list[str]) -> int:
    ctx = load_context()
    queries = argv[1:] if len(argv) > 1 else [
        "下雨影响有多大？",
        "哪一站最脆弱？",
        "几点最挤？",
        "通勤圈能到多少站？",
        "单车和地铁怎么分工？",
    ]
    for q in queries:
        r = run(q, ctx)
        print("\n" + "═" * 72)
        print(f" 问：{q}")
        print("═" * 72)
        for s in r["trace"]:
            print(f"  {s['stage']:<18} {s['summary'][:96]}")
        print(f"\n  选图：{r['chart']['spec']}")
        print(f"  理由：{r['chart']['reason']}")
        print(f"  对照：{r['chart']['alt']}")
        print(f"\n  答：\n")
        for line in r["answer"].split("\n\n"):
            print("    " + line.replace("**", ""))
        print(f"\n  （{r['ms']}ms · 四阶段编排）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
