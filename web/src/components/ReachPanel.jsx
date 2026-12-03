import React, { useMemo, useState } from 'react'
import { useChart } from '../useChart.js'
import { C, axisStyle } from '../theme.js'
import { shortName } from '../graph.js'

const SORTS = [
  { id: 'reachDesc', label: '可达最多', cmp: (a, b) => b.reach_30 - a.reach_30 },
  { id: 'reachAsc', label: '可达最少', cmp: (a, b) => a.reach_30 - b.reach_30 },
  { id: 'vuln', label: '脆弱性最高', cmp: (a, b) => (b.vulnerability || 0) - (a.vulnerability || 0) },
]

/** ⑤ 可达性：由 GTFS 真实时刻表算出的 30 分钟可达站点数（纯乘车 / 含步行接驳）。 */
export default function ReachPanel({ stations, selected, onSelect }) {
  const [sort, setSort] = useState('reachDesc')

  const rows = useMemo(() => {
    const cmp = (SORTS.find((s) => s.id === sort) || SORTS[0]).cmp
    return [...stations].filter((s) => s.reach_30 != null).sort(cmp).slice(0, 12)
  }, [stations, sort])

  const option = useMemo(() => {
    const names = rows.map((s) => s.name)
    const a = rows.map((s) => s.reach_30)
    const b = rows.map((s) => s.reach_30_walk)

    return {
      backgroundColor: 'transparent',
      grid: { left: 104, right: 34, top: 26, bottom: 22 },
      tooltip: {
        trigger: 'axis', axisPointer: { type: 'shadow' },
        backgroundColor: C.tooltipBg, borderColor: C.border,
        textStyle: { color: C.text, fontSize: 12 },
        formatter: (ps) => {
          const i = ps[0].dataIndex
          return `<b>${shortName(names[i])}</b><br/>纯乘车 30min 可达 <b>${a[i]}</b> 站<br/>
            含 8min 步行接驳 <b>${b[i]}</b> 站`
        },
      },
      legend: { top: 0, right: 0, itemWidth: 9, itemHeight: 8, textStyle: { color: C.muted, fontSize: 10 } },
      xAxis: axisStyle({ type: 'value', name: '可达站点数', nameTextStyle: { color: C.muted, fontSize: 9 } }),
      yAxis: axisStyle({
        type: 'category', data: names, inverse: true,
        axisLabel: {
          color: C.muted, fontSize: 9.5,
          formatter: (v) => {
            const nm = shortName(v)
            return v === selected ? `{sel|${nm}}` : nm
          },
          rich: { sel: { color: '#fff', fontWeight: 'bold', backgroundColor: C.accent, padding: [1, 3], borderRadius: 2 } },
        },
        splitLine: { show: false },
      }),
      series: [
        { name: '纯乘车 30min', type: 'bar', data: a, barWidth: '36%',
          itemStyle: { color: C.accent, borderRadius: [0, 2, 2, 0] } },
        { name: '含步行接驳', type: 'bar', data: b, barWidth: '36%',
          itemStyle: { color: C.reachBar, borderRadius: [0, 2, 2, 0] } },
      ],
    }
  }, [rows, selected])

  const ref = useChart(option, (p) => {
    if (p.name) onSelect?.(p.name)
  })

  return (
    <section className="panel p-reach">
      <header className="panel-hd">
        <div>
          <h2>⑤ 30 分钟可达性</h2>
        </div>
        <div className="phd-right">
          <span className="meta">前 12 站</span>
          <div className="sort-row" role="group" aria-label="排序方式">
            {SORTS.map((s) => (
              <button
                key={s.id}
                className={sort === s.id ? 'sort-btn on' : 'sort-btn'}
                onClick={() => setSort(s.id)}
              >
                {s.label}
              </button>
            ))}
          </div>
        </div>
      </header>
      <div className="chart chart-sm" ref={ref} />
    </section>
  )
}
