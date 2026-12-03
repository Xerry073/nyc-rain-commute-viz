import React, { useMemo } from 'react'
import { useChart } from '../useChart.js'
import { ciOption } from '../ciChart.js'

/**
 * ⑩ 统计诊断：回归系数与 95% 置信区间。
 * 界面上的点估计必须带区间——尤其「降雨日 −0.02%」的区间跨 0，不能读成「没有影响」。
 */
export default function DiagPanel({ ci }) {
  const rows = useMemo(() => {
    const out = []
    for (const m of ci?.models || []) {
      for (const c of m.coefs) {
        out.push({
          label: `${m.id === 'main' ? '主模型' : '含异常日'} · ${c.label}`,
          pct: c.pct,
          lo: c.lo,
          hi: c.hi,
          meta: `n=${m.n} · R²=${m.r2} · p=${c.p < 0.001 ? '<0.001' : c.p.toFixed(3)}`,
          tone: c.sig ? '' : 'muted',
        })
      }
    }
    return out
  }, [ci])

  const option = useMemo(() => ciOption(rows, { xName: '日客流变化（系数 ± 95% CI）', labelWidth: 132 }), [rows])
  const ref = useChart(option)

  if (!ci) return null
  const main = ci.models?.find((m) => m.id === 'main')
  const rainDay = main?.coefs?.find((c) => c.key === 'rain_day')
  const rainMm = main?.coefs?.find((c) => c.key === 'rain_mm')

  return (
    <section className="panel p-diag">
      <header className="panel-hd">
        <div className="hd-title">
          <h2>⑩ 统计诊断</h2>
          <p className="q">
            每 1 mm {rainMm?.pct?.toFixed(2)}%（{rainMm?.lo?.toFixed(2)} ~ {rainMm?.hi?.toFixed(2)}）· 降雨日 {rainDay?.pct?.toFixed(2)}%（{rainDay?.lo?.toFixed(2)} ~ {rainDay?.hi?.toFixed(2)}，跨 0）
          </p>
        </div>
        <div className="map-ctl">
          <span className="ql">主模型 n={main?.n} · R²={main?.r2}</span>
        </div>
      </header>
      <div className="chart" ref={ref} />
      <p className="chart-foot">
        CI = 系数 ± 1.96×标准误；灰点表示 p≥0.05。校正后的早晚高峰（≈0 / −2.35%）是描述均值，不在这里配区间。
      </p>
    </section>
  )
}
