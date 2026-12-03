/**
 * 基于 lines.json 的分支站序建图：同一条分支上相邻两站可乘车，
 * 换到另一条分支 +3 分钟。比 gtfs_graph 的边更可靠（后者是「最长班次」派生）。
 */
const SPEED_KM_PER_MIN = 0.55 // 含停站的地铁平均速度，约 33 km/h

function haversine(a, b) {
  const R = 6371
  const dLat = ((b.lat - a.lat) * Math.PI) / 180
  const dLon = ((b.lon - a.lon) * Math.PI) / 180
  const la1 = (a.lat * Math.PI) / 180
  const la2 = (b.lat * Math.PI) / 180
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(la1) * Math.cos(la2) * Math.sin(dLon / 2) ** 2
  return 2 * R * Math.asin(Math.min(1, Math.sqrt(h)))
}

export function buildRouter(stations, lines) {
  // GTFS id 有 75 个重号（相邻复合站共用），先按 id 找候选，再用坐标挑最近的那个；
  // 没有 id 的用 300 m 内最近站兜底。
  const idToStations = new Map()
  for (const s of stations) {
    for (const id of (s.gtfs_ids?.length ? s.gtfs_ids : [s.gtfs_id]).filter(Boolean)) {
      if (!idToStations.has(id)) idToStations.set(id, [])
      idToStations.get(id).push(s)
    }
  }
  const dist2 = (s, p) => Math.hypot((s.lon - p.lon) * 0.757, s.lat - p.lat)
  const owner = (p) => {
    const cands = idToStations.get(p.id)
    if (cands?.length) {
      return cands.reduce((a, b) => (dist2(a, p) <= dist2(b, p) ? a : b)).name
    }
    let best = null
    let bestD = Infinity
    for (const s of stations) {
      const d = dist2(s, p)
      if (d < bestD) { bestD = d; best = s.name }
    }
    return bestD < 0.003 ? best : null // ≈330 m
  }

  const branches = []
  for (const ln of lines || []) {
    for (const br of ln.branches || []) {
      const seq = []
      for (const p of br) {
        const name = owner(p)
        if (!name) continue
        if (seq.length && seq[seq.length - 1].name === name) continue
        seq.push({ name, lon: p.lon, lat: p.lat })
      }
      if (seq.length > 1) branches.push({ route: ln.id, seq })
    }
  }

  const allNames = [...new Set(stations.map((s) => s.name))]
  const baseOf = (n) => n.split(' (')[0].trim().toLowerCase()

  const ALIASES = [
    [/world trade center|wtc|世贸/, 'WTC (E)'],
    [/times square|时代广场/, 'Times Sq-42 St'],
    [/grand central|中央车站/, 'Grand Central-42 St'],
    [/flushing|法拉盛/, 'Flushing-Main St'],
    [/coney island|康尼岛/, 'Coney Island-Stillwell Av'],
    [/penn station|宾州/, '34 St-Penn Station'],
    [/harold square|先驱广场/, '34 St-Herald Sq'],
  ]

  function resolve(q) {
    if (!q) return null
    const raw = String(q).trim()
    const norm = raw.toLowerCase()
    if (allNames.includes(raw)) return raw
    for (const [re, hint] of ALIASES) {
      if (!re.test(norm)) continue
      const hit = allNames.find((n) => n.includes(hint))
      if (hit) return hit
    }
    const exact = allNames.find((n) => n.toLowerCase() === norm)
    if (exact) return exact
    const byBase = allNames.filter((n) => baseOf(n) === norm)
    if (byBase.length) return byBase[0]
    const prefix = allNames.filter((n) => n.toLowerCase().startsWith(norm))
    if (prefix.length) return prefix.sort((a, b) => a.length - b.length)[0]
    const incl = allNames.filter((n) => n.toLowerCase().includes(norm))
    return incl.length ? incl.sort((a, b) => a.length - b.length)[0] : null
  }

  // state = `${branchIndex}|${stationName}`
  const stateEdges = new Map() // key -> [{key, minutes}]
  const addState = (k) => { if (!stateEdges.has(k)) stateEdges.set(k, []) }
  const link = (a, b, minutes) => { addState(a); addState(b); stateEdges.get(a).push({ key: b, minutes }) }

  branches.forEach((br, bi) => {
    const keys = br.seq.map((s) => `${bi}|${s.name}`)
    for (let i = 0; i < br.seq.length - 1; i += 1) {
      const km = haversine(br.seq[i], br.seq[i + 1])
      const minutes = Math.max(0.8, km / SPEED_KM_PER_MIN)
      link(keys[i], keys[i + 1], minutes)
      link(keys[i + 1], keys[i], minutes)
    }
  })

  // 同站换乘：不同分支之间 +3 分钟
  const byStation = new Map()
  branches.forEach((br, bi) => {
    for (const s of br.seq) {
      if (!byStation.has(s.name)) byStation.set(s.name, [])
      const list = byStation.get(s.name)
      if (!list.includes(bi)) list.push(bi)
    }
  })
  for (const [name, list] of byStation) {
    for (const a of list) {
      for (const b of list) {
        if (a === b) continue
        link(`${a}|${name}`, `${b}|${name}`, 3)
      }
    }
  }

  function search(fromRaw, toRaw) {
    const from = resolve(fromRaw)
    const to = resolve(toRaw)
    if (!from || !to) return null
    if (from === to) return { minutes: 0, transfers: 0, legs: [], names: [from] }
    const starts = byStation.get(from) || []
    if (!starts.length) return null

    const dist = new Map()
    const prev = new Map()
    const done = new Set()
    const queue = []
    for (const bi of starts) {
      const key = `${bi}|${from}`
      dist.set(key, 0)
      queue.push(key)
    }

    while (queue.length) {
      // 小图，线性取最小即可
      let idx = 0
      for (let i = 1; i < queue.length; i += 1) if (dist.get(queue[i]) < dist.get(queue[idx])) idx = i
      const cur = queue.splice(idx, 1)[0]
      if (done.has(cur)) continue
      done.add(cur)
      for (const e of stateEdges.get(cur) || []) {
        const nd = dist.get(cur) + e.minutes
        if (nd < (dist.get(e.key) ?? Infinity)) {
          dist.set(e.key, nd)
          prev.set(e.key, cur)
          queue.push(e.key)
        }
      }
    }

    let bestKey = null
    let best = Infinity
    for (const bi of byStation.get(to) || []) {
      const key = `${bi}|${to}`
      const d = dist.get(key)
      if (d != null && d < best) { best = d; bestKey = key }
    }
    if (bestKey == null) return null

    const chain = [bestKey]
    let cur = bestKey
    while (prev.has(cur)) { cur = prev.get(cur); chain.push(cur) }
    chain.reverse()

    // 把状态链折算成乘车段：同一条分支上的连续边合并，跨分支记一次换乘
    const legs = []
    let transfers = 0
    for (let i = 0; i < chain.length - 1; i += 1) {
      const [b1, s1] = chain[i].split('|')
      const [b2, s2] = chain[i + 1].split('|')
      if (b1 !== b2) { transfers += 1; continue }
      const route = branches[Number(b1)].route
      const edge = (stateEdges.get(chain[i]) || []).find((e) => e.key === chain[i + 1])
      const minutes = edge ? edge.minutes : 0
      const last = legs[legs.length - 1]
      if (last && last.route === route) { last.to = s2; last.minutes += minutes }
      else legs.push({ route, from: s1, to: s2, minutes })
    }

    const names = [from]
    for (const leg of legs) names.push(leg.to)
    return { minutes: Math.round(best * 10) / 10, transfers, legs, names }
  }

  return { search, resolve, branches: branches.length }
}
