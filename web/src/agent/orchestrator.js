/**
 * 四智能体编排（真实数据版）。
 *
 * ① Profiler      扫描数据，报告可用维度与覆盖度
 * ② ChartSelector 意图 × 数据维度 → 图表规格（含「被否决的方案」）
 * ③ Diagnostician 实体解析 + 多维下钻，产出按贡献排序的归因链
 * ④ Narrator      按角色生成带量化数字的行动建议
 *
 * 纯函数、可审计、无网络依赖；每一阶段都能被替换成 LLM 推理而不改骨架。
 */

import { classifyStation, median, fmt, compact } from '../model.js'
import { buildRouter } from '../router.js'

// ---------------------------------------------------------------- 角色
export const ROLES = [
  { id: 'rider', label: '乘客', hint: '我该怎么走' },
  { id: 'ops', label: '运营', hint: '今天怎么调度' },
  { id: 'planner', label: '规划', hint: '该不该扩容' },
  { id: 'researcher', label: '研究者', hint: '结论站得住吗' },
]

// 每个角色的起手问题不同：问的东西应该是这个角色真正会问的
export const ROLE_CHIPS = {
  rider: ['早上 8 点哪个站最挤？', '几点出门能避开高峰？', '下雨要不要提前走？', '从这站怎么去法拉盛？', '哪些站雨天反而更空？'],
  ops: ['晚高峰比早高峰高多少？', '雨天客流会掉多少？', '哪几个站最需要限流？', '暴雨天哪几站掉得最多？', '哪些站换乘压力最大？'],
  planner: ['哪类站最脆弱？', '扩容应该优先哪些站？', '30 分钟可达最差的是哪？', '单车接驳最高的站有哪些？', '早高峰的雨效到底有多大？'],
  researcher: ['为什么早高峰的结论会反转？', '口径差到底差在哪？', '降雨效应显著吗？', '构成效应有多大？', '这站的归因链是什么？'],
}

// ---------------------------------------------------------------- 会话记忆
export function createMemory() {
  return { lastStation: null, lastIntent: null, lastQuery: '', turns: [] }
}

// ---------------------------------------------------------------- ① 画像
export function profiler(ctx) {
  const { stations, daily, elasticity, bike } = ctx
  const rainDays = (daily || []).filter((d) => (d.rain_mm || 0) >= 0.1).length
  const anom = (daily || []).filter((d) => d.is_anomaly).length
  const dims = [
    `${stations.length} 个复合站`,
    `${daily?.length || 0} 天日客流`,
    `${rainDays} 个降雨日`,
    `回归样本 n=${elasticity?.main?.n ?? 0}`,
  ]
  if (bike?.months?.length) {
    dims.push(`${bike.months.length} 个月 Citi Bike（${bike.months.map((m) => m.month).join('、')}）`)
  }
  return {
    stage: 'Profiler',
    summary: dims.join('；') + `。已剔除 ${anom} 个异常日参与主分析。`,
    rainDays,
    anomalyDays: anom,
    granularity: { spatial: '复合站 / ~1.1km 网格', temporal: '小时（回归用日）' },
  }
}

// ---------------------------------------------------------------- ② 意图与实体
const INTENTS = [
  {
    id: 'rain', view: 'trend',
    kw: [['雨', 3], ['降雨', 3], ['雨天', 3], ['下雨', 2], ['降水', 2], ['天气', 2], ['提前出门', 2], ['提前', 2],
      ['雨日', 3], ['降雨日', 3], ['季节', 2], ['月份', 2], ['全年', 2]],
  },
  {
    id: 'peak', view: 'trend',
    kw: [['几点', 3], ['什么时候', 2], ['高峰', 2], ['峰值', 2], ['时段', 2], ['时刻', 2],
      ['最挤', 3], ['最忙', 2], ['拥挤', 2], ['避峰', 3]],
  },
  {
    id: 'worst', view: 'scatter',
    kw: [['最脆弱', 3], ['哪一站', 2], ['哪个站', 2], ['瓶颈', 2], ['压力最大', 3], ['风险最高', 3], ['压力', 1], ['第二', 2], ['第三', 2]],
  },
  {
    id: 'reach', view: 'reach',
    kw: [['可达', 3], ['通勤圈', 2], ['搬', 2], ['住哪', 2], ['覆盖', 2], ['换乘', 1], ['通勤', 1], ['方便', 1], ['步行', 1], ['步行接驳', 3]],
  },
  {
    id: 'bike', view: 'bike',
    kw: [['单车', 3], ['骑车', 3], ['citibike', 3], ['慢行', 2], ['最后一公里', 3]],
  },
  {
    id: 'travel', view: 'reach',
    kw: [['怎么出行', 8], ['怎么走', 8], ['怎么去', 6], ['怎么到', 6], ['坐什么', 6], ['乘什么', 6],
      ['哪条线', 6], ['几号线', 6], ['怎么出门', 6], ['通勤路线', 6], ['出行', 3], ['换乘到', 4]],
  },
  {
    id: 'why', view: 'scatter',
    kw: [['为什么', 3], ['原因', 3], ['归因', 3], ['解释', 2], ['怎么会', 3], ['驱动', 2], ['凭什么', 2]],
  },
]

