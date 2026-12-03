import React, { useMemo } from 'react'

const REASON = { holiday: '假日', extreme_rain: '极端降雨', service_disruption: '停运' }
const reasonCn = (r) => (r || '').split(',').map((x) => REASON[x] || x).join(' + ')
const wan = (v) => `${(v / 1e4).toFixed(1)} 万`
const pct = (v, digits = 0) => `${(v * 100).toFixed(digits)}%`

/** 一条柱子的分箱：普通日 / 异常日 两段叠起来。 */
function binOf(rows, lo, hi, count, isAnom) {
  const step = (hi - lo) / count
  const bins = Array.from({ length: count }, (_, i) => ({ lo: lo + i * step, hi: lo + (i + 1) * step, n: 0, a: 0 }))
  for (const r of rows) {
    const v = r.v
    let i = Math.min(count - 1, Math.max(0, Math.floor((v - lo) / step)))
    if (i >= count) i = count - 1
    if (isAnom(r)) bins[i].a += 1
    else bins[i].n += 1
  }
  return bins
}

function Bars({ bins, height = 64, label, sub }) {
  const max = Math.max(1, ...bins.map((b) => b.n + b.a))
  return (
    <div className="dn-chart">
      <div className="dn-hist" style={{ height }}>
        {bins.map((b, i) => (
          <div key={i} className="dn-slot" title={`${b.lo.toFixed(1)}–${b.hi.toFixed(1)}：${b.n + b.a} 天（异常 ${b.a}）`}>
            <i className="dn-ba" style={{ height: `${(b.a / max) * 100}%` }} />
            <i className="dn-bn" style={{ height: `${(b.n / max) * 100}%` }} />
          </div>
        ))}
      </div>
      <div className="dn-x">
        {bins.map((b, i) => (
          <span key={i}>{label ? label(b, i) : ''}</span>
        ))}
      </div>
      {sub && <p className="dn-sub">{sub}</p>}
    </div>
  )
}

