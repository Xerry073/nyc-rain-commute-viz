import React, { useMemo, useState } from 'react'
import { useChart } from '../useChart.js'
import { C, axisStyle } from '../theme.js'
import { compact } from '../model.js'

const SERIES = [
  { key: 'weekday_dry', name: '工作日·晴', color: 'accent', width: 2.4, dash: null },
  { key: 'weekday_rain', name: '工作日·雨', color: 'cyan', width: 2.0, dash: [6, 5] },
  { key: 'weekend_dry', name: '周末·晴', color: 'warn', width: 1.8, dash: null },
  { key: 'weekend_rain', name: '周末·雨', color: 'violet', width: 1.8, dash: [5, 5] },
]

const sgn = (v) => `${v > 0 ? '+' : ''}${v.toFixed(1)}%`

/**
 * ② 全网日内曲线：工作日/周末 × 晴/雨 四条曲线。
 * 鼠标悬停的小时数直接回填到标题下方一行，不弹浮层遮挡曲线。
 */
export default function TrendPanel({ networkHourly, hour, onHour }) {
  const [hover, setHover] = useState(null)
  const rows = networkHourly?.by_hour || []
  const rowMap = new Map(rows.map((r) => [r.hour, r]))

  const hh = hover != null && rowMap.has(hover) ? hover : hour
  const r = (hh != null && rowMap.get(hh)) || {}
  const wdGap = r.weekday_dry ? ((r.weekday_rain - r.weekday_dry) / r.weekday_dry) * 100 : null
  const weGap = r.weekend_dry ? ((r.weekend_rain - r.weekend_dry) / r.weekend_dry) * 100 : null
  const hasHour = hh != null && rowMap.has(hh)
  const readout = hasHour ? (
    <>
      <span className="rt">{hh}:00</span>
      <span className="rg">
        工作日 <b className="v1">{compact(r.weekday_dry)}</b>
        <span className="sep">/</span><b className="v2">{compact(r.weekday_rain)}</b>
        <i>{wdGap == null ? '—' : sgn(wdGap)}</i>
      </span>
      <span className="rg-sp" aria-hidden="true" />
      <span className="rg">
        周末 <b className="v3">{compact(r.weekend_dry)}</b>
        <span className="sep">/</span><b className="v4">{compact(r.weekend_rain)}</b>
        <i>{weGap == null ? '—' : sgn(weGap)}</i>
      </span>
    </>
  ) : '把鼠标移到曲线上查看某一小时'

  const option = useMemo(() => ({
    backgroundColor: 'transparent',
    animation: false,
    grid: { left: 36, right: 16, top: 26, bottom: 40 },
    tooltip: { show: false },
    legend: {
      bottom: 0, left: 'center', type: 'scroll', itemWidth: 10, itemHeight: 7, itemGap: 10,
      textStyle: { color: C.muted, fontSize: 9 },
      data: SERIES.map((s) => s.name),
    },
    xAxis: axisStyle({
      type: 'category', data: rows.map((x) => `${x.hour}时`), boundaryGap: false,
      axisLabel: { fontSize: 8.5, interval: 2 },
    }),
    yAxis: axisStyle({
      type: 'value',
      axisLabel: { fontSize: 8.5, formatter: (v) => `${Math.round(v / 1000)}k` },
    }),
    series: SERIES.map((s, i) => ({
      name: s.name, type: 'line', smooth: true, symbol: 'none',
      data: rows.map((x) => x[s.key] ?? null),
      connectNulls: false,
      lineStyle: { width: s.width, color: C[s.color], type: s.dash ? 'dashed' : 'solid' },
      itemStyle: { color: C[s.color] },
      markLine: i === 0 && hh != null
        ? {
            silent: true, symbol: 'none',
            label: { position: 'insideEndTop', formatter: `${hh}:00`, color: C.cyan, fontSize: 9 },
            lineStyle: { color: C.cyan, type: 'dashed', width: 1.2 },
            data: [{ xAxis: `${hh}时` }],
          }
        : undefined,
    })),
  }), [networkHourly, hh])

  const ref = useChart(option, (p) => {
    if (p.componentType === 'series' && p.name != null && String(p.name).endsWith('时')) {
      onHour?.(Number(String(p.name).replace('时', '')))
    }
  }, undefined, (idx) => setHover(idx))

  return (
    <section className="panel p-trend">
      <header className="panel-hd">
        <div>
          <h2>② 全网日内曲线</h2>
          <p className="q read">{readout}</p>
        </div>
        <span className="meta">424 站合计</span>
      </header>
      <div className="chart chart-sm" ref={ref} />
    </section>
  )
}
