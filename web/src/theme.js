// 全局视觉常量：日间 / 夜间两套调色板。
// 组件里一律通过 C.xxx 取色（C 是 Proxy，读的是当前模式），
// 所以切换模式时只要在 App 渲染前调用 setThemeMode()，再把整块界面按 key 重挂一次即可。

const dark = {
  bg: '#0a0f1e',
  panel: '#111a2e',
  panelAlt: '#0d1526',
  border: '#1e2b45',
  text: '#e8eefc',
  sub: '#8fa3c8',
  muted: '#5c6f92',
  accent: '#4f8cff',
  cyan: '#22d3ee',
  safe: '#2ec4a6',
  warn: '#f5b544',
  danger: '#ff5f5f',
  rain: '#6aa9ff',
  violet: '#a78bfa',
  venue: '#ff8fab',
  district: '#c7d5ef',
  tooltipBg: 'rgba(8,13,26,0.96)',
  tooltipBorder: '#1e2b45',
  boroFill: 'rgba(30,47,78,0.62)',
  boroAlpha: 0.13,
  boroLine: 'rgba(112,146,196,0.34)',
  water: 'rgba(9,14,26,0.96)',
  boroLabel: 'rgba(150,180,225,0.45)',
  halo: 'rgba(6,10,20,0.9)',
  dotBorder: 'rgba(6,10,20,0.85)',
  stationLabel: '#dbe6fb',
  selBorder: '#ffffff',
  axisSplit: 'rgba(30,43,69,0.55)',
  cellRgb: '79,140,255',
  areaA: 'rgba(79,140,255,0.35)',
  areaB: 'rgba(79,140,255,0.01)',
  barNaive: 'rgba(255,95,95,0.45)',
  barAdj: 'rgba(46,196,166,0.8)',
  lineSoft: 'rgba(140,165,210,0.3)',
  reachBar: 'rgba(34,211,238,0.45)',
  heat: ['#0d1626', '#1e3a5f', '#22d3ee', '#f5b544', '#ff5f5f'],
}

const light = {
  bg: '#eef2f9',
  panel: '#ffffff',
  panelAlt: '#f7f9fd',
  border: '#d7e0ee',
  text: '#16233a',
  sub: '#40506a',
  muted: '#76849b',
  accent: '#2f6fe4',
  cyan: '#0e93b0',
  safe: '#12a08a',
  warn: '#d98a1a',
  danger: '#e04a4a',
  rain: '#3b82f6',
  violet: '#7c5cff',
  venue: '#d94b86',
  district: '#41506b',
  tooltipBg: 'rgba(255,255,255,0.98)',
  tooltipBorder: '#d7e0ee',
  boroFill: 'rgba(205,218,237,0.95)',
  boroAlpha: 0.18,
  boroLine: 'rgba(120,148,186,0.55)',
  water: '#e6eef8',
  boroLabel: 'rgba(60,86,128,0.5)',
  halo: 'rgba(255,255,255,0.92)',
  dotBorder: 'rgba(255,255,255,0.9)',
  stationLabel: '#16233a',
  selBorder: '#0f1a2c',
  axisSplit: 'rgba(160,178,205,0.5)',
  cellRgb: '47,111,228',
  areaA: 'rgba(47,111,228,0.22)',
  areaB: 'rgba(47,111,228,0.01)',
  barNaive: 'rgba(224,74,74,0.38)',
  barAdj: 'rgba(18,160,138,0.75)',
  lineSoft: 'rgba(120,140,175,0.45)',
  reachBar: 'rgba(14,147,176,0.4)',
  heat: ['#eef3fb', '#a9c8ee', '#3f8fdc', '#e9a43b', '#d94747'],
}

export const PALETTES = { dark, light }

let mode = 'dark'
export const setThemeMode = (m) => { mode = PALETTES[m] ? m : 'dark' }
export const getThemeMode = () => mode

// 读到的是「当前模式」的颜色；组件在渲染期取值即可
export const C = new Proxy({}, { get: (_, k) => (PALETTES[mode] || dark)[k] })

// 通勤压力 → 颜色（分位数断点，避免长尾把色阶压平）
export function pressureColor(p) {
  if (p >= 0.66) return C.danger
  if (p >= 0.4) return C.warn
  return C.safe
}

export function chartBase() {
  return {
    backgroundColor: 'transparent',
    textStyle: { color: C.sub, fontFamily: 'system-ui, "PingFang SC", "Microsoft YaHei", sans-serif' },
    grid: { left: 46, right: 18, top: 34, bottom: 30 },
  }
}

export function axisStyle(extra = {}) {
  return {
    axisLine: { lineStyle: { color: C.border } },
    axisTick: { show: false },
    axisLabel: { color: C.muted, fontSize: 10 },
    splitLine: { lineStyle: { color: C.axisSplit } },
    ...extra,
  }
}
