import React, { useEffect, useMemo, useState } from 'react'
import MapPanel from './components/MapPanel.jsx'
import TrendPanel from './components/TrendPanel.jsx'
import MatrixPanel from './components/MatrixPanel.jsx'
import ScatterPanel from './components/ScatterPanel.jsx'
import ReachPanel from './components/ReachPanel.jsx'
import BikePanel from './components/BikePanel.jsx'
import ODPanel from './components/ODPanel.jsx'
import ComparePanel from './components/ComparePanel.jsx'
import RoutePanel from './components/RoutePanel.jsx'
import HeteroPanel from './components/HeteroPanel.jsx'
import DiagPanel from './components/DiagPanel.jsx'
import AgentPanel from './components/AgentPanel.jsx'
import DataNotes from './components/DataNotes.jsx'
import StationDetail, { Spark } from './components/StationDetail.jsx'
import { buildGraph, reachable } from './graph.js'
import { classifyStation, median, fmt, compact, CLASS_COLOR } from './model.js'
import { setThemeMode } from './theme.js'

const FILES = [
  ['meta', 'meta'],
  ['stations', 'stations'],
  ['cells', 'cells'],
  ['lines', 'lines'],
  ['landmarks', 'landmarks'],
  ['gtfs_graph', 'gtfs'],
  ['network_hourly', 'hourly'],
  ['station_hour', 'matrix'],
  ['daily', 'daily'],
  ['elasticity', 'elasticity'],
  ['bike', 'bike'],
  ['boroughs', 'boroughs'],
  ['od', 'od'],
  ['storm', 'storm'],
  ['hetero', 'hetero'],
  ['ci', 'ci'],
]

const pct = (v) => (v == null ? '—' : `${v > 0 ? '+' : ''}${v.toFixed(1)}%`)

