import React, { useMemo } from 'react'
import { useChart } from '../useChart.js'
import { C, axisStyle } from '../theme.js'
import { fmt, compact } from '../model.js'

/**
 * ⑥ 双模式：地铁 vs 共享单车。
 * 对数坐标下能同时看到「地铁主导」「单车补位」「双高枢纽」三类站点，
 * 这是单看地铁数据永远看不出的结构。
 */
export default function BikePanel({ stations, bike, selected, onSelect }) {
  const hasBike = !!(bike && bike.months && bike.months.length)

  const option = useMemo(() => {
    const pts = stations.filter((s) => s.bike_daily > 0 && s.avg_daily > 0)
    const dmax = Math.max(...pts.map((s) => s.avg_daily), 1)
    const bmax = Math.max(...pts.map((s) => s.bike_daily), 1)

    const mk = (label, filter, color) => ({
      name: label, type: 'scatter', cursor: 'pointer', z: 3,
      data: pts.filter(filter).map((s) => ({
        value: [s.avg_daily, s.bike_daily, s.name, s.bike_ratio, s.borough],
        symbolSize: 5 + 13 * Math.sqrt((s.avg_daily || 0) / dmax),
        itemStyle: {
          color,
          opacity: !selected || s.name === selected ? 0.85 : 0.2,
          borderColor: s.name === selected ? C.selBorder : C.dotBorder,
          borderWidth: s.name === selected ? 2.5 : 0.7,
        },
      })),
    })

    return {
      backgroundColor: 'transparent',
      grid: { left: 56, right: 18, top: 30, bottom: 36 },
      tooltip: {
        backgroundColor: C.tooltipBg, borderColor: C.border,
        textStyle: { color: C.text, fontSize: 12 },
        formatter: (p) => {
          const [d, b, name, ratio, boro] = p.value
          return `<b>${name}</b><br/><span style="color:${C.muted}">${boro}</span><br/>
            地铁日均 <b>${compact(d)}</b><br/>周边单车日均借车 <b>${compact(b)}</b><br/>
            单车/地铁比 <b>${fmt(ratio, 3)}</b>`
        },
      },
      legend: {
        top: 0, right: 0, itemWidth: 9, itemHeight: 9,
        textStyle: { color: C.muted, fontSize: 10 },
        data: ['单车补位型', '双高枢纽型', '地铁主导型'],
      },
      xAxis: axisStyle({
        type: 'log', name: '地铁日均进站', nameLocation: 'middle', nameGap: 22,
        nameTextStyle: { color: C.muted, fontSize: 9 }, logBase: 10,
        min: 100, axisLabel: { color: C.muted, fontSize: 9, formatter: (v) => compact(v) },
      }),
      yAxis: axisStyle({
        type: 'log', name: '单车日借车', nameTextStyle: { color: C.muted, fontSize: 9 }, logBase: 10,
        splitLine: { show: false }, axisLabel: { color: C.muted, fontSize: 9, formatter: (v) => compact(v) },
      }),
      series: [
        mk('单车补位型', (s) => (s.bike_ratio || 0) >= 0.10, C.cyan),
        mk('双高枢纽型', (s) => (s.bike_ratio || 0) < 0.10 && s.avg_daily > 30000, C.warn),
        mk('地铁主导型', (s) => (s.bike_ratio || 0) < 0.10 && s.avg_daily <= 30000, C.accent),
      ],
    }
  }, [stations, selected])

  const ref = useChart(option, (p) => {
    if (p.value) onSelect?.(p.value[2])
  })

  return (
    <section className="panel p-bike">
      <header className="panel-hd">
        <div>
          <h2>⑥ 地铁 × 共享单车 分工</h2>
        </div>
        <span className="meta">
          {hasBike
            ? `${bike.months.map((m) => m.month).join(' / ')} · 300m 匹配`
            : 'Citi Bike 数据未就绪'}
        </span>
      </header>
      {hasBike
        ? <div className="chart chart-sm" ref={ref} />
        : <div className="placeholder">运行 <code>python -m pipeline.sources.citibike</code> 后显示</div>}
    </section>
  )
}
