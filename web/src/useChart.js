import { useEffect, useRef } from 'react'
import * as echarts from 'echarts'

/**
 * 极简 ECharts 封装：init / setOption / resize / dispose，
 * 并把「点击图元」与「点击空白」两类事件以最新回调的形式转发出去
 * （用 ref 保存回调，避免闭包捕获旧 state）。
 */
export function useChart(option, onItemClick, onBlankClick, onHover) {
  const ref = useRef(null)
  const inst = useRef(null)
  const itemHandler = useRef(onItemClick)
  const blankHandler = useRef(onBlankClick)
  const hoverHandler = useRef(onHover)
  itemHandler.current = onItemClick
  blankHandler.current = onBlankClick
  hoverHandler.current = onHover

  useEffect(() => {
    if (!ref.current) return
    if (!inst.current) {
      inst.current = echarts.init(ref.current, null, { renderer: 'canvas' })
      inst.current.on('click', (p) => itemHandler.current && itemHandler.current(p))
      inst.current.getZr().on('click', (e) => {
        // 没有命中任何图元 → 视为点击空白
        if (!e.target && blankHandler.current) blankHandler.current()
      })
      if (onHover) {
        inst.current.getZr().on('mousemove', (e) => {
          if (!hoverHandler.current) return
          const pt = [e.offsetX, e.offsetY]
          const x = inst.current.convertFromPixel({ gridIndex: 0 }, pt)
          const idx = Array.isArray(x) && Number.isFinite(x[0]) ? Math.round(x[0]) : null
          hoverHandler.current(idx)
        })
        inst.current.getZr().on('globalout', () => {
          if (hoverHandler.current) hoverHandler.current(null)
        })
      }
    }
    inst.current.setOption(option, true)
  }, [option])

  useEffect(() => {
    const el = ref.current
    if (!el) return
    const doResize = () => inst.current && inst.current.resize()
    const ro = new ResizeObserver(doResize)
    ro.observe(el)
    window.addEventListener('resize', doResize)
    return () => {
      ro.disconnect()
      window.removeEventListener('resize', doResize)
    }
  }, [])

  return ref
}