const PRONOUN = /(它|这站|这一站|该站|这个站|这座站|那站|那座站|那里|这儿|这个车站)/

export function findStation(query, stations) {
  if (!stations?.length) return null
  const q = String(query || '').toLowerCase()
  let best = null
  for (const s of stations) {
    const full = String(s.name || '').toLowerCase()
    const base = full.split(' (')[0]
    if (!full) continue
    if (q.includes(full)) return s
    if (base.length >= 4 && q.includes(base) && (!best || base.length > best.len)) best = { s, len: base.length }
  }
  return best?.s || null
}

export function classify(query, stations, mem) {
  const q = String(query || '').toLowerCase()
  const station = findStation(q, stations)
  const hourM = q.match(/(\d{1,2})\s*[点时]|(\d{1,2}):00/)
  const hour = hourM ? parseInt(hourM[1] || hourM[2], 10) : null
  const negRain = /不(下雨|降雨)|没(下雨|降雨)/.test(q)

  const scored = INTENTS.map((t) => ({
    ...t,
    score: t.kw.reduce((s, [k, w]) => s + (q.includes(k) ? w : 0), 0),
  }))
  if (negRain) {
    const r = scored.find((s) => s.id === 'rain')
    if (r) r.score = Math.max(0, r.score - 4)
  }
  const stationQ = /哪个站|哪一站|哪个车站|哪些站/.test(q)
  if (stationQ) {
    const w = scored.find((s) => s.id === 'worst')
    if (w) w.score += 3
  }
  if (hour != null && !stationQ && /挤|高峰|客流|人多/.test(q)) {
    const p = scored.find((s) => s.id === 'peak')
    if (p) p.score += 2
  }
  if ((station || PRONOUN.test(q)) && /为什么|原因|归因|怎么|凭什么|解释/.test(q)) {
    // 提到站名/指代、且在问原因时，归因类问题更可能是「这一站怎么样」
    const w = scored.find((s) => s.id === 'why')
    if (w) w.score += 3
  }
  if (/单车|骑车|citibike/.test(q)) {
    const b = scored.find((s) => s.id === 'bike')
    if (b) b.score += 6
  }
  if (/怎么出行|怎么走|怎么去|怎么到|坐什么|乘什么|哪条线|几号线|通勤路线|怎么出门/.test(q)) {
    const tr = scored.find((s) => s.id === 'travel')
    if (tr) tr.score += 9
  }
  scored.sort((a, b) => b.score - a.score)
  const top = scored[0]
  const second = scored[1]
  const ambiguous = top.score >= 3 && second.score >= 3 && top.score - second.score <= 1
  const id = top.score > 0 ? top.id : 'overview'
  const confidence = top.score >= 4 ? 'high' : top.score >= 2 ? 'mid' : 'low'
  return {
    id,
    view: top.score > 0 ? top.view : 'map',
    score: top.score,
    confidence,
    ambiguous,
    options: ambiguous ? [top.id, second.id] : [],
    station,
    hour,
  }
}

const SPECS = {
  rain: {
    spec: '四序列折线（工作日晴/雨、周末晴/雨）+ 当前小时游标',
    reason:
      '任务是「同一时间轴上的条件对照」。四条线共享 24 小时横轴，晴/雨之间的竖直落差就是雨效，周末线则暴露出「周末出行更怕雨」的结构差异。',
    alt: '否决「雨天日均对比柱」：日均把早晚高峰的相反变化平均掉了，而这正是本数据集最有价值的地方',
  },
  peak: {
    spec: '分时多序列折线 + 峰值标记',
    reason: '任务是「找拐点」。连续时间轴上的峰值与斜率变化只有折线能保留。',
    alt: '否决堆叠柱：无法读出 7:30–8:30 的斜率',
  },
  worst: {
    spec: '散点（X=高峰小时倍数，Y=降雨日降幅，面积=日均客流）+ 四象限',
    reason:
      '任务是「分型」。两个连续驱动变量的联合分布，散点能同时暴露离群点与聚类；也是全系统唯一能容纳三个维度而不互相遮挡的编码。',
    alt: '否决「脆弱性排行条形图」：只能排一个综合分，看不出成因',
  },
  reach: {
    spec: '横向条形（30 分钟可达站点数，含/不含步行接驳双序列）',
    reason: '任务是「排序 + 双条件对比」。横向条形对英文长站名可读性最好。',
    alt: '否决雷达图：站点超过 6 个时轴标签不可读',
  },
  bike: {
    spec: '散点（X=地铁日均客流，Y=周边单车日借车量，对数轴）+ 接驳比标注',
    reason: '任务是「发现分工」。两个规模变量都跨数量级，对数轴下的散点能区分「地铁主导」「单车补位」「双高枢纽」。',
    alt: '否决双柱对比：量纲不同，柱子高度不可比',
  },
  travel: {
    spec: '站点卡片（线路 / 可达 / 换乘）+ 可达范围图',
    reason: '任务是「怎么走」：先用线路与 30 分钟可达圈回答「能去哪」，再用换乘占比与高峰负荷说明「怎么走更稳」。',
    alt: '否决直接画两点路径：未给终点时生成不了路线，而且它是导航查询，不是本系统的分析对象',
  },
  overview: {
    spec: '地图 + 时序 + 散点 + 矩阵的多视图总览',
    reason: '未识别到明确任务，进入概览模式，由用户筛选后自行聚焦。',
    alt: '—',
  },
}

