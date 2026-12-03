import React, { useMemo, useState } from 'react'
import { useChart } from '../useChart.js'

const fmtPct = (v) => (v == null ? '—' : `${v > 0 ? '+' : ''}${v.toFixed(1)}%`)
const fmtNum = (v) => (v == null ? '—' : Math.round(v).toLocaleString('en-US'))

/**
 * ⑪ 站点对比：把两个站的曲线叠在一起，并排放八个指标。
 * 相比「最脆弱站排行」，对比更能回答「为什么这一站更抗雨」。
 */
export default function ComparePanel({ stations, selected }) {
  const [a, setA] = useState(selected || 'Times Sq-42 St (N,Q,R,W,S,1,2,3,7)/42 St (A,C,E)')
  const [b, setB] = useState('Flushing-Main St (7)')

  const sa = useMemo(() => stations.find((s) => s.name === a) || null, [stations, a])
  const sb = useMemo(() => stations.find((s) => s.name === b) || null, [stations, b])

  const option = useMemo(() => {
    const hours = Array.from({ length: 24 }, (_, i) => i)
    const series = [sa, sb].filter(Boolean).map((s) => ({
      name: s.name.split(' (')[0],
      type: 'line',
      smooth: true,
      showSymbol: false,
      data: Array.isArray(s.hourly_shape) ? s.hourly_shape : [],
      lineStyle: { width: 2 },
    }))
    return {
      animation: false,
      grid: { left: 40, right: 12, top: 26, bottom: 22 },
      legend: { show: true, top: 0, right: 0, itemWidth: 9, itemHeight: 6, textStyle: { fontSize: 9 } },
      xAxis: {
        type: 'category', data: hours.map((h) => `${h}时`),
        axisLabel: { fontSize: 8.5, interval: 3 },
      },
      yAxis: {
        type: 'value', splitLine: { lineStyle: { opacity: 0.18 } },
        axisLabel: { fontSize: 8.5, formatter: (v) => (v >= 1000 ? `${Math.round(v / 1000)}k` : v) },
      },
      series,
    }
  }, [sa, sb])

  const ref = useChart(option)

  const rows = useMemo(() => {
    if (!sa || !sb) return []
    const pick = (s) => ({
      daily: s.avg_daily,
      peak: s.peak_ratio,
      rain: s.rain_pct,
      vuln: s.vulnerability,
      reach: s.reach_30,
      wd: s.avg_weekday ? s.avg_weekend / s.avg_weekday : null,
      bike: s.bike_ratio,
      transfer: s.transfer_share,
    })
    const A = pick(sa)
    const B = pick(sb)
    const mk = (label, key, kind) => {
      const av = A[key]
      const bv = B[key]
      const diff = av != null && bv != null ? av - bv : null
      const text = (v) => (kind === 'pct' ? fmtPct(v) : kind === 'x' ? (v == null ? '—' : `${v.toFixed(2)}×`) : kind === 'dec' ? (v == null ? '—' : v.toFixed(3)) : fmtNum(v))
      return { label, a: text(av), b: text(bv), diff, better: diff == null ? 0 : kind === 'pct' ? -diff : 0 }
    }
    return [
      mk('日均进站', 'daily', 'num'),
      mk('高峰小时倍数', 'peak', 'x'),
      mk('雨日客流变化', 'rain', 'pct'),
      mk('脆弱性（0–1）', 'vuln', 'dec'),
      mk('30min 可达', 'reach', 'num'),
      mk('周末/工作日', 'wd', 'x'),
      mk('单车/地铁', 'bike', 'dec'),
      mk('换乘占比', 'transfer', 'pct'),
    ]
  }, [sa, sb])

  const verdict = useMemo(() => {
    if (!sa || !sb) return ''
    const dr = (sa.rain_pct ?? 0) - (sb.rain_pct ?? 0)
    const who = dr > 0 ? sa.name.split(' (')[0] : sb.name.split(' (')[0]
    return `${who} 更抗雨：雨日只掉 ${Math.abs(dr).toFixed(1)} 个百分点；两者日均差 ${fmtNum(Math.abs(sa.avg_daily - sb.avg_daily))} 人次。`
  }, [sa, sb])

  return (
    <section className="panel p-compare">
      <header className="panel-hd">
        <div className="hd-title">
          <h2>⑪ 站点对比</h2>
          <p className="q">{verdict || '选两个站，比较它们的日内曲线与八项指标'}</p>
        </div>
      </header>

      <div className="cmp-form">
        <label className="rt-field">
          <span>A</span>
          <input list="cmp-stations" value={a} onChange={(e) => setA(e.target.value)} />
        </label>
        <label className="rt-field">
          <span>B</span>
          <input list="cmp-stations" value={b} onChange={(e) => setB(e.target.value)} />
        </label>
        <datalist id="cmp-stations">
          {stations.map((s) => <option key={s.id} value={s.name} />)}
        </datalist>
      </div>

      <div className="chart half" ref={ref} />

      <table className="cmp-table">
        <thead>
          <tr>
            <th />
            <th>{sa ? sa.name.split(' (')[0] : 'A'}</th>
            <th>{sb ? sb.name.split(' (')[0] : 'B'}</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.label}>
              <td className="lbl">{r.label}</td>
              <td className={r.label.includes('雨日') && r.diff != null && r.diff > 0 ? 'good' : ''}>{r.a}</td>
              <td className={r.label.includes('雨日') && r.diff != null && r.diff < 0 ? 'good' : ''}>{r.b}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  )
}
