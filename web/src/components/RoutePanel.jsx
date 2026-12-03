import React, { useMemo, useState } from 'react'
import { buildRouter } from '../router.js'

const short = (n) => n.split(' (')[0]
const lineName = (r) => (r ? r.replace(/X$/, '') : '')

/**
 * ⑪ 路线规划：在分支站序上跑最短路（换乘 +3 分钟），给出分钟数、换乘与分段。
 * 选中地图上的站再打开，会把它当起点。
 */
export default function RoutePanel({ stations, lines, selected, onRoute }) {
  const router = useMemo(() => buildRouter(stations, lines), [stations, lines])
  const [from, setFrom] = useState(selected || 'Times Sq-42 St')
  const [to, setTo] = useState('Flushing-Main St')
  const [res, setRes] = useState(null)
  const [err, setErr] = useState('')

  const plan = (a = from, b = to) => {
    if (!a || !b) { setErr('请填起点和终点'); return }
    const r = router.search(a, b)
    if (!r) { setErr('这两个站之间没有可达路径（可能有一端不在线网里）'); setRes(null); onRoute?.(null); return }
    if (r.minutes === 0) { setErr('起点和终点是同一站'); return }
    setErr('')
    setRes(r)
    onRoute?.({ names: r.names, miles: r.minutes })
  }

  const swap = () => { setFrom(to); setTo(from); setRes(null); onRoute?.(null) }

  return (
    <section className="panel p-route">
      <header className="panel-hd">
        <div className="hd-title">
          <h2>⑪ 路线规划</h2>
          <p className="q">
            {res ? `${short(from)} → ${short(to)}：${res.minutes} 分钟 · ${res.transfers} 次换乘` : '按 GTFS 站序建图的最少时间路径，换乘按 3 分钟计'}
          </p>
        </div>
        <div className="map-ctl">
          <button className="ghost rt-swap" type="button" onClick={swap} title="交换起点与终点">⇅</button>
        </div>
      </header>

      <div className="rt-form">
        <label className="rt-field">
          <span>起点</span>
          <input list="rt-stations" value={from} onChange={(e) => setFrom(e.target.value)}
            onKeyDown={(e) => { if (e.key === 'Enter') plan() }} placeholder="Times Sq-42 St" />
        </label>
        <label className="rt-field">
          <span>终点</span>
          <input list="rt-stations" value={to} onChange={(e) => setTo(e.target.value)}
            onKeyDown={(e) => { if (e.key === 'Enter') plan() }} placeholder="Flushing-Main St" />
        </label>
        <button className="rt-go" type="button" onClick={() => plan()}>规划</button>
        <datalist id="rt-stations">
          {stations.map((s) => <option key={s.id} value={s.name} />)}
        </datalist>
      </div>

      {err && <p className="rt-err">{err}</p>}

      {res && (
        <div className="rt-res">
          <div className="rt-sum">
            <b>{res.minutes}</b><span>分钟</span><i>·</i><b>{res.transfers}</b><span>次换乘</span><i>·</i><span>{res.legs.length} 段</span>
          </div>
          <ol className="rt-legs">
            {res.legs.map((leg, i) => (
              <li key={`${leg.from}-${i}`}>
                <em>{lineName(leg.route)}</em>
                <span className="rt-seg">{short(leg.from)} → {short(leg.to)}</span>
                <span className="rt-min">{leg.minutes.toFixed(0)} 分</span>
              </li>
            ))}
          </ol>
          <p className="rt-note">地图上会高亮这条路径；改起点/终点后点「规划」重算。</p>
        </div>
      )}
    </section>
  )
}
