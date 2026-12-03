import React, { useState, useRef, useEffect } from 'react'
import { runAgents, createMemory, ROLES, ROLE_CHIPS } from '../agent/orchestrator.js'
import { C } from '../theme.js'

const ROLE_INTRO = {
  rider:
    '我是通勤分析助手，现在是**乘客视角**：回答会落到「你几点走、从哪走、要不要提前」。\n\n可以问我：早上 8 点哪个站最挤 / 几点出门能避开高峰 / 下雨要不要提前走 / 从这站怎么去法拉盛 / 哪些站雨天反而更空。',
  ops:
    '已切到**运营视角**：我会从运力安排、站外限流、换乘压力这些可执行的口径回答。\n\n可以问我：晚高峰比早高峰高多少 / 雨天客流会掉多少 / 哪几个站最需要限流 / 暴雨天哪几站掉得最多 / 哪些站换乘压力最大。',
  planner:
    '已切到**规划视角**：我会从容量、选址、可达性与分层的角度回答，给的是优先级而不是个人建议。\n\n可以问我：哪类站最脆弱 / 扩容应该优先哪些站 / 30 分钟可达最差的是哪 / 单车接驳最高的站有哪些 / 早高峰的雨效到底有多大。',
  researcher:
    '已切到**研究者视角**：我会先讲口径与证据强度，再给结论，并主动标注不确定性。\n\n可以问我：为什么早高峰的结论会反转 / 口径差到底差在哪 / 降雨效应显著吗 / 构成效应有多大 / 这站的归因链是什么。',
}

