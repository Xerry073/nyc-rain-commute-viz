// 与 pipeline/config.py 对齐的前端常量
export const CITY = { name: '纽约', nameEn: 'New York City' }

export const HOURS = Array.from({ length: 24 }, (_, i) => i)

export const PEAK_HOURS = [7, 8, 9, 17, 18, 19]

export const BOROUGH_COLOR = {
  Manhattan: '#4f8cff',
  Brooklyn: '#22d3ee',
  Queens: '#a78bfa',
  Bronx: '#f5b544',
  'Staten Island': '#2ec4a6',
}

// 站点分型：X = 峰均比（越尖越脆弱），Y = 降雨日客流降幅
export function classifyStation(s, medPeak, medRain) {
  const sharp = (s.peak_ratio || 0) >= medPeak
  const rainHurt = (s.rain_pct || 0) <= medRain
  if (sharp && rainHurt) return { key: 'critical', label: '尖峰而雨敏', advice: '雨天与峰值双重冲击，最需要错峰与接驳替代' }
  if (sharp && !rainHurt) return { key: 'peak', label: '尖峰而稳健', advice: '峰值拥挤但抗雨，重点在扩容而非改线' }
  if (!sharp && rainHurt) return { key: 'rainy', label: '平峰而雨敏', advice: '雨天掉客更明显，需在雨天预留运力与接驳冗余' }
  return { key: 'resilient', label: '平缓而稳健', advice: '压力可控，可作为雨天与峰值的替代站' }
}

export const CLASS_COLOR = {
  critical: '#ff5f5f',
  peak: '#f5b544',
  rainy: '#22d3ee',
  resilient: '#2ec4a6',
}

export function median(arr) {
  const a = [...arr].filter((v) => typeof v === 'number' && Number.isFinite(v)).sort((x, y) => x - y)
  if (!a.length) return 0
  const m = Math.floor(a.length / 2)
  return a.length % 2 ? a[m] : (a[m - 1] + a[m]) / 2
}

export function fmt(n, d = 1) {
  if (n === null || n === undefined || Number.isNaN(n)) return '—'
  return Number(n).toFixed(d)
}

export function compact(n) {
  if (n === null || n === undefined) return '—'
  const v = Number(n)
  if (Math.abs(v) >= 1e6) return (v / 1e6).toFixed(2) + 'M'
  if (Math.abs(v) >= 1e3) return (v / 1e3).toFixed(0) + 'k'
  return String(Math.round(v))
}