export function chartSelector(intent, profile) {
  const s = SPECS[intent.id] || SPECS.overview
  return {
    stage: 'ChartSelector',
    intent: intent.id,
    view: intent.view,
    ...s,
    dataFit: `数据粒度：空间「${profile.granularity.spatial}」、时间「${profile.granularity.temporal}」，与所选编码匹配。`,
  }
}

// ---------------------------------------------------------------- ③ 归因
function pickTarget(ctx, intent, station, mem, selected, query) {
  const list = ctx.stations || []
  const byId = (id) => list.find((s) => s.name === id || s.id === id)
  const byVuln = [...list].sort((a, b) => (b.vulnerability || 0) - (a.vulnerability || 0))
  const sel = selected ? byId(selected) : null
  const last = mem?.lastStation ? byId(mem.lastStation) : null

  if (station) return station
  if (intent.id === 'worst') {
    if (/挤|最忙|人流|客流最大/.test(String(query || ''))) {
      return { s: [...list].sort((a, b) => (b.avg_daily || 0) - (a.avg_daily || 0))[0], volume: true }
    }
    return { s: sel || byVuln[0], volume: false }
  }
  if (intent.id === 'bike') return sel || [...list].sort((a, b) => (b.bike_ratio || 0) - (a.bike_ratio || 0))[0]
  if (intent.id === 'reach') return sel || [...list].sort((a, b) => (b.reach_30 || 0) - (a.reach_30 || 0))[0]
  if (intent.id === 'why') return sel || last || byVuln[0]
  return sel || last || byVuln[0]
}

export function diagnostician(ctx, intent, query, entities, mem, selected) {
  const { stations, elasticity, bike } = ctx
  const medPeak = median(stations.map((s) => s.peak_ratio))
  const medRain = median(stations.map((s) => s.rain_pct))
  const byVuln = [...stations].sort((a, b) => (b.vulnerability || 0) - (a.vulnerability || 0))
  const picked = pickTarget(ctx, intent, entities?.station, mem, selected, query)
  const target = picked?.s || picked
  const volumeTarget = !!picked?.volume
  const cls = classifyStation(target, medPeak, medRain)

  const drivers = [
    { name: '需求规模', v: target.avg_daily || 0, desc: `日均进站 ${compact(target.avg_daily)} 人次（真实闸机计数）`, src: 'data/stations.json', field: 'avg_daily' },
    { name: '尖峰程度', v: target.peak_ratio || 0, desc: `高峰小时倍数 ${fmt(target.peak_ratio, 2)}，峰值出现在 ${target.peak_hour ?? '—'} 时`, src: 'data/stations.json', field: 'peak_ratio' },
    { name: '降雨敏感', v: Math.abs(target.rain_pct || 0), desc: `降雨日客流变化 ${fmt(target.rain_pct, 1)}%`, src: 'data/stations.json', field: 'rain_pct' },
  ].sort((a, b) => b.v - a.v)

  const el = elasticity?.main
  const rainHour = ctx.rainEffect || []
  const rainAdj = (ctx.rainEffectAdj || []).length ? ctx.rainEffectAdj : rainHour
  const worst = rainAdj.length ? rainAdj.reduce((a, b) => (a.pct < b.pct ? a : b)) : null
  const best = rainAdj.length ? rainAdj.reduce((a, b) => (a.pct > b.pct ? a : b)) : null
  const avgOf = (rows) => (rows.length ? rows.reduce((s, x) => s + x.pct, 0) / rows.length : null)
  const adj = {
    morningPct: avgOf(rainAdj.filter((e) => e.hour >= 7 && e.hour <= 9)),
    eveningPct: avgOf(rainAdj.filter((e) => e.hour >= 17 && e.hour <= 19)),
    n: rainAdj.reduce((m, e) => Math.max(m, e.n_rain || 0), 0),
  }

  const bh = ctx.hourly?.by_hour || []
  const peak = bh.length
    ? bh.reduce((a, b) => ((b.weekday_dry || 0) > (a.weekday_dry || 0) ? b : a))
    : null
  const hourRow = entities?.hour != null ? bh.find((h) => h.hour === entities.hour) : null

  return {
    stage: 'Diagnostician',
    volume: volumeTarget,
    target: {
      id: target.id, name: target.name, borough: target.borough,
      vulnerability: target.vulnerability, avg_daily: target.avg_daily,
      peak_ratio: target.peak_ratio, rain_pct: target.rain_pct, reach_30: target.reach_30,
      reach_30_walk: target.reach_30_walk, n_lines: target.n_lines,
      transfer_share: target.transfer_share, is_hub: target.is_hub,
      hourly_shape: target.hourly_shape, weekend_ratio: target.weekend_ratio,
      bike_ratio: target.bike_ratio, peak_hour: target.peak_hour,
    },
    classification: cls,
    drivers,
    medPeak,
    medRain,
    elasticity: el,
    rainHour: { worst, best, adj },
    peak: peak ? { hour: peak.hour, value: peak.weekday_dry || 0 } : null,
    hourRow,
    bikeRider: bike?.months?.length
      ? (() => {
          const b = bike.months[0]
          const total = b.hourly.reduce((s, h) => s + h.trips, 0)
          return { month: b.month, total, kept: b.kept }
        })()
      : null,
    top3: byVuln.slice(0, 3).map((s) => ({ name: s.name, v: s.vulnerability })),
    reachTop: [...stations].sort((a, b) => (b.reach_30 || 0) - (a.reach_30 || 0))[0],
    bikeTop: [...stations].sort((a, b) => (b.bike_ratio || 0) - (a.bike_ratio || 0))[0],
  }
}

