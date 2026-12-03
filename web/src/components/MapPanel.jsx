import React, { useEffect, useMemo, useRef, useState } from 'react'
import { useChart } from '../useChart.js'
import { C } from '../theme.js'
import { fmt, BOROUGH_COLOR } from '../model.js'
import { shortName } from '../graph.js'

// 脆弱性色阶：低 → 高
const RAMP = [
  [0.0, [26, 196, 166]],
  [0.35, [34, 211, 238]],
  [0.65, [245, 181, 68]],
  [1.0, [255, 95, 95]],
]

function ramp(t) {
  t = Math.max(0, Math.min(1, t))
  for (let i = 1; i < RAMP.length; i++) {
    const [p1, c1] = RAMP[i - 1]
    const [p2, c2] = RAMP[i]
    if (t <= p2) {
      const k = (t - p1) / (p2 - p1 || 1)
      const c = c1.map((v, j) => Math.round(v + (c2[j] - v) * k))
      return `rgb(${c[0]},${c[1]},${c[2]})`
    }
  }
  return C.danger
}

const LAYERS = [
  { id: 'riders', label: '客流规模' },
  { id: 'vuln', label: '脆弱性' },
  { id: 'rain', label: '雨敏度' },
]

// 行政区图例（底图按区着色，图例列出五区）
const BORO_CN = {
  Manhattan: '曼哈顿',
  Brooklyn: '布鲁克林',
  Queens: '皇后区',
  Bronx: '布朗克斯',
  'Staten Island': '斯塔滕岛',
}

const hexRgb = (h) => {
  const n = parseInt(String(h).replace('#', ''), 16)
  return `${(n >> 16) & 255},${(n >> 8) & 255},${n & 255}`
}

// 地标类型的中文说法（tooltip 用白话，不直接露英文内部字段）
const KIND_CN = {
  park: '公园绿地',
  tower: '高楼观景',
  monument: '纪念碑',
  bridge: '桥梁',
  museum: '博物馆',
  heritage: '历史建筑',
  transport: '交通设施',
  venue: '体育/演出场馆',
  district: '街区',
}

// 人数用「万」讲，避免 11k / 127,079 这类读起来费劲的写法
const wan = (v) =>
  v == null ? '—' : v >= 10000 ? `${(v / 10000).toFixed(1)} 万` : `${Math.round(v)}`

// 时间轴只服务「客流规模」层：24 个格子，早/晚高峰用琥珀色底标出来
const HOURS = Array.from({ length: 24 }, (_, i) => i)
const PEAK_HOURS = new Set([7, 8, 9, 17, 18, 19])
const TICKS = [0, 6, 12, 18, 23]
const periodName = (h) =>
  h <= 5 ? '深夜' : h === 6 ? '清晨' : h <= 9 ? '早高峰' : h <= 11 ? '上午'
    : h <= 13 ? '午间' : h <= 16 ? '下午' : h <= 19 ? '晚高峰' : h <= 21 ? '晚间' : '夜间'

const KIND_STYLE = () => ({
  park: { color: C.safe, symbol: 'rect', size: 9 },
  tower: { color: C.warn, symbol: 'diamond', size: 11 },
  monument: { color: C.warn, symbol: 'diamond', size: 11 },
  bridge: { color: C.violet, symbol: 'triangle', size: 11 },
  museum: { color: C.violet, symbol: 'roundRect', size: 9 },
  heritage: { color: C.violet, symbol: 'roundRect', size: 9 },
  transport: { color: C.cyan, symbol: 'circle', size: 10 },
  venue: { color: C.venue, symbol: 'pin', size: 14 },
  district: { color: C.district, symbol: 'pin', size: 13 },
})

