import React, { useMemo } from 'react'
import { useChart } from '../useChart.js'
import { ciOption } from '../ciChart.js'

/**
 * ⑨ 站点雨敏的分层：五个规模档 + 五个行政区，中位数与 95% bootstrap 区间。
 * README 原来只比「>5 万 / <1 万」两组，这里把中间档和行政区也展开。
 */
export default function HeteroPanel({ hetero }) {
  const bandRows = useMemo(
    () => (hetero?.bands || []).map((b) => ({
      label: b.label,
      pct: b.median,
      lo: b.lo,
      hi: b.hi,
      meta: `n=${b.n} 站 · 均值 ${Math.round(b.avgDaily).toLocaleString('en-US')} 人/日`,
    })),
    [hetero],
  )

  const boroRows = useMemo(
    () => (hetero?.boroughs || []).map((b) => ({
      label: b.label,
      pct: b.median,
      lo: b.lo,
      hi: b.hi,
      meta: `n=${b.n} 站`,
    })),
    [hetero],
  )

  const bandOpt = useMemo(() => ciOption(bandRows, { xName: '雨日客流变化（中位数）', labelWidth: 76 }), [bandRows])
  const boroOpt = useMemo(() => ciOption(boroRows, { xName: '雨日客流变化（中位数）', labelWidth: 76 }), [boroRows])
  const bandRef = useChart(bandOpt)
  const boroRef = useChart(boroOpt)

  if (!hetero) return null
  const small = hetero.bands?.[0]
  const big = hetero.bands?.[hetero.bands.length - 1]

  return (
    <section className="panel p-hetero">
      <header className="panel-hd">
        <div className="hd-title">
          <h2>⑨ 站点雨敏分层</h2>
          <p className="q">
            {small?.label} 中位 {small?.median?.toFixed(1)}% · {big?.label} 中位 {big?.median?.toFixed(1)}%——规模越大越抗雨，行政区之间也差 2 个百分点
          </p>
        </div>
        <div className="map-ctl">
          <span className="ql">全域中位 {hetero.overall?.median?.toFixed(2)}%（n={hetero.overall?.n}）</span>
        </div>
      </header>
      <div className="subcap">按日均进站规模</div>
      <div className="chart half" ref={bandRef} />
      <div className="subcap">按行政区</div>
      <div className="chart half" ref={boroRef} />
    </section>
  )
}
