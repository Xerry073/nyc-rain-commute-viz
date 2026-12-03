/**
 * 浏览器端限时可达计算（与后端 pipeline/features.py 的算法一致）。
 *
 * 为什么放在前端算：
 * 424 个站点两两可达关系是一张稠密矩阵，预存要几十万条记录；
 * 而 GTFS 图只有 1,938 条站间边 + 148 条换乘边（176 KB），
 * 在浏览器里跑一次带线路状态的 Dijkstra 不到 5 ms，交互能做到零延迟。
 */

/** 由 gtfs_graph.json 构建邻接表。边权为分钟。 */
export function buildGraph(g) {
  const adj = new Map()
  const push = (a, b, minutes, route) => {
    let arr = adj.get(a)
    if (!arr) adj.set(a, (arr = []))
    arr.push({ to: b, w: minutes, route })
  }
  for (const e of g.edges || []) {
    push(e.a, e.b, e.minutes, e.route)
    push(e.b, e.a, e.minutes, e.route)
  }
  for (const t of g.transfers || []) {
    push(t.a, t.b, t.minutes, 'WALK')
    push(t.b, t.a, t.minutes, 'WALK')
  }
  return adj
}

/**
 * 限时可达站点集合。
 * 状态 = (站点, 当前线路)，换线时加算换乘惩罚——这与真实换乘体验一致。
 * @returns {{ set: Set<string>, dist: Map<string, number> }}
 */
export function reachable(adj, start, budget = 30, penalty = 3) {
  const best = new Map([[`${start}|`, 0]])
  const dist = new Map([[start, 0]])
  // 极简二叉堆
  const heap = [[0, start, '']]
  const push = (item) => {
    heap.push(item)
    let i = heap.length - 1
    while (i > 0) {
      const p = (i - 1) >> 1
      if (heap[p][0] <= heap[i][0]) break
      ;[heap[p], heap[i]] = [heap[i], heap[p]]
      i = p
    }
  }
  const pop = () => {
    const top = heap[0]
    const last = heap.pop()
    if (heap.length && last) {
      heap[0] = last
      let i = 0
      for (;;) {
        const l = i * 2 + 1
        const r = l + 1
        let m = i
        if (l < heap.length && heap[l][0] < heap[m][0]) m = l
        if (r < heap.length && heap[r][0] < heap[m][0]) m = r
        if (m === i) break
        ;[heap[m], heap[i]] = [heap[i], heap[m]]
        i = m
      }
    }
    return top
  }

  const set = new Set([start])
  while (heap.length) {
    const [t, node, line] = pop()
    const key = `${node}|${line}`
    if (t > (best.get(key) ?? Infinity)) continue
    for (const e of adj.get(node) || []) {
      const transfer = line && e.route !== line && e.route !== 'WALK' && line !== 'WALK' ? penalty : 0
      const nt = t + e.w + transfer
      if (nt > budget) continue
      const k2 = `${e.to}|${e.route}`
      if (nt < (best.get(k2) ?? Infinity)) {
        best.set(k2, nt)
        const cur = dist.get(e.to)
        if (cur === undefined || nt < cur) dist.set(e.to, nt)
        set.add(e.to)
        push([nt, e.to, e.route])
      }
    }
  }
  return { set, dist }
}

/** 站点名去掉括号里的线路列表，便于小字号标签显示。 */
export function shortName(name) {
  if (!name) return ''
  return name.split(' (')[0].trim()
}