export default function MapPanel({
  stations, cells, lines, landmarks, boroughs, od,
  layer, hour, onHour, selected, onSelect, onChangeLayer,
  showLandmarks, onToggleLandmarks, reach, children, keysDisabled, focus, route,
}) {
  const selectedSt = useMemo(
    () => stations.find((s) => s.name === selected) || null,
    [stations, selected]
  )

  // 量出地图容器的真实宽高，用来把经纬度换算成「不变形」的轴范围
  const wrapRef = useRef(null)
  const [box, setBox] = useState({ w: 0, h: 0 })
  // 自己做取景：{cx, cy, zoom}，null = 整幅。不用 dataZoom，是因为它把两个轴
  // 绑成一个缩放窗口，拖拽时两轴按同一比例联动，在这张「地理等比例」画布上
  // 会被轴边界钳成只能斜着走。
  const [nav, setNav] = useState(null)
  // 纯线路模式：只留行政区底图 + 地铁线网，隐藏网格、站点、地标
  const [bare, setBare] = useState(true)
  // 站名搜索：输入即筛选，回车/点击定位并把取景推过去
  const [query, setQuery] = useState('')
  const [qOpen, setQOpen] = useState(false)
  const [qIdx, setQIdx] = useState(0)
  const searchRef = useRef(null)
  // 通勤流：把 OD 估计里最强的走廊画成弧线（上午看进向、下午看出向）
  const [flow, setFlow] = useState(false)
  // 右侧卡片点「定位」时，把视窗推过去
  const lastFocus = useRef(0)
  useEffect(() => {
    if (!focus?.name || focus.seq === lastFocus.current) return
    const s = stations.find((x) => x.name === focus.name)
    if (!s) return
    lastFocus.current = focus.seq
    if (bare) setBare(false)
    setNav(clampNav({ cx: s.lon, cy: s.lat, zoom: 5 }, bbox))
  }, [focus, stations])
  // 键盘：/ 搜索、←→ 调小时、空格播放、B 纯线路、L 地标、R 还原、Esc 取消
  useEffect(() => {
    const onKey = (e) => {
      if (keysDisabled) return
      const tag = (e.target?.tagName || '').toLowerCase()
      const typing = tag === 'input' || tag === 'textarea' || e.target?.isContentEditable
      if (typing) return
      if (e.metaKey || e.ctrlKey || e.altKey) return
      const k = e.key
      if (k === '/') {
        e.preventDefault()
        searchRef.current?.focus()
        return
      }
      if (k === 'Escape') {
        if (qOpen) setQOpen(false)
        else if (selected) onSelect?.(null)
        return
      }
      if (k === 'ArrowRight' || k === 'ArrowLeft') {
        if (bare || layer !== 'riders' || !onHour) return
        e.preventDefault()
        onHour((hourRef.current + (k === 'ArrowRight' ? 1 : 23)) % 24)
        return
      }
      if (k === ' ' && !bare && layer === 'riders' && onHour) {
        e.preventDefault()
        setPlaying((p) => !p)
        return
      }
      if (k === 'b' || k === 'B') setBare((b) => !b)
      else if (k === 'l' || k === 'L') onToggleLandmarks?.(!showLandmarks)
      else if (k === 'r' || k === 'R') setNav(null)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [bare, layer, showLandmarks, qOpen, selected, onHour, onSelect, onToggleLandmarks, keysDisabled])
  const dragRef = useRef(null)
  const tapRef = useRef(0)
  const navRef = useRef(null)
  const baseRef = useRef(null)
  const boxRef = useRef({ w: 1, h: 1 })

  // —— 时间轴：只在「客流规模」层出现，可拖动、可自动播放 ——
  const [playing, setPlaying] = useState(false)
  const railRef = useRef(null)
  const scrubRef = useRef(false)
  const hourRef = useRef(hour)
  hourRef.current = hour
  useEffect(() => {
    if (!playing || !onHour) return
    const id = setInterval(() => onHour((hourRef.current + 1) % 24), 900)
    return () => clearInterval(id)
  }, [playing, onHour])

  const pickHour = (clientX) => {
    const el = railRef.current
    if (!el || !onHour) return
    const r = el.getBoundingClientRect()
    const t = Math.min(0.999, Math.max(0, (clientX - r.left) / r.width))
    onHour(Math.min(23, Math.floor(t * 24)))
  }
  useEffect(() => {
    const el = wrapRef.current
    if (!el) return
    const apply = () => {
      const r = el.getBoundingClientRect()
      setBox((b) => (Math.abs(b.w - r.width) < 1 && Math.abs(b.h - r.height) < 1 ? b : { w: r.width, h: r.height }))
    }
    apply()
    const ro = new ResizeObserver(apply)
    ro.observe(el)
    return () => ro.disconnect()
  }, [])

  // 底图范围：站点 bbox + 2% 留白，再按容器宽高比扩到「地理上不变形」
  const bbox = useMemo(() => {
    const xs = stations.map((s) => s.lon)
    const ys = stations.map((s) => s.lat)
    let x0 = Math.min(...xs), x1 = Math.max(...xs)
    let y0 = Math.min(...ys), y1 = Math.max(...ys)
    const padX = (x1 - x0) * 0.02
    const padY = (y1 - y0) * 0.02
    x0 -= padX; x1 += padX; y0 -= padY; y1 += padY

    // 经度方向的物理长度要乘 cos(lat)，面板又通常是横向长条，所以按比例补足较短的一边
    const A = box.w > 0 && box.h > 0 ? box.w / box.h : 1.2
    const kx = Math.cos(((y0 + y1) / 2) * Math.PI / 180)
    const Lx = x1 - x0
    const Ly = y1 - y0
    const needX = (Ly * A) / kx
    if (needX > Lx) {
      const d = (needX - Lx) / 2
      x0 -= d; x1 += d
    } else {
      const needY = (Lx * kx) / A
      if (needY > Ly) {
        const d = (needY - Ly) / 2
        y0 -= d; y1 += d
      }
    }
    return { x0, x1, y0, y1 }
  }, [stations, box.w, box.h])

  // 把取景夹在底图范围内，留一点边，避免拖到「只有黑底」的地方
  const clampNav = (n, b) => {
    const spanX = (b.x1 - b.x0) / n.zoom
    const spanY = spanX * ((b.y1 - b.y0) / (b.x1 - b.x0))
    const loX = b.x0 + spanX / 2 - spanX * 0.15
    const hiX = b.x1 - spanX / 2 + spanX * 0.15
    const loY = b.y0 + spanY / 2 - spanY * 0.15
    const hiY = b.y1 - spanY / 2 + spanY * 0.15
    return {
      cx: loX > hiX ? (b.x0 + b.x1) / 2 : Math.min(hiX, Math.max(loX, n.cx)),
      cy: loY > hiY ? (b.y0 + b.y1) / 2 : Math.min(hiY, Math.max(loY, n.cy)),
      zoom: n.zoom,
    }
  }

  const axes = useMemo(() => {
    const b = bbox
    const zoom = nav?.zoom ?? 1
    const spanX = (b.x1 - b.x0) / zoom
    const spanY = spanX * ((b.y1 - b.y0) / (b.x1 - b.x0))
    const cx = nav?.cx ?? (b.x0 + b.x1) / 2
    const cy = nav?.cy ?? (b.y0 + b.y1) / 2
    return { x0: cx - spanX / 2, x1: cx + spanX / 2, y0: cy - spanY / 2, y1: cy + spanY / 2 }
  }, [bbox, nav])

  navRef.current = nav
  baseRef.current = bbox
  boxRef.current = box

  // 路线规划：把路径上的站点连成折线，并把取景推到整条线
  const routePts = useMemo(() => {
    if (!route?.names?.length) return []
    const byName = new Map(stations.map((s) => [s.name, s]))
    return route.names.map((n) => byName.get(n)).filter(Boolean).map((s) => [s.lon, s.lat])
  }, [route, stations])

  useEffect(() => {
    const b = baseRef.current
    if (!b || routePts.length < 2) return
    const xs = routePts.map((p) => p[0])
    const ys = routePts.map((p) => p[1])
    const spanX = Math.max(...xs) - Math.min(...xs)
    const zoom = Math.min(9, Math.max(1.4, (b.x1 - b.x0) / Math.max(spanX * 1.7, 0.012)))
    setNav(clampNav({
      cx: (Math.min(...xs) + Math.max(...xs)) / 2,
      cy: (Math.min(...ys) + Math.max(...ys)) / 2,
      zoom,
    }, b))
  }, [routePts])

  // 滚轮：以光标所指的经纬度为锚点缩放
  useEffect(() => {
    const el = wrapRef.current
    if (!el) return
    const onWheel = (e) => {
      const b = baseRef.current
      const bx = boxRef.current
      if (!b || !bx.w || !bx.h) return
      e.preventDefault()
      const rect = el.getBoundingClientRect()
      const px = e.clientX - rect.left
      const py = e.clientY - rect.top
      const W = rect.width || 1
      const H = rect.height || 1
      const r = (b.y1 - b.y0) / (b.x1 - b.x0)
      const cur = navRef.current || { cx: (b.x0 + b.x1) / 2, cy: (b.y0 + b.y1) / 2, zoom: 1 }
      const sx = (b.x1 - b.x0) / cur.zoom
      const sy = sx * r
      const lng = cur.cx - sx / 2 + (px / W) * sx
      const lat = cur.cy + sy / 2 - (py / H) * sy
      const zoom = Math.min(16, Math.max(1, cur.zoom * Math.exp(-e.deltaY * 0.0018)))
      const sx2 = (b.x1 - b.x0) / zoom
      const sy2 = sx2 * r
      setNav(clampNav({ cx: lng + sx2 * (0.5 - px / W), cy: lat - sy2 * (0.5 - py / H), zoom }, b))
    }
    el.addEventListener('wheel', onWheel, { passive: false })
    return () => el.removeEventListener('wheel', onWheel)
  }, [])

  // 拖拽：像素位移换算成经纬度位移，两轴各自独立
  const onDown = (e) => {
    if (e.button !== 0) return
    const b = bbox
    const cur = nav || { cx: (b.x0 + b.x1) / 2, cy: (b.y0 + b.y1) / 2, zoom: 1 }
    dragRef.current = { x: e.clientX, y: e.clientY, cur }
    tapRef.current = 0
  }
  const onMove = (e) => {
    const d = dragRef.current
    if (!d) return
    const b = bbox
    const r = (b.y1 - b.y0) / (b.x1 - b.x0)
    const sx = (b.x1 - b.x0) / d.cur.zoom
    const sy = sx * r
    const dx = e.clientX - d.x
    const dy = e.clientY - d.y
    if (Math.abs(dx) + Math.abs(dy) < 1) return
    tapRef.current = Math.abs(dx) + Math.abs(dy)
    setNav(
      clampNav(
        { cx: d.cur.cx - (dx * sx) / (box.w || 1), cy: d.cur.cy + (dy * sy) / (box.h || 1), zoom: d.cur.zoom },
        b
      )
    )
  }
  const onUp = () => {
    dragRef.current = null
  }

  const option = useMemo(() => {
    const vmax = Math.max(...stations.map((s) => s.vulnerability || 0), 0.001)
    const rmin = Math.min(...stations.map((s) => s.rain_pct ?? 0))
    const rmax = Math.max(...stations.map((s) => s.rain_pct ?? 0))

    const cellData = cells.map((c) => ({
      value: [c.lon, c.lat, c.riders, c.stations],
      itemStyle: { color: `rgba(${C.cellRgb},${0.05 + 0.45 * Math.min(1, (c.riders || 0) / 60000)})` },
    }))

    const lineData = (lines || [])
      .flatMap((ln) => {
        // 一条线可能有多个分支（如 A 线的 Lefferts 支线），逐条画
        const runs = ln.branches?.length ? ln.branches : [ln.stops]
        return runs.map((stops) => ({
          coords: stops.map((s) => [s.lon, s.lat]),
          lineStyle: { color: ln.color || C.accent },
        }))
      })
      .filter((d) => d.coords.length > 1)

    const bmax = Math.max(...stations.map((s) => s.avg_daily || 1), 1)

    // 通勤流：OD 估计里客流最强的 140 条走廊。上午（<12 时）看进向，下午看出向
    const peakRows = od ? (hour < 12 ? od.am : od.pm) : []
    const flowMax = Math.max(1, ...peakRows.slice(0, 140).map((p) => p.v))
    const boroName = new Map(stations.map((s) => [s.name, s.borough]))
    const flowData =
      flow && peakRows.length
        ? peakRows.slice(0, 140).map((p) => {
            const rgb = hexRgb(BOROUGH_COLOR[boroName.get(p.o)] || C.accent)
            return {
              coords: [[p.lon, p.lat], [p.dlon, p.dlat]],
              value: p.v,
              o: p.o,
              d: p.d,
              lineStyle: {
                color: `rgba(${rgb},0.62)`,
                width: 0.7 + 3.0 * Math.sqrt(p.v / flowMax),
                curveness: 0.22,
                opacity: 0.75,
              },
            }
          })
        : []

    // 底图：五个行政区的简化边界（本地数据，无瓦片依赖，可离线）
    const boroSeries = boroughs?.boroughs?.length
      ? {
          name: '行政区',
          type: 'custom',
          silent: true,
          z: 0,
          clip: true,
          coordinateSystem: 'cartesian2d',
          data: boroughs.boroughs.map((b, i) => [i, 0]),
          renderItem: (params, api) => {
            const b = boroughs.boroughs[params.dataIndex]
            if (!b?.polygons?.length) return null
            const rgb = hexRgb(BOROUGH_COLOR[b.name] || C.accent)
            const land = `rgba(${rgb},${C.boroAlpha})`
            const edge = `rgba(${rgb},0.55)`
            const children = []
            // 一个多边形 = 一块连续的陆地：外环上色，内环（海湾/河道/水库）盖水色
            b.polygons.forEach((poly) => {
              children.push({
                type: 'polygon',
                shape: { points: poly.outer.map(([lon, lat]) => api.coord([lon, lat])) },
                style: { fill: land, stroke: edge, lineWidth: 0.9 },
              })
              poly.holes.forEach((hole) => {
                children.push({
                  type: 'polygon',
                  shape: { points: hole.map(([lon, lat]) => api.coord([lon, lat])) },
                  style: { fill: C.water, stroke: C.boroLine, lineWidth: 0.8 },
                })
              })
            })
            return { type: 'group', children }
          },
        }
      : null

    const boroLabels = boroughs?.boroughs?.length
      ? {
          name: '行政区名',
          type: 'scatter',
          silent: true,
          z: 0.6,
          data: boroughs.boroughs
            // 取景裁到站点范围后，落在框外的区（如 Staten Island）不画名字，免得露出半截文字
            .filter((b) => {
              const mx = (bbox.x1 - bbox.x0) * 0.02
              const my = (bbox.y1 - bbox.y0) * 0.02
              const [lx, ly] = b.label
              return lx > bbox.x0 + mx && lx < bbox.x1 - mx && ly > bbox.y0 + my && ly < bbox.y1 - my
            })
            .map((b) => ({ value: b.label, name: b.name })),
          symbolSize: 1,
          itemStyle: { opacity: 0 },
          label: {
            show: true,
            position: 'inside',
            formatter: (p) => p.name,
            color: C.boroLabel,
            fontSize: 11,
            fontWeight: 500,
            textBorderColor: C.halo,
            textBorderWidth: 2,
          },
        }
      : null

    const stationData = stations.map((s) => {
      const gids = s.gtfs_ids?.length ? s.gtfs_ids : [s.gtfs_id]
      const isSel = s.name === selected
      const isReach = reach ? gids.some((g) => g != null && reach.set.has(String(g))) : false
      const mins = reach && isReach
        ? Math.min(...gids.map((g) => reach.dist.get(String(g)) ?? 99))
        : null

      const shape = s.hourly_shape?.[hour] ?? null
      const ridersNow = shape != null ? shape * (s.avg_daily || 0) * 24 * (s.peak_ratio || 1) : s.avg_daily

      // 颜色和大小都跟着当前图层：客流规模→客流色阶，脆弱性→脆弱性色阶，雨敏度→反向色阶。
      // （以前「客流规模」这层按行政区上色，和底部图例写的低→高完全对不上）
      const base = layer === 'vuln'
        ? ramp((s.vulnerability || 0) / vmax)
        : layer === 'rain'
          ? ramp(1 - ((s.rain_pct ?? 0) - rmin) / ((rmax - rmin) || 1))
          : ramp(Math.sqrt((ridersNow || 0) / bmax))

      // 尺寸只表达客流规模；脆弱性/雨敏度已有颜色编码，不再叠一层大小
      const sizeK = layer === 'riders' ? Math.sqrt((ridersNow || 0) / bmax) : null

      let borderColor = C.dotBorder
      let borderWidth = 1.2
      let opacity = 0.88
      if (s.is_hub) {
        borderColor = C.warn
        borderWidth = 2.2
      }
      if (reach && !isSel) {
        if (isReach) {
          borderColor = C.cyan
          borderWidth = 1.8
        } else {
          opacity = 0.13
          borderColor = C.halo
          borderWidth = 0.6
        }
      }
      if (isSel) {
        borderColor = C.selBorder
        borderWidth = 3.2
        opacity = 1
      }

      return {
        value: [
          s.lon, s.lat, s.avg_daily, s.name, s.borough, s.vulnerability,
          s.rain_pct, s.peak_ratio, s.reach_30, mins, s.is_hub, s.peak_hour,
        ],
        // 线网模式：站点缩成中性小节点，只看结构，不表达客流/脆弱性
        symbolSize: bare ? 3.2 : (sizeK == null ? (s.is_hub ? 9.5 : 7.5) : 4 + 16 * sizeK),
        itemStyle: { color: bare ? C.sub : base, opacity: bare ? 0.85 : opacity, borderColor, borderWidth: bare ? (s.is_hub ? 1.6 : 0.9) : borderWidth },
        label: s.is_hub && !reach && !bare
          ? {
              show: true, position: 'top', distance: 5,
              formatter: shortName(s.name), fontSize: 9, color: C.warn,
              textBorderColor: C.halo, textBorderWidth: 2,
            }
          : { show: false },
        emphasis: { itemStyle: { borderColor: C.selBorder, borderWidth: 2 } },
      }
    })

    const landmarkData = (landmarks || []).map((l) => {
      const KS = KIND_STYLE()
      const st = KS[l.kind] || KS.district
      return {
        value: [l.lon, l.lat, l.name, l.kind],
        symbol: st.symbol,
        symbolSize: st.size,
        itemStyle: { color: st.color, opacity: 0.95, borderColor: C.dotBorder, borderWidth: 1 },
        label: {
          show: true, position: 'right', distance: 3,
          formatter: l.name.length > 24 ? l.name.slice(0, 23) + '…' : l.name,
          fontSize: 9, color: C.stationLabel,
          textBorderColor: C.halo, textBorderWidth: 2.5,
        },
      }
    })

    return {
      backgroundColor: 'transparent',
      // 缩放/平移期间关掉所有动画：底图多边形是自定义系列，按新轴范围立即重算，
      // 而散点/线路默认会补间 300ms，两边速度不一致看起来就是「底图追不上线网」
      animation: !nav,
      animationDuration: 380,
      animationDurationUpdate: nav ? 0 : 300,
      animationEasingUpdate: 'linear',
      grid: { left: 6, right: 6, top: 6, bottom: 6 },
      tooltip: {
        trigger: 'item',
        backgroundColor: C.tooltipBg,
        borderColor: C.border,
        textStyle: { color: C.text, fontSize: 12 },
        formatter: (p) => {
          if (p.seriesName === '站点') {
            const [, , daily, name, boro, vuln, rain, peak, reach30, mins, hub, peakHour] = p.value
            const rainTxt =
              rain == null
                ? '没有样本'
                : rain < 0
                  ? `比不下雨时少 <b>${Math.abs(rain).toFixed(1)}%</b>`
                  : `比不下雨时多 <b>${rain.toFixed(1)}%</b>`
            return `<b>${name}</b><br/>
              <span style="color:${C.muted}">${BORO_CN[boro] || boro}${hub ? ' · 换乘枢纽' : ''}</span><br/>
              每天约 <b>${wan(daily)}</b> 人次进站<br/>
              下雨天客流${rainTxt}<br/>
              高峰小时${peakHour != null ? `（${peakHour} 时）` : ''}客流是全天平均的 <b>${fmt(peak, 1)} 倍</b><br/>
              脆弱性 <b>${fmt(vuln, 2)}</b>（0–1，越高越怕雨）<br/>
              从这站出发，30 分钟能到 <b>${reach30 ?? '—'}</b> 个站${
                mins != null && mins > 0
                  ? `<br/><span style="color:${C.cyan}">从你选中的站过来约 ${Math.round(mins)} 分钟</span>`
                  : ''
              }`
          }
          if (p.seriesName === '地标') {
            return `<b>${p.value[2]}</b><br/><span style="color:${C.muted}">${KIND_CN[p.value[3]] || p.value[3]}</span>`
          }
          if (p.seriesName === '网格') {
            const [, , riders, n] = p.value
            return `这一格每小时约 <b>${wan(riders)}</b> 人进站<br/>共 ${n} 个站`
          }
          if (p.seriesName === '通勤流') {
            const d = p.data || {}
            return `<b>${d.o} → ${d.d}</b><br/>
              平均每个工作日 <b>${wan(p.value)}</b> 人次<br/>
              <span style="color:${C.muted}">2024 · 工作日${hour < 12 ? ' 7–9 时' : ' 17–19 时'} · OD 估计</span>`
          }
          return ''
        },
      },
      xAxis: { type: 'value', min: axes.x0, max: axes.x1, show: false },
      yAxis: { type: 'value', min: axes.y0, max: axes.y1, show: false },
      series: [
        boroSeries,
        boroLabels,
        !bare && { name: '网格', type: 'scatter', data: cellData, symbol: 'rect', symbolSize: 8, z: 1, silent: true },
        {
          name: '线路', type: 'lines', coordinateSystem: 'cartesian2d', polyline: true,
          data: lineData, z: 2, silent: true,
          lineStyle: { width: bare ? 1.8 : 1.4, opacity: reach ? 0.2 : bare ? 0.75 : 0.42 },
        },
        flowData.length > 0 && {
          name: '通勤流', type: 'lines', coordinateSystem: 'cartesian2d',
          data: flowData, z: 2.2, cursor: 'help',
          effect: {
            show: true, period: 5, trailLength: 0.25,
            symbol: 'circle', symbolSize: 2.2, color: 'rgba(255,255,255,0.65)',
          },
        },
        routePts.length > 1 && {
          name: '路径', type: 'lines', coordinateSystem: 'cartesian2d', polyline: true,
          data: [{ coords: routePts }], z: 6, silent: true,
          lineStyle: { width: 4, color: C.warn, opacity: 0.95, shadowBlur: 8, shadowColor: C.warn },
        },
        routePts.length > 1 && {
          name: '途经站', type: 'scatter', data: routePts.slice(1, -1),
          symbolSize: 5.5, z: 6.5, silent: true,
          itemStyle: { color: C.warn, borderColor: C.panel, borderWidth: 1 },
        },
        showLandmarks && {
          name: '地标', type: 'scatter', data: landmarkData, z: 2.5, cursor: 'help',
          labelLayout: { hideOverlap: true },
        },
        {
          name: '站点', type: 'scatter', data: stationData, z: 3, cursor: 'pointer',
          labelLayout: { hideOverlap: true },
        },
      ].filter(Boolean),
    }
  }, [stations, cells, lines, landmarks, boroughs, od, flow, layer, hour, selected, showLandmarks, reach, axes, bare, routePts])

  // 搜站名：最多 8 条，命中后选中并缩放过去
  const hits = useMemo(() => {
    const q = query.trim().toLowerCase()
    if (!q) return []
    return stations.filter((s) => s.name.toLowerCase().includes(q)).slice(0, 8)
  }, [stations, query])

  const gotoStation = (s) => {
    if (!s) return
    if (bare) setBare(false)
    onSelect?.(s.name)
    setNav(clampNav({ cx: s.lon, cy: s.lat, zoom: 5 }, bbox))
    setQuery('')
    setQOpen(false)
  }

  const ref = useChart(
    option,
    (p) => {
      // 刚拖过图就不要顺带选中站点
      if (tapRef.current > 6) return
      if (p.seriesName === '站点' && p.value) onSelect?.(p.value[3])
    },
    () => onSelect?.(null)
  )

  return (
    <section className="panel p-map">
      <header className="panel-hd">
        <div className="hd-title">
          <h2>通勤压力地图</h2>
          <p className="q">
            {reach
              ? `已选中 ${shortName(selectedSt?.name)}：高亮为 30 分钟内可达的 ${reach.set.size} 个站点`
              : '\u00a0'}
          </p>
        </div>
        <div className="map-ctl">
          {layer === 'riders' && !bare ? (
            <div className="tl-row">
              <button
                className={playing ? 'tl-play on' : 'tl-play'}
                onClick={() => setPlaying(!playing)}
                title={playing ? '暂停' : '自动播放一天 24 小时'}
                aria-label={playing ? '暂停' : '自动播放'}
              >
                <i className={playing ? 'ico-pause' : 'ico-play'} />
              </button>
              <div className="tl-main">
                <div
                  className="tl-rail"
                  ref={railRef}
                  onPointerDown={(e) => {
                    setPlaying(false)
                    scrubRef.current = true
                    e.currentTarget.setPointerCapture?.(e.pointerId)
                    pickHour(e.clientX)
                  }}
                  onPointerMove={(e) => { if (scrubRef.current) pickHour(e.clientX) }}
                  onPointerUp={() => { scrubRef.current = false }}
                  onPointerCancel={() => { scrubRef.current = false }}
                >
                  {HOURS.map((h) => (
                    <span
                      key={h}
                      className={`tl-slot${h === hour ? ' on' : ''}${PEAK_HOURS.has(h) ? ' peak' : ''}`}
                    />
                  ))}
                  <i className="tl-head" style={{ left: `${((hour + 0.5) / 24) * 100}%` }} />
                </div>
                <div className="tl-ticks">
                  {TICKS.map((h) => (
                    <button
                      key={h}
                      type="button"
                      className={h === hour ? 'tl-tick on' : 'tl-tick'}
                      style={{ left: `${((h + 0.5) / 24) * 100}%` }}
                      onClick={() => { setPlaying(false); onHour?.(h) }}
                      title={`跳到 ${String(h).padStart(2, '0')}:00`}
                    >
                      {String(h).padStart(2, '0')}
                    </button>
                  ))}
                </div>
              </div>
              <div className="tl-now">
                <b>{String(hour).padStart(2, '0')}:00</b>
                <span>{periodName(hour)}</span>
              </div>
            </div>
          ) : (
            <div className="tl-row tl-off">
              <span className="tl-note">{bare ? '纯线路模式只显示线网结构' : '仅「客流规模」层显示时间轴'}</span>
            </div>
          )}

          <div className="ctl-row">
            <button
              className={bare ? 'ghost on' : 'ghost'}
              onClick={() => setBare(!bare)}
              title="隐藏站点、网格与地标，只保留地铁线网和行政区底图"
            >
              {bare ? '显示数据' : '纯线路'}
            </button>
            <button
              className={showLandmarks ? 'ghost on' : 'ghost'}
              onClick={() => onToggleLandmarks?.(!showLandmarks)}
              title="显示/隐藏地标与交通枢纽名称"
            >
              地标 · 枢纽
            </button>
            <button
              className={flow ? 'ghost on' : 'ghost'}
              onClick={() => setFlow(!flow)}
              disabled={!od}
              title="2024 年工作日高峰客流最强的 140 条起讫走廊；上午看进向、下午看出向"
            >
              通勤流
            </button>
            <div className="seg">
              {LAYERS.map((l) => (
                <button key={l.id} className={layer === l.id ? 'seg-btn on' : 'seg-btn'}
                        disabled={bare}
                        onClick={() => onChangeLayer(l.id)}>
                  {l.label}
                </button>
              ))}
            </div>
          </div>
        </div>
      </header>

      <div
        className="chart-wrap"
        ref={wrapRef}
        onPointerDown={onDown}
        onPointerMove={onMove}
        onPointerUp={onUp}
        onPointerCancel={onUp}
        onDoubleClick={() => setNav(null)}
      >
        <div className="chart" ref={ref} />
        <div
          className="map-search"
          onPointerDown={(e) => e.stopPropagation()}
          onWheel={(e) => e.stopPropagation()}
          onDoubleClick={(e) => e.stopPropagation()}
        >
          <input
            ref={searchRef}
            value={query}
            placeholder="搜站名（按 / 聚焦）"
            aria-label="搜索车站"
            onChange={(e) => { setQuery(e.target.value); setQOpen(true); setQIdx(0) }}
            onFocus={() => setQOpen(true)}
            onBlur={() => window.setTimeout(() => setQOpen(false), 140)}
            onKeyDown={(e) => {
              if (e.key === 'Escape') { setQOpen(false); e.currentTarget.blur() }
              if (e.key === 'ArrowDown') {
                e.preventDefault()
                setQOpen(true)
                setQIdx((i) => Math.min(i + 1, Math.max(hits.length - 1, 0)))
              }
              if (e.key === 'ArrowUp') {
                e.preventDefault()
                setQIdx((i) => Math.max(i - 1, 0))
              }
              if (e.key === 'Enter' && hits[qIdx]) { e.preventDefault(); gotoStation(hits[qIdx]) }
            }}
          />
          {qOpen && hits.length > 0 && (
            <div className="ms-list" role="listbox">
              {hits.map((s, i) => (
                <button
                  key={s.id}
                  className={i === qIdx ? 'ms-item on' : 'ms-item'}
                  role="option"
                  aria-selected={i === qIdx}
                  onMouseDown={(e) => e.preventDefault()}
                  onMouseEnter={() => setQIdx(i)}
                  onClick={() => gotoStation(s)}
                >
                  <span className="ms-nm">{shortName(s.name)}</span>
                  <span className="ms-meta">
                    {BORO_CN[s.borough] || s.borough} · 日均 {wan(s.avg_daily)}
                  </span>
                </button>
              ))}
            </div>
          )}
        </div>
      </div>
      {children}
      <footer className="legend-row">
        <div className="lg-line" style={{ visibility: bare ? 'hidden' : 'visible' }}>
          <span className="lg-title">
            {layer === 'riders' ? '客流规模' : layer === 'vuln' ? '脆弱性' : '雨敏度'}
            <span className="lg-sub">{layer === 'rain' ? '（抗雨 → 敏感）' : '（低 → 高）'}</span>
          </span>
          <span className="lg"><i style={{ background: `rgb(${RAMP[0][1].join(',')})` }} />低</span>
          <span className="lg"><i style={{ background: `rgb(${RAMP[1][1].join(',')})` }} />中</span>
          <span className="lg"><i style={{ background: `rgb(${RAMP[2][1].join(',')})` }} />偏高</span>
          <span className="lg"><i style={{ background: `rgb(${RAMP[3][1].join(',')})` }} />高</span>
          {reach && <span className="lg"><i style={{ border: `2px solid ${C.cyan}`, background: 'transparent' }} />30min 可达</span>}
        </div>
        <div className="lg-line">
          <span className="lg-title">行政区</span>
          {Object.entries(BOROUGH_COLOR).map(([name, color]) => (
            <span className="lg" key={name}>
              <i style={{ background: `rgba(${hexRgb(color)},0.75)`, border: `1px solid ${color}` }} />
              {BORO_CN[name] || name}
            </span>
          ))}
          <span className="lg"><i className="hub-dot" />枢纽金边</span>
          {showLandmarks && <span className="lg">地标符号见地图</span>}
        </div>
        <span className="lg-hint">
          {bare
            ? '线网模式：站点为中性节点 · 可开「地标 · 枢纽」· 再点一次显示数据'
            : reach
              ? '淡出的站点在 30 分钟内不可达 · 点击空白处取消选中'
              : '点击站点看详情 · 滚轮缩放 · 拖动平移 · 双击还原 · ? 快捷键'}
        </span>
      </footer>
    </section>
  )
}
