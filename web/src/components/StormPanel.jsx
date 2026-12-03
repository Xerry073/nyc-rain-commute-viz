import React, { useMemo } from 'react'
import { useChart } from '../useChart.js'
import { ciOption } from '../ciChart.js'

const wan = (v) => (v >= 10000 ? `${(v / 10000).toFixed(2)} 万` : Math.round(v).toLocaleString('en-US'))

/**
 * ⑧ 降雨强度 → 客流衰减，含 95% bootstrap 区间，以及 10 个暴雨日的事件散点。
 * 主回归把暴雨日当异常值剔除；这里保留它们，回答「极端天气到底掉多少」。
 */
export default function StormPanel({ storm }) {
  const rows = useMemo(
    () => (storm?.bins || []).map((b) => ({
      label: b.label,
      pct: b.pct,
      lo: b.lo,
      hi: b.hi,
      meta: `n=${b.n} 天 · 日均 ${wan(b.mean)} 人次`,
      tone: b.key === 'heavy' ? '' : 'muted',
    })),
    [storm],
  )

  const option = useMemo(() => ciOption(rows, { xName: '相对晴天的工作日客流变化', labelWidth: 118 }), [rows])
  const ref = useChart(option)

  if (!storm) return null
  const heavy = storm.bins?.find((b) => b.key === 'heavy')
  const clean = storm.bins?.find((b) => b.key === 'heavy_clean')

  return (
    <section className="panel p-storm">
      <header className="panel-hd">
        <div className="hd-title">
          <h2>⑧ 降雨强度与暴雨事件</h2>
          <p className="q">
            小雨 {storm.bins?.[1]?.pct > 0 ? '+' : ''}{storm.bins?.[1]?.pct?.toFixed(1)}% · 中雨 {storm.bins?.[2]?.pct?.toFixed(1)}% · 暴雨 {heavy?.pct?.toFixed(1)}%（剔假日 {clean?.pct?.toFixed(1)}%，区间跨 0）
          </p>
        </div>
        <div className="map-ctl">
          <span className="ql">基线：{storm.baselineN} 个无雨工作日 · {wan(storm.baselineMean)} 人/日</span>
        </div>
      </header>
      <div className="chart" ref={ref} />
      <p className="chart-foot">
        {storm.events?.length} 个 ≥25 mm 的工作日；事件之间差异很大：
        {storm.events?.slice().sort((a, b) => a.pct - b.pct)[0]?.date} {storm.events?.slice().sort((a, b) => a.pct - b.pct)[0]?.pct}%，
        而 {storm.events?.slice().sort((a, b) => b.pct - a.pct)[0]?.date} {storm.events?.slice().sort((a, b) => b.pct - a.pct)[0]?.pct}%——暴雨的平均值被个别日放大。
      </p>
    </section>
  )
}