export default function AgentPanel({ ctx, onHighlight, selected, inline }) {
  const [msgs, setMsgs] = useState([
    {
      role: 'agent',
      text: ROLE_INTRO.rider,
      trace: null,
    },
  ])
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [showTrace, setShowTrace] = useState(true)
  const [role, setRole] = useState('rider')
  const [evOpen, setEvOpen] = useState({})
  const memRef = useRef(createMemory())
  const runRef = useRef(0)
  const listRef = useRef(null)

  // 切换视角 = 换一段对话：清空上下文与气泡，只保留该角色的开场白
  const switchRole = (id) => {
    if (id === role) return
    runRef.current += 1
    setRole(id)
    memRef.current = createMemory()
    setEvOpen({})
    setBusy(false)
    setInput('')
    setMsgs([{ role: 'agent', text: ROLE_INTRO[id] || ROLE_INTRO.rider, trace: null }])
  }

  useEffect(() => {
    if (listRef.current) listRef.current.scrollTop = listRef.current.scrollHeight
  }, [msgs])

  const ask = (q) => {
    if (!q.trim() || busy) return
    setInput('')
    setMsgs((m) => [...m, { role: 'user', text: q }])
    setBusy(true)
    const run = ++runRef.current
    setTimeout(() => {
      if (run !== runRef.current) return
      try {
        const r = runAgents(q, ctx, { role, memory: memRef.current, selected })
        memRef.current = r.memory || memRef.current
        setMsgs((m) => [
          ...m,
          {
            role: 'agent',
            text: r.answer,
            trace: r.trace,
            reason: r.chartReason,
            alt: r.chartAlt,
            cls: r.classification,
            evidence: r.evidence,
            followups: r.followups,
            intent: r.trace?.[1]?.io?.match(/意图「(\w+)」/)?.[1] || null,
          },
        ])
        if (r.highlight) onHighlight?.(r.highlight)
      } catch (e) {
        setMsgs((m) => [...m, { role: 'agent', text: `分析失败：${e.message}` }])
      } finally {
        setBusy(false)
      }
    }, 30)
  }

  const roles = (
    <div className="agent-roles">
      <span className="arl">视角</span>
      {ROLES.map((r) => (
        <button
          key={r.id}
          className={role === r.id ? 'role-btn on' : 'role-btn'}
          title={r.hint}
          onClick={() => switchRole(r.id)}
        >
          {r.label}
        </button>
      ))}
    </div>
  )

  const inner = (
    <>
      {inline ? (
        <div className="ai-hd">
          <span>把「图」翻译成「今天怎么走」</span>
          <button className="ghost" onClick={() => setShowTrace((v) => !v)}>
            {showTrace ? '隐藏推理链' : '显示推理链'}
          </button>
        </div>
      ) : (
        <header className="panel-hd">
          <div>
            <h2>⑥ 智能体辅助分析</h2>
            <p className="q">四智能体编排：画像 → 选图 → 归因 → 叙述</p>
          </div>
          <button className="ghost" onClick={() => setShowTrace((v) => !v)}>
            {showTrace ? '隐藏推理链' : '显示推理链'}
          </button>
        </header>
      )}

      {roles}

      <div className="agent-list" ref={listRef}>
        {msgs.map((m, i) => (
          <div key={i} className={`msg ${m.role}`}>
            <div className="bubble">
              {m.text.split('\n\n').map((p, k) => (
                <p key={k} dangerouslySetInnerHTML={{ __html: p.replace(/\*\*(.+?)\*\*/g, '<b>$1</b>') }} />
              ))}
              {m.cls && (
                <div className="pill" style={{ borderColor: C.accent }}>
                  分型判定：{m.cls.label} · {m.cls.advice}
                </div>
              )}
              {m.evidence?.length > 0 && (
                <div className="ev-row">
                  <button className="ev-btn" onClick={() => setEvOpen((o) => ({ ...o, [i]: !o[i] }))}>
                    数据依据 {m.evidence.length} 条 {evOpen[i] ? '▾' : '▸'}
                  </button>
                  {evOpen[i] && (
                    <ul className="ev-list">
                      {m.evidence.map((e, k) => (
                        <li key={k}>
                          <code>{e.src}</code>
                          <span className="evf">{e.field}</span>
                          <b>{e.val}</b>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              )}
              {m.followups?.length > 0 && (
                <div className="chips in-bubble">
                  {m.followups.map((f) => (
                    <button key={f} className="chip" onClick={() => ask(f)}>
                      {f}
                    </button>
                  ))}
                </div>
              )}
              {m.reason && showTrace && (
                <div className="reason">
                  <span className="rk">选图理由</span>
                  {m.reason}
                  {m.alt && <div className="alt">对照：{m.alt}</div>}
                </div>
              )}
              {m.trace && showTrace && (
                <ol className="trace">
                  {m.trace.map((t, k) => (
                    <li key={k}>
                      <span className="ts">{t.stage}</span>
                      <span className="tio">{t.io}</span>
                      <span className="tms">{t.ms}ms</span>
                    </li>
                  ))}
                </ol>
              )}
            </div>
          </div>
        ))}
        {busy && (
          <div className="msg agent">
            <div className="bubble typing">
              <i /><i /><i />
            </div>
          </div>
        )}
      </div>

      {msgs.length === 1 && (
        <div className="chips">
          {(ROLE_CHIPS[role] || ROLE_CHIPS.rider).map((c) => (
            <button key={c} className="chip" onClick={() => ask(c)}>
              {c}
            </button>
          ))}
        </div>
      )}

      <form
        className="agent-input"
        onSubmit={(e) => {
          e.preventDefault()
          ask(input)
        }}
      >
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={
            selected
              ? `当前关注：${selected}，继续追问…`
              : memRef.current.lastStation && msgs.length > 1
                ? `上一轮：${memRef.current.lastStation}，可以问「它」…`
                : '输入你的通勤问题…'
          }
        />
        <button type="submit" disabled={busy}>
          分析
        </button>
      </form>
    </>
  )

  return inline ? (
    <section className="agent-inline">{inner}</section>
  ) : (
    <section className="panel p-agent">{inner}</section>
  )
}