export default function DataNotes({ meta, daily, od }) {
  const stats = useMemo(() => {
    const rows = (daily || []).map((d) => ({ ...d, v: d.total }))
    if (!rows.length) return null
    const totals = rows.map((r) => r.v).sort((a, b) => a - b)
    const med = totals[Math.floor(totals.length / 2)]
    const rain = rows.filter((r) => (r.rain_mm || 0) >= 0.1)
    const anom = rows.filter((r) => r.is_anomaly)
    const lo = totals[0]
    const hi = totals[totals.length - 1]
    return {
      rows, med, lo, hi, rainDays: rain.length, anom,
      dailyBins: binOf(rows, lo, hi, 18, (r) => r.is_anomaly),
      rainBins: [
        { lo: 0, hi: 0.1, n: rows.filter((r) => (r.rain_mm || 0) < 0.1).length, a: 0 },
        ...[
          [0.1, 1], [1, 5], [5, 10], [10, 25], [25, 1e9],
        ].map(([a, b]) => ({
          lo: a, hi: b,
          n: rows.filter((r) => !r.is_anomaly && (r.rain_mm || 0) >= a && (r.rain_mm || 0) < b).length,
          a: rows.filter((r) => r.is_anomaly && (r.rain_mm || 0) >= a && (r.rain_mm || 0) < b).length,
        })),
      ],
      sources: meta?.lineage || [],
    }
  }, [daily, meta])

  if (!stats) return <p className="dn-empty">数据尚未加载。</p>
  const { rows, med, lo, hi, rainDays, anom, dailyBins, rainBins, sources } = stats
  const slices = od?.slices || []
  const covMin = slices.length ? Math.min(...slices.map((s) => s.coverage)) : null
  const covMax = slices.length ? Math.max(...slices.map((s) => s.coverage)) : null

  return (
    <div className="dn-wrap">
      <div className="dn-kpis">
        <div><span>分析窗口</span><b>2024 · 366 天</b><i>逐日客流 + 逐小时降水</i></div>
        <div><span>降雨日</span><b>{rainDays} 天 · {pct(rainDays / rows.length, 1)}</b><i>≥ 0.1 mm 记作降雨日</i></div>
        <div><span>剔除异常日</span><b>{anom.length} 天</b><i>假日 {anom.filter((r) => /holiday/.test(r.anomaly_reason)).length} · 极端降雨 {anom.filter((r) => /extreme_rain/.test(r.anomaly_reason)).length}（有重叠）</i></div>
        <div><span>OD 覆盖率</span><b>{covMin == null ? '—' : `${pct(covMin, 1)}–${pct(covMax, 1)}`}</b><i>16 个日型切片，前 5,000 对</i></div>
      </div>

      <section className="dn-sec">
        <h4>日客流分布 <em>灰 = 正常日，橙 = 异常日</em></h4>
        <Bars
          bins={dailyBins}
          label={(b) => (b.lo / 1e6).toFixed(1)}
          sub={`${wan(lo)} – ${wan(hi)} 人次 / 日；中位数 ${wan(med)}；n = ${rows.length}`}
        />
      </section>

      <section className="dn-sec">
        <h4>日降水量分布 <em>0 / 0.1–1 / 1–5 / 5–10 / 10–25 / ≥25 mm</em></h4>
        <Bars
          bins={rainBins}
          height={52}
          label={(b, i) => ['0', '0.1–1', '1–5', '5–10', '10–25', '≥25'][i]}
          sub={`无雨 ${rows.length - rainDays} 天；≥25 mm 的暴雨日 ${rainBins[5].n + rainBins[5].a} 天（单位 mm）`}
        />
      </section>

      <section className="dn-sec">
        <h4>被剔除的 {anom.length} 个异常日 <em>主分析不含这些天</em></h4>
        <div className="dn-table">
          <table>
            <thead><tr><th>日期</th><th>原因</th><th>客流</th><th>相对中位</th></tr></thead>
            <tbody>
              {anom.map((r) => (
                <tr key={r.date}>
                  <td>{r.date}</td>
                  <td>{reasonCn(r.anomaly_reason)}</td>
                  <td>{wan(r.v)}</td>
                  <td className={r.v < med ? 'dn-down' : 'dn-up'}>{((r.v / med - 1) * 100).toFixed(0)}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {slices.length > 0 && (
        <section className="dn-sec">
          <h4>OD 日型切片覆盖率 <em>前 5,000 对走廊 ÷ 该切片全部客流</em></h4>
          <div className="dn-cov">
            {slices.map((s) => (
              <span key={`${s.month}-${s.dow}-${s.peak}`} title={`${s.month} 月 · ${s.dow === 'mon' ? '周一' : '周六'} · ${s.peak === 'am' ? '早 7–9' : '晚 17–19'}：${wan(s.kept)} / ${wan(s.total)}`}>
                {s.month} 月{s.dow === 'mon' ? '周一' : '周六'}·{s.peak === 'am' ? '早' : '晚'}
                <b>{pct(s.coverage, 1)}</b>
              </span>
            ))}
          </div>
          <p className="dn-sub">合计覆盖率 {pct(od.coverageAvg || 0, 1)}；未截断的切片总量另取，用于 85.5 / 84.8 万这类总量口径。</p>
        </section>
      )}

      <section className="dn-sec">
        <h4>数据源与抓取时间</h4>
        <ul className="dn-src">
          {sources.map((s) => (
            <li key={s.src}><span>{s.src}</span><em>{s.detail}</em><b>{s.as_of || '—'}</b></li>
          ))}
        </ul>
      </section>

      <section className="dn-sec">
        <h4>已知限制</h4>
        <ul className="dn-lim">
          <li>只覆盖 2024 单年、纽约单城，跨城市/跨年份外推需谨慎。</li>
          <li>O-D 表只有「月 × 星期 × 小时」的日型均值，没有日期与天气字段，因此不能做雨天/晴天的流向对比。</li>
          <li>可达性用 GTFS 计划时刻表，不含实时延误；Citi Bike 只有 2024-04 / 2024-10 两个月，接驳结论只到月度。</li>
        </ul>
      </section>
    </div>
  )
}
