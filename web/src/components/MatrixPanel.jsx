import React, { useMemo } from 'react'
import { useChart } from '../useChart.js'
import { C, axisStyle } from '../theme.js'
import { fmt, compact } from '../model.js'
import { shortName } from '../graph.js'

const ROWS = 26

const peakIdx = (r) => r.values.indexOf(Math.max(...r.values))

/** ③ 站点 × 小时：按「高峰小时」排序，早高峰型在上、晚高峰型在下，看峰值是否错位。 */
export default function MatrixPanel({ matrix, selected, onSelect }) {
  const rows = useMemo(() => {
    const list = [...(matrix || [])].filter((r) => r.values)
    return list
      .sort((a, b) => peakIdx(a) - peakIdx(b) || b.avg_daily - a.avg_daily)
      .slice(0, ROWS)
  }, [matrix])

  const option = useMemo(() => {
    const data = []
    let vmax = 0
    rows.forEach((r, y) => {
      r.values.forEach((v, x) => {
        vmax = Math.max(vmax, v)
        data.push([x, y, +(v * 100).toFixed(2)])
      })
    })
    const top = Math.max(1, Math.round(vmax * 100))

    return {
      animation: false,
      backgroundColor: 'transparent',
      grid: { left: 100, right: 40, top: 6, bottom: 42 },
      tooltip: {
        backgroundColor: C.tooltipBg, borderColor: C.border,
        textStyle: { color: C.text, fontSize: 12 },
        formatter: (p) => {
          const r = rows[p.value[1]]
          return `<b>${r?.name}</b> · ${p.value[0]}:00<br/>`
            + `这一小时占全天 <b>${p.value[2]}%</b><br/>`
            + `日均 ${compact(r?.avg_daily)} · 高峰小时是全天平均的 <b>${fmt(r?.peak_ratio, 1)} 倍</b>`
        },
      },
      xAxis: axisStyle({
        type: 'category', data: Array.from({ length: 24 }, (_, i) => `${i}`),
        axisLabel: { fontSize: 8.5, interval: 2 },
      }),
      yAxis: axisStyle({
        type: 'category', data: rows.map((r) => shortName(r.name)),
        axisLabel: {
          color: C.muted, fontSize: 9,
          formatter: (v, i) => (rows[i]?.name === selected ? `{sel|${v}}` : v),
          rich: { sel: { color: C.bg, fontWeight: 'bold', backgroundColor: C.accent, padding: [1, 3], borderRadius: 2 } },
        },
        splitLine: { show: false },
        axisTick: { show: false },
      }),
      visualMap: {
        min: 0, max: top, orient: 'horizontal', right: 4, bottom: 2,
        itemWidth: 8, itemHeight: 60, calculable: false,
        text: [`${top}%`, '0%'], textGap: 4,
        textStyle: { color: C.muted, fontSize: 8.5 },
        inRange: { color: C.heat },
      },
      series: [{
        name: '站点×小时', type: 'heatmap', data, cursor: 'pointer',
        itemStyle: { borderColor: 'rgba(127,127,127,0.10)', borderWidth: 0.5 },
        emphasis: { itemStyle: { borderColor: C.selBorder, borderWidth: 1.2 } },
      }],
    }
  }, [rows, selected])

  const ref = useChart(option, (p) => {
    if (p.value) onSelect?.(rows[p.value[1]]?.name)
  })

  return (
    <section className="panel p-matrix">
      <header className="panel-hd">
        <div>
          <h2>③ 站点 × 小时 峰值形态</h2>
          <p className="q">按高峰时刻排序 · 色彩 = 该小时占全天的比例</p>
        </div>
        <span className="meta">前 {ROWS} 大站</span>
      </header>
      <div className="chart chart-md" ref={ref} />
    </section>
  )
}
