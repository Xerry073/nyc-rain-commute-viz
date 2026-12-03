import React, { useMemo, useState } from 'react'
import { useChart } from '../useChart.js'
import { C, axisStyle } from '../theme.js'
import { shortName } from '../graph.js'

const fmt = (v) => (v >= 10000 ? `${(v / 10000).toFixed(1)} 万` : Math.round(v).toLocaleString('en-US'))

/**
 * ⑦ O-D 通勤流：前 10 对走廊的「去程 vs 回程」。
 *
 * 数据是「月 × 星期 × 小时」的平均，没有逐日值，因此这里只讲流向，
 * 不做雨天 / 晴天的对比（见 README §2.3）。
 */
export default function ODPanel({ od }) {
  const [peak, setPeak] = useState('am')
  const am = od?.am || []
  const pm = od?.pm || []

  const rows = useMemo(() => {
    const forward = peak === 'am' ? am : pm
    const backward = peak === 'am' ? pm : am
    const back = new Map(backward.map((p) => [`${p.o}||${p.d}`, p.v]))
    return [...forward]
      .sort((a, b) => b.v - a.v)
      .slice(0, 10)
      .map((p) => ({
        label: `${shortName(p.o)} → ${shortName(p.d)}`,
        out: Math.round(p.v),
        back: Math.round(back.get(`${p.d}||${p.o}`) || 0),
      }))
  }, [peak, am, pm])

  const option = useMemo(() => {
    const names = rows.map((r) => r.label)
    const out = rows.map((r) => r.out)
    const back = rows.map((r) => r.back)

    return {
      backgroundColor: 'transparent',
      grid: { left: 152, right: 30, top: 20, bottom: 18 },
      tooltip: {
        trigger: 'axis', axisPointer: { type: 'shadow' },
        backgroundColor: C.tooltipBg, borderColor: C.border,
        textStyle: { color: C.text, fontSize: 12 },
        formatter: (ps) => {
          const i = ps[0].dataIndex
          const r = rows[i]
          const ratio = r.out ? (r.back / r.out).toFixed(2) : '—'
          return `<b>${names[i]}</b><br/>本方向 <b>${fmt(r.out)}</b> 人次/工作日<br/>
            反向 <b>${fmt(r.back)}</b>（回程/去程 ${ratio}）`
        },
      },
      legend: {
        top: 0, right: 0, itemWidth: 9, itemHeight: 8,
        textStyle: { color: C.muted, fontSize: 10 },
        data: ['本方向', '反向'],
      },
      xAxis: axisStyle({
        type: 'value',
        name: '人次 / 工作日',
        nameTextStyle: { color: C.muted, fontSize: 9 },
        axisLabel: { color: C.muted, fontSize: 9, formatter: (v) => (v >= 1000 ? `${Math.round(v / 1000)}k` : v) },
      }),
      yAxis: axisStyle({
        type: 'category', data: names, inverse: true,
        axisLabel: { color: C.muted, fontSize: 9, width: 142, overflow: 'truncate' },
        splitLine: { show: false },
      }),
      series: [
        {
          name: '本方向', type: 'bar', data: out, barWidth: '34%',
          itemStyle: { color: C.accent, borderRadius: [0, 2, 2, 0] },
        },
        {
          name: '反向', type: 'bar', data: back, barWidth: '34%',
          itemStyle: { color: C.reachBar, borderRadius: [0, 2, 2, 0] },
        },
      ],
    }
  }, [rows, peak, od])

  const ref = useChart(option)

  if (!od) return null
  const headline =
    peak === 'am'
      ? `早高峰 ${fmt(od.amTotal)} 人次 · ${Math.round((od.coreShare || 0) * 100)}% 的终点在曼哈顿 59 St 以南`
      : `晚高峰 ${fmt(od.pmTotal)} 人次 · 回程方向以曼哈顿核心为起点`

  return (
    <section className="panel p-od">
      <header className="panel-hd">
        <div className="hd-title">
          <h2>⑦ O-D 通勤流</h2>
          <p className="q">{headline}</p>
        </div>
        <div className="map-ctl">
          <div className="ctl-row">
            {[
              { id: 'am', label: '早高峰 7–9' },
              { id: 'pm', label: '晚高峰 17–19' },
            ].map((b) => (
              <button
                key={b.id}
                className={peak === b.id ? 'seg-btn on' : 'seg-btn'}
                onClick={() => setPeak(b.id)}
              >
                {b.label}
              </button>
            ))}
          </div>
        </div>
      </header>
      <div className="chart" ref={ref} />
    </section>
  )
}
