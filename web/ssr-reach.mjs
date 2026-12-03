import * as echarts from 'echarts'

const cats = Array.from({ length: 424 }, (_, i) => `S${i} St`)
const chart = echarts.init(null, null, { renderer: 'svg', ssr: true, width: 400, height: 300 })
chart.setOption({
  grid: { left: 70, right: 10, top: 10, bottom: 20 },
  xAxis: { type: 'value' },
  yAxis: { type: 'category', data: cats, inverse: true },
  dataZoom: [{ type: 'inside', yAxisIndex: 0, startValue: 0, endValue: 11 }],
  series: [{ type: 'bar', data: cats.map((_, i) => i) }],
})
const svg = chart.renderToSVGString()
const labels = (svg.match(/>S\d+ St</g) || []).length
console.log('visible labels:', labels, 'bars:', (svg.match(/<path/g) || []).length)