// ---------------------------------------------------------------- ④ 叙述
const ADVICE = {
  rain: {
    rider: '工作日早高峰基本不受影响，不必为下雨提前出门；真正会少的是周末与休闲出行。',
    ops: '雨天运力应更多投向平峰与周末的弹性需求，而不是继续加早高峰的车；晚高峰约 2% 的回落可以纳入预测。',
    planner: '通勤是刚性需求，降雨不会自动给早高峰「减负」，扩容与分流仍应按晴天峰值设计。',
    researcher: '这里的关键是「日级 rain_day」与「小时级、且控制工作日的 rain_mm」不是同一个量；未校正的均值差会被周末与假日构成污染。',
  },
  peak: {
    rider: '想避峰就避晚高峰：它比早高峰还高，而且弹性更大；早高峰若要提前，7:30 前进站更稳妥。',
    ops: '晚高峰是绝对峰值，站外限流与班次应优先压在这里；早高峰的痛点是「尖」而不是「大」。',
    planner: '扩容评估若只看早高峰会低估傍晚负荷；应以 17–18 时的峰值小时为设计工况。',
    researcher: '「早高峰最挤」是体感命题，进站量口径下晚高峰更高；两者差异来自峰型而非总量，引用时需说明口径。',
  },
  worst: {
    rider: '避开它不如错开它：这类站的痛点是持续高负荷，早半小时或换乘一次往往比换站更有效。',
    ops: '这类站要的是持续的客流疏导与出入口管理，而不是只在尖峰加开一班车。',
    planner: '风险由规模主导，说明治理杠杆在运力与分流，而不是票价或错峰激励。',
    researcher: '「综合风险」是规模、峰型、雨敏的合成指标，单看排名会掩盖成因差异，应同时报告分项。',
  },
  reach: {
    rider: '可达数高但很挤的站，适合「住得远一点、换乘一次」；可达数中等的站往往性价比更高。',
    ops: '可达性高的枢纽承担了网络冗余，故障时的替代路径要优先在这里做预案。',
    planner: '可达性由真实时刻表决定，新增一站对全网可达的边际贡献可以直接量出来。',
    researcher: '可达数是图上的 BFS 结果，含 3 分钟换乘惩罚；它衡量机会数量，不衡量拥挤与可靠性。',
  },
  bike: {
    rider: '雨天别指望单车接驳：单车降幅远大于地铁，出发前要预留公交或步行的时间。',
    ops: '单车接驳比高的站，雨天要提前调度车辆与围栏，避免站外堆积。',
    planner: '这类站适合做「地铁 + 慢行」的一体化设计，而不是继续扩建小汽车接驳。',
    researcher: '接驳比是相关而非因果：它同时反映了站点区位、周边用地与单车投放密度。',
  },
  why: {
    rider: '知道成因就能选对策：规模大 → 错峰；峰型尖 → 提前；雨敏高 → 雨天留冗余。',
    ops: '按主导成因分派措施，比对所有站用同一套方案更省资源。',
    planner: '分型是政策入口：不同象限对应扩容、分流、天气预案三类工具。',
    researcher: '归因是描述性的排序，不是因果识别；要下因果结论需要面板固定效应或双重差分。',
  },
  travel: {
    rider: '高峰小时在整点，尽量别卡着峰值进站；线路多不等于快，换乘一次往往比死等直达更省时间。',
    ops: '这个站的进站峰值与换乘占比决定了闸机与通道的压力点，雨天要预留缓冲。',
    planner: '把「可达圈」和「换乘占比」放在一起看：可达高但换乘重的站，改善接驳的收益最大。',
    researcher: '出行建议是从站点属性推出来的，没有路径级数据；真正的最短时间要用时刻表跑最短路。',
  },
  overview: {
    rider: '可以直接问：几点最挤 / 哪一站压力最大 / 下雨影响多大 / 搬到哪更方便。',
    ops: '可以直接问：哪一站压力最大 / 晚高峰比早高峰高多少 / 哪些站雨天掉得最多。',
    planner: '可以直接问：通勤圈多大 / 哪些站可达高但脆弱 / 单车和地铁怎么分工。',
    researcher: '可以直接问：降雨效应显著吗 / 为什么早高峰的结论会反转 / 口径差在哪。',
  },
}