export default function App() {
  const [state, setState] = useState({ loading: true, error: null, data: null })
  const [hour, setHour] = useState(8)
  const [layer, setLayer] = useState('riders')
  const [selected, setSelected] = useState(null)
  const [showLandmarks, setShowLandmarks] = useState(true)
  const [agentMax, setAgentMax] = useState(false)
  const [helpOpen, setHelpOpen] = useState(false)
  const [helpTab, setHelpTab] = useState('keys')
  const [focus, setFocus] = useState(null)
  const [route, setRoute] = useState(null)
  const [view, setView] = useState(null)
  const [theme, setTheme] = useState(() => {
    try {
      return localStorage.getItem('viz-theme') === 'light' ? 'light' : 'dark'
    } catch {
      return 'dark'
    }
  })

  // 同步给图表调色板 + <html data-theme>（CSS 变量走这条）
  setThemeMode(theme)
  if (typeof document !== 'undefined') document.documentElement.dataset.theme = theme
  useEffect(() => {
    try {
      localStorage.setItem('viz-theme', theme)
    } catch {}
  }, [theme])

  useEffect(() => {
    ;(async () => {
      try {
        // Vite 注入 BASE_URL；静态构建（esbuild dist）时不存在，回退到相对路径
        const base = import.meta.env?.BASE_URL || './'
        const out = {}
        for (const [file, key] of FILES) {
          const r = await fetch(`${base}data/${file}.json`, { cache: 'no-cache' })
          if (!r.ok) throw new Error(`读取 data/${file}.json 失败（HTTP ${r.status}）`)
          try {
            out[key] = await r.json()
          } catch {
            throw new Error(`data/${file}.json 不是合法 JSON（服务器可能把缺失文件回退成了 index.html）`)
          }
        }
        setState({ loading: false, error: null, data: out })
      } catch (e) {
        setState({ loading: false, error: e.message, data: null })
      }
    })()
  }, [])

  // Esc 关闭二级界面
  useEffect(() => {
    if (!view) return
    const onKey = (e) => {
      if (e.key === 'Escape') setView(null)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [view])

  // 路线只在「路线规划」里有效：离开该模块、清除选中、或选中路线之外的站，都撤掉路径高亮
  useEffect(() => {
    if (route && view !== 'route') setRoute(null)
  }, [view, route])

  useEffect(() => {
    if (!route) return
    const names = route.names || []
    if (!selected || !names.includes(selected)) setRoute(null)
  }, [selected, route])

  // ? 打开快捷键说明，Esc 关闭
  useEffect(() => {
    const onKey = (e) => {
      const tag = (e.target?.tagName || '').toLowerCase()
      if (tag === 'input' || tag === 'textarea' || e.target?.isContentEditable) return
      if (e.key === '?' || (e.key === '/' && e.shiftKey)) {
        e.preventDefault()
        setHelpOpen((v) => !v)
      } else if (e.key === 'Escape') {
        setHelpOpen(false)
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  const d = state.data

  // GTFS 图只构建一次（1,938 条站间边 + 148 条换乘边）
  const graph = useMemo(() => (d?.gtfs ? { adj: buildGraph(d.gtfs) } : null), [d])

  const selectedSt = useMemo(
    () => (d && selected ? d.stations.find((s) => s.name === selected) || null : null),
    [d, selected]
  )

  // 选中站点 → 浏览器端实时计算 30 分钟可达集（BFS/Dijkstra，毫秒级）
  const reach = useMemo(() => {
    if (!selectedSt || !graph || selectedSt.gtfs_id == null) return null
    const r = reachable(graph.adj, String(selectedSt.gtfs_id), 30, 3)
    return { set: r.set, dist: r.dist }
  }, [selectedSt, graph])

  const ctx = useMemo(() => d && {
    stations: d.stations,
    cells: d.cells,
    daily: d.daily,
    elasticity: d.elasticity,
    bike: d.bike,
    meta: d.meta,
    lines: d.lines,
    hourly: d.hourly,
    rainEffect: d.hourly?.rain_effect || [],
    rainEffectAdj: d.hourly?.rain_effect_adj || [],
  }, [d])

  const kpi = useMemo(() => {
    if (!d) return null
    const st = d.stations
    const medPeak = median(st.map((s) => s.peak_ratio))
    const medRain = median(st.map((s) => s.rain_pct))
    const top = [...st].sort((a, b) => (b.vulnerability || 0) - (a.vulnerability || 0))[0]
    const totalDaily = st.reduce((s, x) => s + (x.avg_daily || 0), 0)
    const el = d.elasticity?.main
    const anom = (d.daily || []).filter((x) => x.is_anomaly).length
    const hubs = st.filter((s) => s.is_hub).length
    const prof = d.hourly?.by_hour || []
    const peakRow = prof.reduce((best, x) => (x.weekday_dry > (best?.weekday_dry ?? -1) ? x : best), null)
    const peakIdx = peakRow ? peakRow.hour : null
    return {
      top, totalDaily, hubs, anom,
      rainPct: el && !el.error ? el.rain_day.pct : null,
      rainP: el && !el.error ? el.rain_day.p : null,
      rainMmPct: el && !el.error ? el.rain_mm.pct : null,
      rainMmP: el && !el.error ? el.rain_mm.p : null,
      peakIdx,
      peakVal: peakRow ? peakRow.weekday_dry : null,
      r2: el && !el.error ? el.r2 : null,
      cls: classifyStation(top, medPeak, medRain),
    }
  }, [d])

  // 侧栏小数字，全部从数据现算
  const brief = useMemo(() => {
    if (!d) return null
    const st = d.stations
    const adj = d.hourly?.rain_effect_adj || []
    const mean = (a) => (a.length ? a.reduce((s, e) => s + e.pct, 0) / a.length : null)
    const am = mean(adj.filter((e) => e.hour >= 7 && e.hour <= 9))
    const pm = mean(adj.filter((e) => e.hour >= 17 && e.hour <= 19))
    const medPeak = median(st.map((s) => s.peak_ratio))
    const medRain = median(st.map((s) => s.rain_pct))
    const cnt = { critical: 0, peak: 0, rainy: 0, resilient: 0 }
    st.forEach((s) => { cnt[classifyStation(s, medPeak, medRain).key] += 1 })
    const reachTop = [...st].filter((s) => s.reach_30 != null)
      .sort((a, b) => b.reach_30 - a.reach_30)[0]
    const bikeHi = st.filter((s) => (s.bike_ratio || 0) >= 0.1).length
    const reachMed = median(st.map((s) => s.reach_30).filter((v) => v != null))
    const wdRatio = median(st.map((s) => (s.avg_weekend ? s.avg_weekday / s.avg_weekend : null)).filter((v) => v != null))
    return { am, pm, cnt, reachTop, bikeHi, reachMed, wdRatio }
  }, [d])

  if (state.loading) {
    return (
      <div className="boot">
        <div className="boot-inner">
          <div className="spin" />
          <h1>正在加载真实客流数据…</h1>
          <p>读取 web/public/data 下的 17 个数据文件（约 1.25 MB）</p>
        </div>
      </div>
    )
  }

  if (state.error) {
    return (
      <div className="boot">
        <div className="boot-inner err">
          <h1>数据未就绪</h1>
          <p>{state.error}</p>
          <pre>python -m pipeline.build_dataset{'\n'}python -m pipeline.export_web</pre>
          <button className="ghost boot-retry" onClick={() => window.location.reload()}>
            重新加载
          </button>
        </div>
      </div>
    )
  }

  const modules = [
    {
      id: 'trend', idx: '①', title: '全网日内曲线', short: '日内曲线',
      q: '降雨是均匀削减客流，还是集中在某些时段？',
      stat: '四序列',
    },
    {
      id: 'matrix', idx: '②', title: '站点 × 小时 峰值形态', short: '站点热力',
      q: '哪一站最先进入饱和？峰值时刻是否一致？',
      stat: `${d.matrix.length} × 24 小时`,
    },
    {
      id: 'scatter', idx: '③', title: '脆弱性分型', short: '风险分型',
      q: '哪类站最脆弱？四类站的破解办法是否不同？',
      stat: `尖 ${brief.cnt.critical} · 平 ${brief.cnt.resilient}`,
    },
    {
      id: 'reach', idx: '④', title: '30 分钟可达性', short: '可达范围',
      q: '这个站 30 分钟能带我去哪？步行接驳会损失多少？',
      stat: `最多 ${brief.reachTop?.reach_30 ?? '—'} 站`,
    },
    {
      id: 'bike', idx: '⑤', title: '地铁 × 共享单车分工', short: '单车接驳',
      q: '哪些站的最后一公里高度依赖单车？',
      stat: `${brief.bikeHi} 站 ≥ 10%`,
    },
    {
      id: 'od', idx: '⑥', title: 'O-D 通勤流', short: 'OD 流向',
      q: '通勤流是单向汇聚，还是双向交换？',
      stat: d.od ? `${(d.od.amTotal / 10000).toFixed(0)} / ${(d.od.pmTotal / 10000).toFixed(0)} 万` : '—',
    },
    {
      id: 'hetero', idx: '⑦', title: '站点雨敏分层', short: '雨敏分层',
      q: '规模、区位如何共同决定一个站怕不怕雨？',
      stat: `中位 ${d.hetero?.overall?.median?.toFixed(1) ?? '—'}%`,
    },
    {
      id: 'diag', idx: '⑧', title: '统计诊断', short: '置信区间',
      q: '这些系数到底有多确定？区间是否跨 0？',
      stat: `${d.ci?.models?.reduce((n, m) => n + m.coefs.length, 0) ?? 0} 个系数`,
    },
    {
      id: 'compare', idx: '⑨', title: '站点对比', short: '站点对比',
      q: '两个站，为什么一个更抗雨？',
      stat: '8 项指标并排',
    },
    {
      id: 'route', idx: '⑩', title: '路线规划', short: '路线规划',
      q: '从 A 到 B，坐地铁最少要多久、怎么换乘？',
      stat: `${d.lines?.length ?? 0} 条线最短路`,
    },

  ]

  const active = modules.find((m) => m.id === view)

  const renderView = () => {
    switch (view) {
      case 'trend':
        return <TrendPanel networkHourly={d.hourly} hour={hour} onHour={setHour} />
      case 'matrix':
        return <MatrixPanel matrix={d.matrix} selected={selected} onSelect={setSelected} />
      case 'scatter':
        return <ScatterPanel stations={d.stations} selected={selected} onSelect={setSelected} />
      case 'reach':
        return <ReachPanel stations={d.stations} selected={selected} onSelect={setSelected} />
      case 'bike':
        return <BikePanel stations={d.stations} bike={d.bike} selected={selected} onSelect={setSelected} />
      case 'od':
        return <ODPanel od={d.od} />
      case 'hetero':
        return <HeteroPanel hetero={d.hetero} />
      case 'diag':
        return <DiagPanel ci={d.ci} />
      case 'compare':
        return <ComparePanel stations={d.stations} selected={selected} />
      case 'route':
        return <RoutePanel stations={d.stations} lines={d.lines} selected={selected} onRoute={setRoute} />
      default:
        return null
    }
  }

  const selCls = selectedSt ? classifyStation(selectedSt, median(d.stations.map((s) => s.peak_ratio)), median(d.stations.map((s) => s.rain_pct))) : null

  return (
    <div className="shell" key={theme}>
      <header className="topbar">
        <div className="brand">
          <span className="dot" />
          <div>
            <h1>纽约地铁通勤压力可视分析</h1>
            <p>
              {d.meta?.station_count} 个复合站 · {d.meta?.line_count} 条线路 ·
              {' '}{d.meta?.daily_days} 天真实客流 · 交通枢纽 {kpi.hubs} 个
            </p>
          </div>
        </div>

        <div className="kpis">
          <div className="kpi" title="全年 366 天、424 个复合站的小时级闸机计数之和除以天数">
            <span className="k">全网日均进站</span>
            <b>{compact(kpi.totalDaily)}</b>
            <em>{d.stations.length} 站</em>
          </div>
          <div className="kpi" title="日级回归：降雨日相对非降雨日的客流变化，统计上与 0 无法区分">
            <span className="k">降雨日效应</span>
            <b className="na">{kpi.rainPct == null ? '—' : `${kpi.rainPct > 0 ? '+' : ''}${fmt(kpi.rainPct, 2)}%`}</b>
            <em>与不下雨时几乎无差别</em>
          </div>
          <div className="kpi" title="日级回归：降水量每增加 1 mm，日客流的平均变化">
            <span className="k">每 1 mm 降雨</span>
            <b style={{ color: 'var(--danger)' }}>{kpi.rainMmPct == null ? '—' : `${fmt(kpi.rainMmPct, 2)}%`}</b>
            <em>雨越大，客流越少</em>
          </div>
          <div className="kpi" title="工作日（剔除异常日）全网分时客流的峰值时刻与峰值小时客流">
            <span className="k">工作日高峰</span>
            <b>{kpi.peakIdx == null ? '—' : `${String(kpi.peakIdx).padStart(2, '0')}:00`}</b>
            <em>{compact(kpi.peakVal)} 人/时 · 晚高峰</em>
          </div>
        </div>

        <div className="topbar-tools">
          <button
            className="ghost help-btn"
            onClick={() => setHelpOpen(true)}
            title="键盘快捷键（?）"
            aria-label="键盘快捷键"
          >
            ?
          </button>
          <button
            className="theme-btn"
            onClick={() => setTheme(theme === 'dark' ? 'light' : 'dark')}
            title="切换日间 / 夜间模式"
          >
            {theme === 'dark' ? '☀ 日间' : '☾ 夜间'}
          </button>
        </div>
      </header>

      <main className="stage">
        <MapPanel
          stations={d.stations} cells={d.cells} lines={d.lines} landmarks={d.landmarks}
          boroughs={d.boroughs} od={d.od}
          layer={layer} hour={hour} onHour={setHour} selected={selected}
          onSelect={setSelected} onChangeLayer={setLayer}
          showLandmarks={showLandmarks} onToggleLandmarks={setShowLandmarks}
          reach={reach}
          keysDisabled={helpOpen}
          focus={focus}
          route={route}
        >
          <StationDetail
            station={selectedSt} reach={reach} stations={d.stations}
            onClose={() => setSelected(null)} onSelect={setSelected}
          />
        </MapPanel>

        <aside className={agentMax ? 'side max-agent' : 'side'}>
          <div className={active ? 'side-stack is-view' : 'side-stack'}>
          {selectedSt ? (
            <section className="side-card">
              <div className="side-hd">
                <h3>{selectedSt.name.split(' (')[0]}</h3>
                <div className="hd-tools">
                  <button
                    className="ghost"
                    onClick={() => setFocus({ name: selectedSt.name, seq: Date.now() })}
                    title="在地图上定位这一站"
                  >
                    定位
                  </button>
                  <button className="ghost" onClick={() => setSelected(null)}>清除</button>
                </div>
              </div>
              <p className="sel-sub">
                {selectedSt.borough} · {selectedSt.n_lines} 条线路
                {selectedSt.is_hub ? ' · 交通枢纽' : ''}
                <span style={{ color: CLASS_COLOR[selCls.key], marginLeft: 6 }}>{selCls.label}</span>
              </p>
              <div className="sel-body">
                <div className="snap">
                  <div><span>日均进站</span><b>{compact(selectedSt.avg_daily)}</b></div>
                  <div><span>高峰小时倍数</span><b>{fmt(selectedSt.peak_ratio, 2)}</b></div>
                  <div><span>雨敏度</span><b>{fmt(selectedSt.rain_pct, 1)}%</b></div>
                  <div><span>30min 可达</span><b>{selectedSt.reach_30 ?? '—'}</b></div>
                  <div><span>脆弱性</span><b>{fmt(selectedSt.vulnerability, 3)}</b></div>
                  <div><span>单车/地铁</span><b>{fmt(selectedSt.bike_ratio, 3)}</b></div>
                </div>
                <div className="dc-spark sel-spark">
                  <Spark shape={selectedSt.hourly_shape} peakHour={selectedSt.peak_hour} />
                  <div className="dc-spark-x"><span>0时</span><span>峰值 {selectedSt.peak_hour ?? '—'} 时</span><span>23时</span></div>
                </div>
              </div>
              <p className="side-note" style={{ marginTop: 8 }}>{selCls.advice}</p>
            </section>
          ) : (
            <section className="side-card">
              <div className="side-hd">
                <h3>全局快照</h3>
                <span>{d.meta?.year} · 424 站</span>
              </div>
              <p className="sel-sub">5 个行政区 · 24 小时粒度 · 真实闸机计数</p>
              <div className="snap">
                <div title="全年 366 天里，日降水 ≥0.1 mm 的天数占比">
                  <span>雨日占比</span>
                  <b>{fmt((d.daily.filter((x) => x.rain_mm >= 0.1).length / d.daily.length) * 100, 1)}%</b>
                </div>
                <div title="每个站「降雨日客流 ÷ 非降雨日客流 − 1」的中位数，负值＝下雨时人更少">
                  <span>雨敏中位</span>
                  <b>{fmt(median(d.stations.map((s) => s.rain_pct)), 2)}%</b>
                </div>
                <div title="峰值小时客流 ÷ 全天每小时平均值，衡量客流有多集中">
                  <span>高峰倍数中位</span>
                  <b>{fmt(median(d.stations.map((s) => s.peak_ratio)), 2)}</b>
                </div>
                <div title={`30 分钟纯乘车可达站数的中位数；全网最多 ${brief.reachTop?.reach_30} 站（${brief.reachTop?.name?.split(' (')[0]}）`}>
                  <span>半小时可达中位</span>
                  <b>{fmt(brief.reachMed, 0)} 站</b>
                </div>
                <div title="工作日日均进站 ÷ 周末日均进站，>1 表示周末客流更低">
                  <span>工作日/周末</span>
                  <b>{fmt(brief.wdRatio, 2)}×</b>
                </div>
                <div title="共享单车/地铁进站量比值 ≥10% 的站点数，代表最后一公里更依赖单车">
                  <span>单车接驳</span>
                  <b>{brief.bikeHi} 站</b>
                </div>
              </div>
              <p className="side-note" style={{ marginTop: 8, minHeight: 16 }} aria-hidden="true" />
            </section>
          )}

          <section className="side-card side-modules">
            <div className="side-hd">
              <h3>分析模块</h3>
              <span>点按钮展开</span>
            </div>
            <div className="mod-row">
              {modules.map((m) => (
                <button key={m.id} className="mod-btn" onClick={() => setView(m.id)}>
                  <span className="idx">{m.idx}</span>
                  <b>{m.short || m.title}</b>
                  <em>{m.stat}</em>
                </button>
              ))}
            </div>
          </section>

            {active && (
              <section className="side-card side-view">
                <button className="side-x" onClick={() => setView(null)} aria-label="关闭">✕</button>
                <div className="side-view-body">{renderView()}</div>
              </section>
            )}
          </div>

          <section className="side-card side-agent">
            <div className="side-hd">
              <h3>智能体诊断</h3>
              <div className="hd-tools">
                <span>四角色 · 可追溯</span>
                <button className="ghost" onClick={() => setAgentMax((v) => !v)}>
                  {agentMax ? '还原 ⤡' : '放大 ⤢'}
                </button>
              </div>
            </div>
            <AgentPanel inline ctx={ctx} onHighlight={setSelected} selected={selected} />
          </section>
        </aside>
      </main>

      <footer className="foot">
        <span>
          MTA Subway Hourly Ridership（NY Open Data）· MTA GTFS · OpenStreetMap（ODbL）·
          Open-Meteo（CC BY 4.0）· Citi Bike · NYC DCP 行政区边界（简化）· 研究窗口 {d.meta?.year}
        </span>
        <span className="warn-tag">
          客流为真实闸机计数；可达性由 GTFS 时间表在浏览器端实时计算；雨效两套口径：未校正（全部日）/ 校正（工作日、剔除异常日）；清洗口径见 3.2 节
        </span>
      </footer>

      {helpOpen && (
        <div className="help-mask" onClick={() => setHelpOpen(false)}>
          <div
            className="help-card"
            role="dialog"
            aria-modal="true"
            aria-label="说明与数据口径"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="help-hd">
              <div className="help-tabs">
                <button
                  className={helpTab === 'keys' ? 'help-tab on' : 'help-tab'}
                  onClick={() => setHelpTab('keys')}
                >
                  快捷键
                </button>
                <button
                  className={helpTab === 'data' ? 'help-tab on' : 'help-tab'}
                  onClick={() => setHelpTab('data')}
                >
                  数据与口径
                </button>
              </div>
              <button className="ghost" onClick={() => setHelpOpen(false)} aria-label="关闭">✕</button>
            </div>

            {helpTab === 'keys' ? (
              <>
                <dl className="help-grid">
                  <div><dt><kbd>←</kbd><kbd>→</kbd></dt><dd>切换小时（仅客流规模层）</dd></div>
                  <div><dt><kbd>空格</kbd></dt><dd>播放 / 暂停一天 24 小时</dd></div>
                  <div><dt><kbd>B</kbd></dt><dd>纯线路 / 显示数据</dd></div>
                  <div><dt><kbd>L</kbd></dt><dd>地标 · 枢纽</dd></div>
                  <div><dt><kbd>R</kbd></dt><dd>还原地图视图</dd></div>
                  <div><dt><kbd>/</kbd></dt><dd>搜索车站</dd></div>
                  <div><dt><kbd>Esc</kbd></dt><dd>取消选中 / 关闭面板</dd></div>
                  <div><dt><kbd>?</kbd></dt><dd>打开这张说明</dd></div>
                </dl>
                <p className="help-note">鼠标：滚轮缩放、拖动平移、双击还原；搜索框内 Enter 定位，Esc 关闭下拉。</p>
              </>
            ) : (
              <DataNotes meta={d.meta} daily={d.daily} od={d.od} />
            )}
          </div>
        </div>
      )}

    </div>
  )
}
