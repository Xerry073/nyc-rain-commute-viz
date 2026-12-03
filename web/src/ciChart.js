import { C, axisStyle } from './theme.js'

const pct = (v) => `${v > 0 ? '+' : ''}${v.toFixed(1)}%`

/**
 * Horizontal "point + 95% CI whisker" chart shared by the storm, heterogeneity
 * and diagnostics panels.  rows: [{label, pct, lo, hi, meta?, tone?}]
 */
export function ciOption(rows, { xName = '%', labelWidth = 104 } = {}) {
  const labels = rows.map((r) => r.label)
  const data = rows.map((r, i) => [i, r.lo, r.hi, r.pct, r.tone || ''])

  return {
    backgroundColor: 'transparent',
    grid: { left: labelWidth, right: 26, top: 12, bottom: 24 },
    tooltip: {
      trigger: 'item',
      backgroundColor: C.tooltipBg,
      borderColor: C.tooltipBorder,
      textStyle: { color: C.text, fontSize: 11 },
      formatter: (p) => {
        const r = rows[p.dataIndex]
        return `<b>${r.label}</b><br/>${pct(r.pct)} &nbsp; 95% CI ${pct(r.lo)} ~ ${pct(r.hi)}`
          + (r.meta ? `<br/><span style="opacity:.75">${r.meta}</span>` : '')
      },
    },
    xAxis: axisStyle({
      type: 'value',
      name: xName,
      nameTextStyle: { color: C.muted, fontSize: 9 },
      axisLabel: { color: C.muted, fontSize: 9, formatter: (v) => `${Math.round(v)}%` },
    }),
    yAxis: axisStyle({
      type: 'category',
      data: labels,
      inverse: true,
      axisLabel: { color: C.sub, fontSize: 9, width: labelWidth - 10, overflow: 'truncate' },
      splitLine: { show: false },
    }),
    series: [
      {
        type: 'custom',
        // [categoryIndex, lo, hi, point, tone]
        encode: { x: [1, 2, 3], y: 0 },
        data,
        renderItem(params, api) {
          const idx = api.value(0)
          const tone = api.value(4)
          const lo = api.coord([api.value(1), idx])
          const hi = api.coord([api.value(2), idx])
          const mid = api.coord([api.value(3), idx])
          const y = lo[1]
          const color = tone === 'muted' ? C.muted : C.cyan
          return {
            type: 'group',
            children: [
              {
                type: 'line',
                shape: { x1: lo[0], y1: y, x2: hi[0], y2: y },
                style: { stroke: C.muted, lineWidth: 1, opacity: 0.55 },
              },
              {
                type: 'line',
                shape: { x1: lo[0], y1: y - 3, x2: lo[0], y2: y + 3 },
                style: { stroke: C.muted, lineWidth: 1, opacity: 0.55 },
              },
              {
                type: 'line',
                shape: { x1: hi[0], y1: y - 3, x2: hi[0], y2: y + 3 },
                style: { stroke: C.muted, lineWidth: 1, opacity: 0.55 },
              },
              { type: 'circle', shape: { cx: mid[0], cy: y, r: 3.4 }, style: { fill: color } },
            ],
          }
        },
      },
    ],
  }
}