const FOLLOW = {
  rain: ['工作日早高峰的雨效有多大？', '周末雨天会少多少人？', '每毫米降雨影响多大？'],
  peak: ['8 点哪个站最挤？', '晚高峰比早高峰高多少？', '哪些站峰型最尖？'],
  worst: ['为什么这一站最脆弱？', '第二、第三是谁？', '大站和小站谁更抗雨？'],
  reach: ['哪一站可达最多？', '可达高但很挤的站有哪些？', '含步行接驳会少多少站？'],
  bike: ['单车接驳比最高的站？', '雨天单车会少多少？', '哪些站适合单车接驳？'],
  why: ['另外两站是谁？', '它的可达范围多大？', '雨天它会少多少人？'],
  travel: ['它 30 分钟能到哪些站？', '雨天这站会少多少人？', '它算枢纽吗？'],
  overview: ['下雨影响多大？', '哪一站最脆弱？', '几点出门能避开高峰？'],
}

export function narrator(intent, chart, diag, ctx, query, role, entities) {
  const t = diag.target
  const d0 = diag.drivers[0]
  const el = diag.elasticity
  const L = []
  const advice = (ADVICE[intent.id] || ADVICE.overview)[role] || ADVICE.overview.rider

  const rainLine = () => {
    if (!el || el.error) return null
    const rd = el.rain_day
    return `降雨日的全网客流相对非降雨日 **${rd.pct > 0 ? '+' : ''}${rd.pct}%**（t=${rd.t}，p=${rd.p}，R²=${el.r2}，n=${el.n}）。`
  }

  switch (intent.id) {
    case 'rain': {
      L.push(rainLine() || '降雨弹性回归样本不足，无法给出定量结论。')
      const mm = el && !el.error ? el.rain_mm : null
      if (mm) {
        L.push(`但「下多少」比「下不下」更有解释力：降水量每增加 1 mm，日客流 **${mm.pct > 0 ? '+' : ''}${mm.pct}%**（t=${mm.t}，p=${mm.p}）。`)
      }
      const { adj } = diag.rainHour
      if (adj.morningPct != null && adj.eveningPct != null) {
        L.push(
          `按小时看（只取工作日、剔除 29 个异常日）：早高峰 7–9 时平均 **${adj.morningPct.toFixed(2)}%**，晚高峰 17–19 时平均 **${adj.eveningPct.toFixed(2)}%**——早高峰几乎没反应，晚高峰略降。`
        )
      }
      L.push(
        '这和「早高峰被雨打掉一成」的直觉相反。原因是未校正算法把周末与降雨假日混进了雨天样本（雨天样本里周末占 35%、晴天占 27%），一旦统一到「工作日 + 非异常日」口径，早高峰的效应就回到 0 附近。'
      )
      L.push(`行动建议：${advice}`)
      break
    }
    case 'worst': {
      if (/第二|第三/.test(String(query || ''))) {
        const names = diag.top3.map((x, i) => `${i + 1}. **${x.name}**（${fmt(x.v, 3)}）`)
        L.push(`综合风险前三：${names.join('；')}。`)
        L.push(`行动建议：${advice}`)
        break
      }
      L.push(
        diag.volume
          ? `按日均进站量，**${t.name}**（${t.borough}）是全网第一：日均 ${compact(t.avg_daily)} 人次，高峰小时倍数 ${fmt(t.peak_ratio, 2)}，降雨日客流变化 ${fmt(t.rain_pct, 1)}%。`
          : `按综合风险，**${t.name}**（${t.borough}）排在第一：日均 ${compact(t.avg_daily)} 人次，高峰小时倍数 ${fmt(t.peak_ratio, 2)}，降雨日客流变化 ${fmt(t.rain_pct, 1)}%。`
      )
      L.push(`主导成因是「${d0.name}」：${d0.desc}。`)
      L.push(
        `形态分型为 **${diag.classification.label}** → ${diag.classification.advice}。${diag.volume ? '这类站的风险是「持续高负荷」，对应治理是扩容与分流。' : '风险是「持续高负荷」而非「尖峰冲击」，对应治理是扩容与分流，而不是引导错峰。'}`
      )
      if (diag.top3?.length > 1) L.push(`紧随其后：${diag.top3.slice(1).map((s) => s.name).join('、')}。`)
      L.push(`行动建议：${advice}`)
      break
    }
    case 'peak': {
      const p = diag.peak
      if (diag.hourRow) {
        const v = diag.hourRow.weekday_dry || 0
        L.push(
          `${diag.hourRow.hour} 时（工作日、晴天）全网约 **${compact(v)} 人次/小时**；全天峰值在 ${p?.hour ?? '—'} 时（${compact(p?.value || 0)}）。`
        )
      } else if (p) {
        L.push(`工作日**绝对峰值在 ${p.hour} 时（约 ${compact(p.value)} 人次/小时）**。`)
      }
      const mor = (ctx.hourly?.by_hour || []).filter((h) => h.hour >= 6 && h.hour <= 11).reduce((a, b) => ((b.weekday_dry || 0) > (a.weekday_dry || 0) ? b : a), { weekday_dry: 0 })
      if (p && mor.weekday_dry) {
        L.push(`晚高峰比早高峰峰值还高 ${((p.value / mor.weekday_dry - 1) * 100).toFixed(1)}%——「早上最挤」是体感，按进站量傍晚才是最高点。`)
      }
      L.push(`早高峰的拥挤感来自峰型更尖（高峰小时倍数中位 ${fmt(diag.medPeak, 2)}），而不是绝对量更大。`)
      L.push(`行动建议：${advice}`)
      break
    }
    case 'reach': {
      const best = diag.reachTop
      const avg = ctx.stations.reduce((s, x) => s + (x.reach_30 || 0), 0) / ctx.stations.length
      const named = diag.target
      if (named && entities?.station) {
        L.push(`**${named.name}** 30 分钟（纯乘车）可达 **${named.reach_30 ?? '—'} 站**，含 8 分钟步行接驳会更少一些。`)
      }
      L.push(`全网平均可达 **${fmt(avg, 1)} 站**，最高的是 **${best.name}（${best.reach_30} 站）**。`)
      L.push('可达性由 GTFS 真实时刻表算出（含 3 分钟换乘惩罚），不是直线距离估计。')
      L.push(`行动建议：${advice}`)
      break
    }
    case 'bike': {
      const bm = diag.bikeRider
      L.push(`已接入 ${ctx.bike.months.length} 个月 Citi Bike 行程数据${bm ? `（${bm.month} 保留 ${compact(bm.kept)} 次有效行程）` : ''}。`)
      L.push(`**${diag.bikeTop.name}** 的「单车/地铁」接驳比最高（${fmt(diag.bikeTop.bike_ratio, 3)}），说明这里的最后一公里高度依赖单车。`)
      L.push('但雨天共享单车的降幅远大于地铁，所以「转移到地面接驳」并不成立——雨天这段路更可能直接消失或改步行。')
      if (/雨/.test(String(query || ''))) {
        L.push('需要说明：单车数据只有月度汇总，拆不出「雨天的小时级」降幅；上面这句是从地铁端反推的。')
      }
      L.push(`行动建议：${advice}`)
      break
    }
    case 'travel': {
      const router = buildRouter(ctx.stations, ctx.lines)
      const destM = String(query || '').match(/(?:去|到|往)\s*([A-Za-z0-9\u4e00-\u9fa5'’·\-\s]{2,20}?)(?:怎么|如何|要多久|多长时间|呢|？|\?|$)/)
      const dest = destM ? router.resolve(destM[1].trim()) : null
      if (dest && dest !== t.name) {
        const r = router.search(t.name, dest)
        if (r) {
          L.push(`从 **${t.name}** 到 **${dest}**：约 **${r.minutes} 分钟**，${r.transfers} 次换乘，${r.legs.length} 段。`)
          r.legs.forEach((leg) => L.push(`· ${leg.route} 线：${leg.from} → ${leg.to}，约 ${fmt(leg.minutes, 0)} 分钟`))
          L.push('这是按站间距与换乘惩罚估的时间（不含等车）；⑩ 路线规划里能看到整条路径。')
          L.push(`行动建议：${advice}`)
          break
        }
      }
      const routes = [...new Set((ctx.lines || []).flatMap((ln) =>
        (ln.branches?.length ? ln.branches : [ln])
          .filter((b) => (b.stops || []).includes(t.name))
          .map((b) => b.route || ln.id),
      ))].filter(Boolean)
      if (routes.length) {
        L.push(`**${t.name}**（${t.borough}）可乘 **${routes.join(' / ')}** 线，共 ${t.n_lines} 条线经过。`)
      } else {
        L.push(`**${t.name}**（${t.borough}）有 ${t.n_lines} 条线经过。`)
      }
      const rid = (t.hourly_shape || []).slice(7, 10).reduce((a, b) => a + b, 0) * (t.avg_daily || 0)
      L.push(`早高峰 7–9 时进站约 **${compact(rid)} 人次/日**（全天 ${compact(t.avg_daily)}）；高峰小时是 ${t.peak_hour} 时，峰值约为全天平均的 ${fmt(t.peak_ratio, 2)} 倍。`)
      L.push(`从这站出发，30 分钟纯乘车可达 **${t.reach_30 ?? '—'} 站**，含 8 分钟步行接驳为 ${t.reach_30_walk ?? '—'} 站；换乘占比 ${((t.transfer_share ?? 0) * 100).toFixed(0)}%。`)
      if (t.is_hub) L.push('它是网络里的枢纽：线路多、可达高，故障时的替代路径也主要靠它。')
      L.push(`行动建议：${advice}`)
      break
    }
    case 'why': {
      L.push(`**${t.name}** 的脆弱性 ${fmt(t.vulnerability, 3)} 由三个因素叠加（按贡献排序）：`)
      diag.drivers.forEach((d, i) => L.push(`${i + 1}. ${d.name}：${d.desc}`))
      L.push(`分型：**${diag.classification.label}** → ${diag.classification.advice}。`)
      L.push(`行动建议：${advice}`)
      break
    }
    default: {
      L.push(`已加载 ${ctx.stations.length} 个复合站的 ${ctx.daily.length} 天真实客流，以及 GTFS 时刻表、逐小时气象与 Citi Bike 行程。`)
      if (el && !el.error) L.push(rainLine())
      L.push(`当前最脆弱的站点是 **${t.name}**（${t.borough}），分型为「${diag.classification.label}」。`)
      L.push(`行动建议：${advice}`)
    }
  }

  const highlight = ['worst', 'why', 'bike', 'reach'].includes(intent.id) ? t.name : null
  return { stage: 'Narrator', answer: L.join('\n\n'), highlight, view: chart.view, followups: FOLLOW[intent.id] || FOLLOW.overview }
}

// ---------------------------------------------------------------- 证据
function buildEvidence(intent, diag, ctx) {
  const t = diag.target
  const el = diag.elasticity
  const out = []
  const add = (src, field, val) => out.push({ src, field, val })

  switch (intent.id) {
    case 'rain': {
      if (el?.rain_day) add('data/elasticity.json', 'main.rain_day', `${el.rain_day.pct}%`)
      if (el?.rain_mm) add('data/elasticity.json', 'main.rain_mm', `${el.rain_mm.pct}% / mm`)
      const a = diag.rainHour.adj
      if (a.morningPct != null) add('data/network_hourly.json', 'rain_effect_adj 7–9 时', `${a.morningPct.toFixed(2)}%`)
      if (a.eveningPct != null) add('data/network_hourly.json', 'rain_effect_adj 17–19 时', `${a.eveningPct.toFixed(2)}%`)
      add('data/daily.json', '降雨日天数', `${(ctx.daily || []).filter((d) => (d.rain_mm || 0) >= 0.1).length} 天`)
      break
    }
    case 'peak': {
      if (diag.peak) add('data/network_hourly.json', `by_hour[${diag.peak.hour}].weekday_dry`, compact(diag.peak.value))
      add('data/stations.json', 'peak_ratio 中位', fmt(diag.medPeak, 2))
      break
    }
    case 'worst': {
      add('data/stations.json', `${t.id}.vulnerability`, fmt(t.vulnerability, 3))
      add('data/stations.json', `${t.id}.avg_daily`, compact(t.avg_daily))
      add('data/stations.json', `${t.id}.peak_ratio`, fmt(t.peak_ratio, 2))
      break
    }
    case 'why': {
      diag.drivers.forEach((d) => add(d.src, `${t.id}.${d.field}`, d.field === 'avg_daily' ? compact(t.avg_daily) : fmt(d.field === 'rain_pct' ? t.rain_pct : t.peak_ratio, 2)))
      break
    }
    case 'travel': {
      add('data/stations.json', `${t.id}.n_lines`, `${t.n_lines} 条线`)
      add('data/stations.json', `${t.id}.reach_30`, `${t.reach_30 ?? '—'} 站`)
      add('data/stations.json', `${t.id}.transfer_share`, `${((t.transfer_share ?? 0) * 100).toFixed(1)}%`)
      break
    }
    case 'reach': {
      add('data/stations.json', `${t.id}.reach_30`, `${t.reach_30 ?? '—'} 站`)
      add('data/gtfs_graph.json', 'edges', `${ctx.gtfs?.edges?.length ?? '—'} 条`)
      break
    }
    case 'bike': {
      add('data/bike.json', 'months', (ctx.bike?.months || []).map((m) => m.month).join(' / '))
      add('data/stations.json', `${diag.bikeTop.id}.bike_ratio`, fmt(diag.bikeTop.bike_ratio, 3))
      break
    }
    default: {
      add('data/meta.json', 'station_count', `${(ctx.meta || {}).station_count ?? '—'}`)
      add('data/daily.json', 'days', `${(ctx.daily || []).length}`)
    }
  }
  return out
}

// ---------------------------------------------------------------- 编排
export function runAgents(query, ctx, opts = {}) {
  const role = opts.role || 'rider'
  const mem = opts.memory ? { ...opts.memory, turns: [...(opts.memory.turns || [])] } : createMemory()
  const selected = opts.selected || null
  const t0 = performance.now()

  const profile = profiler(ctx)
  const t1 = performance.now()

  const intent = classify(query, ctx.stations, mem)
  let station = intent.station
  if (!station && PRONOUN.test(String(query || ''))) {
    const sel = selected ? ctx.stations.find((s) => s.name === selected) : null
    const last = mem.lastStation ? ctx.stations.find((s) => s.name === mem.lastStation) : null
    station = sel || last
  }
  const entities = { station, hour: intent.hour }

  const chart = chartSelector(intent, profile)
  const t2 = performance.now()

  // 意图含糊时先反问，避免"自信地答错"
  if (intent.ambiguous) {
    const names = { rain: '降雨影响', peak: '高峰时段', worst: '最脆弱的站', reach: '通勤可达', bike: '单车接驳', why: '这一站的成因' }
    const answer = `你的问题可能指向两件事：**${names[intent.options[0]]}** 还是 **${names[intent.options[1]]}**？\n\n点下面的按钮，我按其中一个口径来答；也可以补充一句更具体的问法。`
    const t4 = performance.now()
    return {
      answer,
      trace: [
        { stage: '① Profiler', io: profile.summary, ms: Math.max(1, Math.round(t1 - t0)) },
        { stage: '② ChartSelector', io: `意图二义：${intent.options.join(' / ')}`, ms: Math.max(1, Math.round(t2 - t1)) },
        { stage: '③ Diagnostician', io: '暂缓下钻，等待澄清', ms: 1 },
        { stage: '④ Narrator', io: '生成澄清问句', ms: Math.max(1, Math.round(t4 - t2)) },
      ],
      chartReason: chart.reason,
      chartAlt: chart.alt,
      classification: null,
      highlight: null,
      view: null,
      followups: intent.options.map((id) => {
        const qs = { rain: '下雨对客流影响多大？', peak: '几点最挤？', worst: '哪一站最脆弱？', reach: '通勤圈能到多少站？', bike: '单车和地铁怎么分工？', why: '为什么这一站这么挤？' }
        return qs[id]
      }),
      evidence: [],
      memory: { ...mem, lastIntent: null, lastQuery: String(query || '') },
      totalMs: Math.max(1, Math.round(t4 - t0)),
    }
  }

  const diag = diagnostician(ctx, intent, query, entities, mem, selected)
  const t3 = performance.now()
  const narr = narrator(intent, chart, diag, ctx, query, role, entities)
  const t4 = performance.now()

  const evidence = buildEvidence(intent, diag, ctx)
  const ms = [t1 - t0, t2 - t1, t3 - t2, t4 - t3].map((v) => Math.max(1, Math.round(v)))
  const total = Math.max(1, Math.round(t4 - t0))

  const trace = [
    { stage: '① Profiler', io: profile.summary, ms: ms[0] },
    {
      stage: '② ChartSelector',
      io: `意图「${intent.id}」· 置信 ${intent.confidence}${entities.station ? ` · 实体「${entities.station.name}」` : entities.hour != null ? ` · 实体「${entities.hour} 时」` : ''} → ${chart.spec}`,
      ms: ms[1],
    },
    { stage: '③ Diagnostician', io: `定位 ${diag.target.name}；归因首位「${diag.drivers[0].name}」；证据 ${evidence.length} 条`, ms: ms[2] },
    { stage: '④ Narrator', io: `${ROLES.find((r) => r.id === role)?.label || '乘客'}视角 · 生成 ${narr.answer.split('\n\n').length} 段`, ms: ms[3] },
  ]

  const nextMem = {
    lastStation: diag.target?.name || mem.lastStation,
    lastIntent: intent.id,
    lastQuery: String(query || ''),
    turns: [...(mem.turns || []), { q: String(query || ''), intent: intent.id, target: diag.target?.name || null }].slice(-5),
  }

  return {
    ...narr,
    trace,
    chartReason: chart.reason,
    chartAlt: chart.alt,
    classification: diag.classification,
    evidence,
    memory: nextMem,
    totalMs: total,
  }
}
