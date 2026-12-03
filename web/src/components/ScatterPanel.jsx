import React, { useMemo } from 'react'
import { useChart } from '../useChart.js'
import { C, axisStyle } from '../theme.js'
import { classifyStation, median, fmt, compact, CLASS_COLOR } from '../model.js'

/**
 * ④ 脆弱性分型：X = 峰均比（越尖越脆弱），Y = 降雨日客流变化率。
 * 四象限支撑论文 5.2 节的站点分型与差异化建议。
 */
export default function ScatterPanel({ stations, selected, onSelect }) {
  const option = useMemo(() => {
    const medPeak = median(stations.map((s) => s.peak_ratio))
    const medRain = median(stations.map((s) => s.rain_pct))
    const dmax = Math.max(...stations.map((s) => s.avg_daily || 1), 1)

    const groups = { critical: [], peak: [], rainy: [], resilient: [] }
    for (const s of stations) {
      if (s.peak_ratio == null || s.rain_pct == null) continue
      const cls = classifyStation(s, medPeak, medRain)
      groups[cls.key].push({
        value: [s.peak_ratio, s.rain_pct, s.avg_daily, s.name, s.vulnerability, s.borough],
        symbolSize: 4 + 15 * Math.sqrt((s.avg_daily || 0) / dmax),
        itemStyle: {
          color: CLASS_COLOR[cls.key],
          opacity: !selected || s.name === selected ? 0.9 : 0.22,
          borderColor: s.name === selected ? C.selBorder : C.dotBorder,
          borderWidth: s.name === selected ? 2.5 : 0.8,
        },
      })
    }

    const mk = (name, data) => ({ name, type: 'scatter', data, z: 3, cursor: 'pointer', emphasis: { focus: 'series' } })

    return {
      backgroundColor: 'transparent',
      grid: { left: 48, right: 18, top: 30, bottom: 34 },
      tooltip: {
        backgroundColor: C.tooltipBg, borderColor: C.border,
        textStyle: { color: C.text, fontSize: 12 },
        formatter: (p) => {
          const [peak, rain, daily, name, vuln, boro] = p.value
          return `<b>${name}</b><br/><span style="color:${C.muted}">${boro}</span><br/>
            高峰小时是全天平均的 <b>${fmt(peak, 1)} 倍</b><br/>降雨日变化 <b>${fmt(rain, 1)}%</b><br/>
            日均 ${compact(daily)} · 脆弱性 ${fmt(vuln, 3)}`
        },
      },
      legend: {
        top: 0, right: 0, itemWidth: 9, itemHeight: 9,
        textStyle: { color: C.muted, fontSize: 10 },
        data: ['尖峰而雨敏', '尖峰而稳健', '平峰而雨敏', '平缓而稳健'],
      },
      xAxis: axisStyle({ type: 'value', name: '高峰小时倍数', nameLocation: 'middle', nameGap: 22,
                         nameTextStyle: { color: C.muted, fontSize: 10 } }),
      yAxis: axisStyle({ type: 'value', name: '降雨日客流变化 %', nameTextStyle: { color: C.muted, fontSize: 9 },
                         splitLine: { show: false } }),
      series: [
        mk('尖峰而雨敏', groups.critical),
        mk('尖峰而稳健', groups.peak),
        mk('平峰而雨敏', groups.rainy),
        mk('平缓而稳健', groups.resilient),
        {
          type: 'scatter', silent: true, symbol: 'none', data: [],
          markLine: {
            silent: true, symbol: 'none',
            lineStyle: { color: C.lineSoft, type: 'dashed', width: 1 },
            label: { color: C.muted, fontSize: 9 },
            data: [
              { xAxis: +medPeak.toFixed(2), label: { formatter: `峰均中位 ${medPeak.toFixed(2)}` } },
              { yAxis: +medRain.toFixed(1), label: { formatter: `雨敏中位 ${medRain.toFixed(1)}%` } },
            ],
          },
        },
      ],
    }
  }, [stations, selected])

  const ref = useChart(option, (p) => {
    if (p.value) onSelect?.(p.value[3])
  })

  return (
    <section className="panel p-scatter">
      <header className="panel-hd">
        <div>
          <h2>④ 脆弱性分型</h2>
        </div>
      </header>
      <div className="chart chart-sm" ref={ref} />
    </section>
  )
}
