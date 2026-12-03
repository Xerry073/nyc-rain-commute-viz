import React, { useMemo } from 'react'
import { C } from '../theme.js'
import { classifyStation, median, fmt, compact, CLASS_COLOR } from '../model.js'
import { shortName } from '../graph.js'

/** 24 小时形态的极简 sparkline（纯 SVG，不额外开一个 ECharts 实例）。 */
export function Spark({ shape, peakHour }) {
  const W = 232
  const H = 46
  if (!shape || !shape.length) return null
  const max = Math.max(...shape) || 1
  const pts = shape.map((v, i) => {
    const x = (i / (shape.length - 1)) * W
    const y = H - (v / max) * (H - 6) - 2
    return [x, y]
  })
  const line = pts.map(([x, y], i) => `${i ? 'L' : 'M'}${x.toFixed(1)},${y.toFixed(1)}`).join(' ')
  const area = `${line} L${W},${H} L0,${H} Z`
  const px = pts[peakHour ?? 0] || pts[0]

  return (
    <svg className="spark" viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none">
      <defs>
        <linearGradient id="sg" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor="var(--accent)" stopOpacity="0.45" />
          <stop offset="100%" stopColor="var(--accent)" stopOpacity="0.02" />
        </linearGradient>
      </defs>
      <path d={area} fill="url(#sg)" />
      <path d={line} fill="none" stroke={C.accent} strokeWidth="1.6" />
      <circle cx={px[0]} cy={px[1]} r="2.6" fill={C.cyan} stroke="var(--panel)" strokeWidth="1" />
    </svg>
  )
}

export default function StationDetail({ station, reach, stations, onClose, onSelect }) {
  const deriv = useMemo(() => {
    if (!station) return null
    const medPeak = median(stations.map((s) => s.peak_ratio))
    const medRain = median(stations.map((s) => s.rain_pct))
    const cls = classifyStation(station, medPeak, medRain)
    const gids = station.gtfs_ids?.length ? station.gtfs_ids : [station.gtfs_id]
    return { cls, gids }

  }, [station, reach, stations])

  if (!station) return null
  const { cls } = deriv

  return (
    <div className="detail-card">
      <div className="dc-head">
        <div>
          <h3>{shortName(station.name)}</h3>
          <p>{station.borough}{station.is_hub ? ' · 交通枢纽' : ''}</p>
        </div>
        <button className="dc-x" onClick={onClose} title="关闭">×</button>
      </div>

      <div className="dc-pill" style={{ borderColor: CLASS_COLOR[cls.key], color: CLASS_COLOR[cls.key] }}>
        {cls.label} · {cls.advice}
      </div>

      <div className="dc-kpis">
        <div><span>日均进站</span><b>{compact(station.avg_daily)}</b></div>
        <div><span>高峰小时倍数</span><b>{fmt(station.peak_ratio, 2)}</b></div>
        <div><span>30min 可达</span><b style={{ color: C.cyan }}>{reach ? reach.set.size : station.reach_30}</b></div>
        <div><span>降雨日</span><b style={{ color: station.rain_pct < -5 ? C.danger : C.text }}>
          {fmt(station.rain_pct, 1)}%
        </b></div>
      </div>
    </div>
  )
}
