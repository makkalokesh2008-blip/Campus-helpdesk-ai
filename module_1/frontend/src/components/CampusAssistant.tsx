import React, { useCallback, useEffect, useRef, useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import {
  AlertCircle,
  ArrowRight,
  BookOpen,
  Bot,
  Check,
  CheckCircle2,
  Clock,
  Copy,
  History,
  Plus,
  RefreshCw,
  Send,
  ShieldCheck,
  Sparkles,
  Trash2,
  WifiOff,
  X,
} from 'lucide-react'
import { ApiError, module4Api } from '../api/client'
import { useAuth } from '../context/AuthContext'
import { SPRING_SNAPPY } from '../lib/motion'
import type {
  M4ChatMessage,
  M4ChatMode,
  M4SessionSummary,
  M4StatusResponse,
  RuleAwarenessPayload,
} from '../types/api'

interface CampusAssistantProps {
  onUseInReport?: (prefill: { text: string; blockHint?: string | null }) => void
  onOpenPolicyQa?: () => void
}

const MODE_META: Record<
  M4ChatMode,
  { label: string; desc: string; staffOnly?: boolean; placeholder: string }
> = {
  chat: {
    label: 'General Help',
    desc: 'Private questions about hostel life, facilities & campus services.',
    placeholder: 'Ask about hostel rules, mess timings, transport, or campus facilities...',
  },
  rule_feedback: {
    label: 'Rule Check',
    desc: 'Check whether a plan follows hostel & campus guidelines.',
    placeholder: 'Describe a situation to check if it follows campus rules...',
  },
  complaint_check: {
    label: 'Draft Check',
    desc: 'Polish a request before submitting so it reaches the right desk.',
    placeholder: 'Paste your rough complaint to get a clearer draft and desk suggestion...',
  },
  reply_coach: {
    label: 'Reply Coach',
    desc: 'Draft polite, policy-aligned resident responses.',
    staffOnly: true,
    placeholder: 'Paste a resident issue to draft a clear, empathetic update...',
  },
}

const STARTERS: Record<'student' | 'warden' | 'admin', Array<{ mode: M4ChatMode; text: string }>> = {
  student: [
    { mode: 'complaint_check', text: 'Ceiling fan in my room is buzzing loudly and slowing down.' },
    { mode: 'rule_feedback', text: 'I need to return after 10:30 PM from an evening lab session. What should I do?' },
    { mode: 'chat', text: 'How do I request a sick-tray meal delivery from Central Mess?' },
    { mode: 'rule_feedback', text: 'Can I install my own personal Wi-Fi router inside my hostel room?' },
  ],
  warden: [
    { mode: 'reply_coach', text: 'Resident reported a dripping washroom tap and asked when the plumber will arrive.' },
    { mode: 'rule_feedback', text: 'When should a high-urgency hostel issue escalate to Campus Admin?' },
    { mode: 'chat', text: 'Give a short 3-step checklist before closing an electrical complaint.' },
    { mode: 'reply_coach', text: 'Write a calm update letting students know dining counter inspection is underway.' },
  ],
  admin: [
    { mode: 'reply_coach', text: 'Evening campus shuttle skipped the library stop; draft a brief student notice.' },
    { mode: 'rule_feedback', text: 'Summarize late-entry pass rules and quiet hours for a campus reminder.' },
    { mode: 'chat', text: 'List the four response-time priority tiers for campus maintenance.' },
    { mode: 'reply_coach', text: 'Draft a professional escalation note to Estate Maintenance for an overdue water leak.' },
  ],
}

const VERDICT_META: Record<RuleAwarenessPayload['verdict'], { label: string; cls: string }> = {
  compliant: { label: 'Within Guidelines', cls: 'bg-emerald-50 border-emerald-200 text-emerald-800' },
  caution: { label: 'Check Condition', cls: 'bg-amber-50 border-amber-200 text-amber-900' },
  violation: { label: 'Against Policy', cls: 'bg-rose-50 border-rose-200 text-rose-800' },
  needs_circular_check: { label: 'Verify Circular', cls: 'bg-sky-50 border-sky-200 text-sky-900' },
}

function renderSafeMarkdown(raw: unknown): React.ReactNode[] {
  const text = typeof raw === 'string' ? raw : ''
  return text.split('\n').map((line, i) => {
    const trimmed = line.trim()
    if (!trimmed) return <div key={i} className="h-1.5" />
    const isBullet = /^[-*•]\s+/.test(trimmed)
    const content = isBullet ? trimmed.replace(/^[-*•]\s+/, '') : trimmed
    const segments = content.split(/(\*\*[^*]+\*\*|`[^`]+`)/g).map((seg, j) => {
      if (seg.startsWith('**') && seg.endsWith('**')) {
        return (
          <strong key={j} className="font-semibold text-[#0B1F3A]">
            {seg.slice(2, -2)}
          </strong>
        )
      }
      if (seg.startsWith('`') && seg.endsWith('`')) {
        return (
          <code key={j} className="rounded bg-slate-100 px-1 py-0.5 font-mono text-[11px] text-emerald-800">
            {seg.slice(1, -1)}
          </code>
        )
      }
      return <React.Fragment key={j}>{seg}</React.Fragment>
    })
    if (isBullet) {
      return (
        <div key={i} className="flex items-start gap-2 pl-1">
          <span className="mt-2 h-1.5 w-1.5 rounded-full bg-emerald-600 shrink-0" />
          <span>{segments}</span>
        </div>
      )
    }
    return <p key={i}>{segments}</p>
  })
}

export function CampusAssistant({ onUseInReport, onOpenPolicyQa }: CampusAssistantProps) {
  const { session } = useAuth()
  const role = session?.user.role || 'student'
  const isStaff = role === 'warden' || role === 'admin'

  const [status, setStatus] = useState<M4StatusResponse | null>(null)
  const [statusErr, setStatusErr] = useState<string | null>(null)
  const [sessions, setSessions] = useState<M4SessionSummary[]>([])
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null)
  const [historyOpen, setHistoryOpen] = useState(false)
  const [deleteTarget, setDeleteTarget] = useState<string | null>(null)

  const [mode, setMode] = useState<M4ChatMode>('chat')
  const [messages, setMessages] = useState<M4ChatMessage[]>([])
  const [input, setInput] = useState('')
  const [sending, setSending] = useState(false)
  const [elapsedSec, setElapsedSec] = useState(0)
  const [chatErr, setChatErr] = useState<string | null>(null)
  const [copiedIdx, setCopiedIdx] = useState<number | null>(null)
  const endRef = useRef<HTMLDivElement | null>(null)

  const refreshMeta = useCallback(async () => {
    setStatusErr(null)
    const [stR, ssR] = await Promise.allSettled([module4Api.status(), module4Api.listSessions()])
    if (stR.status === 'fulfilled' && stR.value?.data) {
      setStatus(stR.value.data)
    } else {
      setStatusErr('The private assistant is temporarily paused. Please retry in a moment.')
    }
    if (ssR.status === 'fulfilled' && Array.isArray(ssR.value?.data)) {
      setSessions(ssR.value.data)
    } else {
      setSessions([])
    }
  }, [])

  useEffect(() => {
    refreshMeta()
  }, [refreshMeta])

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages.length, sending])

  useEffect(() => {
    if (!sending) {
      setElapsedSec(0)
      return
    }
    const t0 = Date.now()
    const id = window.setInterval(() => {
      setElapsedSec(Number(((Date.now() - t0) / 1000).toFixed(1)))
    }, 100)
    return () => window.clearInterval(id)
  }, [sending])

  const openSession = async (sessionId: string) => {
    setChatErr(null)
    try {
      const env = await module4Api.getSession(sessionId)
      const data = env?.data
      setActiveSessionId(data?.session_id || sessionId)
      setMode(data?.mode || 'chat')
      setMessages(Array.isArray(data?.messages) ? data.messages : [])
      setHistoryOpen(false)
    } catch (err) {
      setChatErr(err instanceof ApiError ? err.message : 'Unable to open that conversation.')
    }
  }

  const confirmDeleteSession = async () => {
    if (!deleteTarget) return
    const target = deleteTarget
    setDeleteTarget(null)
    try {
      await module4Api.deleteSession(target)
      setSessions((prev) => prev.filter((s) => s.session_id !== target))
      if (activeSessionId === target) {
        setActiveSessionId(null)
        setMessages([])
      }
    } catch (err) {
      setChatErr(err instanceof ApiError ? err.message : 'Unable to delete conversation.')
    }
  }

  const handleSend = async (e?: React.FormEvent, preset?: { mode: M4ChatMode; text: string }) => {
    e?.preventDefault()
    const text = (preset?.text ?? input).trim()
    const effMode = preset?.mode ?? mode
    if (!text || sending) return
    if (preset) setMode(preset.mode)
    setInput('')
    setChatErr(null)

    const userMsg: M4ChatMessage = {
      role: 'user',
      content: text,
      mode: effMode,
      timestamp: new Date().toISOString(),
    }
    setMessages((prev) => [...prev, userMsg])
    setSending(true)

    try {
      const env = await module4Api.chat({
        message: text,
        mode: effMode,
        session_id: activeSessionId || undefined,
        history: messages.slice(-6).map((m) => ({ role: m.role, content: String(m.content || '') })),
      })
      const d = env.data
      setActiveSessionId(d.session_id)
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          content: d.reply || '',
          mode: d.mode || effMode,
          timestamp: new Date().toISOString(),
          latency_ms: d.latency_ms,
          suggested_category: d.suggested_category ?? null,
          suggested_block_hint: d.suggested_block_hint ?? null,
          rule_awareness: d.rule_awareness ?? null,
          complaint_hint: d.complaint_hint ?? null,
        },
      ])
      module4Api
        .listSessions()
        .then((s) => {
          if (Array.isArray(s.data)) setSessions(s.data)
        })
        .catch(() => {})
    } catch (err) {
      setChatErr(
        err instanceof ApiError
          ? err.message
          : 'Campus Assistant is temporarily unavailable. Please try again in a moment.',
      )
      setMessages((prev) => prev.slice(0, -1))
      setInput(text)
    } finally {
      setSending(false)
    }
  }

  const copyBubble = (idx: number, content: string) => {
    navigator.clipboard?.writeText(content).catch(() => {})
    setCopiedIdx(idx)
    window.setTimeout(() => setCopiedIdx((p) => (p === idx ? null : p)), 1600)
  }

  const visibleModes = (Object.keys(MODE_META) as M4ChatMode[]).filter(
    (m) => !MODE_META[m].staffOnly || isStaff,
  )

  const todayStr = new Date().toDateString()
  const todaySessions = sessions.filter((s) => s.updated_at && new Date(s.updated_at).toDateString() === todayStr)
  const earlierSessions = sessions.filter((s) => !s.updated_at || new Date(s.updated_at).toDateString() !== todayStr)

  const renderSessionGroup = (label: string, items: M4SessionSummary[]) =>
    items.length > 0 ? (
      <div className="space-y-1">
        <div className="text-[10px] font-bold uppercase tracking-wider text-slate-400 px-2 pt-2">
          {label}
        </div>
        {items.map((s) => (
          <div
            key={s.session_id}
            onClick={() => openSession(s.session_id)}
            className={`group flex items-start justify-between gap-2 rounded-xl px-2.5 py-2 cursor-pointer border transition ${
              activeSessionId === s.session_id
                ? 'bg-emerald-50 border-emerald-200 text-emerald-950'
                : 'bg-[#FAFBFD] border-transparent hover:border-slate-200 text-slate-700'
            }`}
          >
            <div className="min-w-0">
              <div className="text-xs font-semibold truncate">{s.title}</div>
              <div className="text-[10px] text-slate-500 mt-0.5 capitalize">
                {String(s.mode || 'chat').replace(/_/g, ' ')} · {s.message_count} msgs
              </div>
            </div>
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation()
                setDeleteTarget(s.session_id)
              }}
              aria-label="Delete conversation"
              className="opacity-60 group-hover:opacity-100 rounded p-1 text-slate-400 hover:text-rose-600 cursor-pointer shrink-0"
            >
              <Trash2 className="h-3.5 w-3.5" />
            </button>
          </div>
        ))}
      </div>
    ) : null

  return (
    <div className="space-y-4">
      {/* Emerald Header Strip */}
      <div className="rounded-3xl bg-gradient-to-r from-[#064E3B] via-[#047857] to-[#065F46] text-white p-5 sm:p-6 card-shadow flex flex-wrap items-center justify-between gap-4">
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1.5 rounded-full bg-white/15 border border-white/25 px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wider text-emerald-50">
              <ShieldCheck className="h-3.5 w-3.5 text-emerald-200" />
              Private · Works Offline
            </span>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-950/40 border border-emerald-300/25 px-2.5 py-0.5 text-[10px] font-medium text-emerald-100">
              <span
                className={`h-2 w-2 rounded-full ${
                  status?.ollama_reachable ? 'bg-emerald-300 animate-pulse' : 'bg-amber-300'
                }`}
              />
              {status?.ollama_reachable ? 'Ready' : 'Standby'}
              {status?.latency_ms != null ? ` · ${status.latency_ms} ms` : ''}
            </span>
          </div>
          <h1 className="font-display text-3xl sm:text-4xl font-normal tracking-tight">
            Campus Assistant
          </h1>
          <p className="text-xs text-emerald-50/90 max-w-xl">
            Ask privately about hostel living, mess rules, request wording, or resident updates.
            Nothing leaves campus.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setHistoryOpen(true)}
            className="lg:hidden inline-flex items-center gap-1.5 rounded-xl bg-white/15 hover:bg-white/25 border border-white/20 px-3 py-2 text-xs font-semibold text-white cursor-pointer"
          >
            <History className="h-3.5 w-3.5" />
            History
          </button>
          {onOpenPolicyQa && (
            <button
              type="button"
              onClick={onOpenPolicyQa}
              className="inline-flex items-center gap-1.5 rounded-xl bg-white/15 hover:bg-white/25 border border-white/20 px-3 py-2 text-xs font-semibold text-white cursor-pointer"
            >
              <BookOpen className="h-3.5 w-3.5" />
              Official Citations → Policy Q&amp;A
            </button>
          )}
          <button
            type="button"
            onClick={() => {
              setActiveSessionId(null)
              setMessages([])
              setChatErr(null)
            }}
            className="rounded-xl bg-white/15 hover:bg-white/25 border border-white/20 px-3 py-2 text-xs font-semibold text-white cursor-pointer"
          >
            Clear Chat
          </button>
          <button
            type="button"
            onClick={refreshMeta}
            className="rounded-xl bg-white/15 hover:bg-white/25 border border-white/20 p-2 text-white cursor-pointer"
            aria-label="Refresh status"
          >
            <RefreshCw className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      {statusErr && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900">
          <span className="inline-flex items-center gap-2">
            <WifiOff className="h-4 w-4 text-amber-600 shrink-0" />
            {statusErr}
          </span>
          <button
            type="button"
            onClick={refreshMeta}
            className="rounded-lg bg-white border border-amber-300 px-3 py-1 font-semibold text-amber-900 cursor-pointer"
          >
            Retry
          </button>
        </div>
      )}

      <div className="grid gap-4 lg:grid-cols-12">
        {/* Desktop History Rail */}
        <aside className="hidden lg:flex lg:col-span-3 rounded-2xl bg-white border border-[#E6EAF0] card-shadow p-3.5 flex-col max-h-[650px]">
          <button
            type="button"
            onClick={() => {
              setActiveSessionId(null)
              setMessages([])
              setChatErr(null)
            }}
            className="w-full min-h-[42px] inline-flex items-center justify-center gap-2 rounded-xl bg-[#059669] hover:bg-emerald-700 text-white text-xs font-semibold cursor-pointer transition"
          >
            <Plus className="h-4 w-4" />
            New Chat
          </button>

          <div className="mt-2 flex-1 overflow-y-auto space-y-2 pr-0.5">
            {sessions.length === 0 ? (
              <p className="text-[11px] text-slate-400 px-2 py-8 text-center leading-relaxed">
                Your saved chats appear here and stay strictly private to your account.
              </p>
            ) : (
              <>
                {renderSessionGroup('Today', todaySessions)}
                {renderSessionGroup('Earlier', earlierSessions)}
              </>
            )}
          </div>
        </aside>

        {/* Main Chat Surface */}
        <section className="lg:col-span-9 rounded-2xl bg-white border border-[#E6EAF0] card-shadow flex flex-col min-h-[520px] max-h-[650px] overflow-hidden">
          {/* Sliding Mode Pills */}
          <div className="p-3 border-b border-slate-100 bg-[#F8FBFA] flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap gap-1.5">
              {visibleModes.map((m) => {
                const active = mode === m
                return (
                  <button
                    key={m}
                    type="button"
                    onClick={() => setMode(m)}
                    className={`relative rounded-xl px-3 py-1.5 text-xs font-semibold transition-colors cursor-pointer ${
                      active ? 'text-white' : 'bg-white border border-slate-200 text-slate-600 hover:text-emerald-800'
                    }`}
                  >
                    {active && (
                      <motion.span
                        layoutId="assistantModePill"
                        transition={SPRING_SNAPPY}
                        className="absolute inset-0 rounded-xl bg-[#059669]"
                      />
                    )}
                    <span className="relative z-10">{MODE_META[m].label}</span>
                  </button>
                )
              })}
            </div>
            <span className="hidden md:inline text-[11px] text-slate-500">{MODE_META[mode].desc}</span>
          </div>

          {/* Messages */}
          <div className="flex-1 overflow-y-auto p-4 sm:p-5 space-y-4">
            {messages.length === 0 && (
              <div className="py-6 space-y-5 max-w-2xl mx-auto">
                <div className="text-center space-y-1.5">
                  <div className="mx-auto h-11 w-11 rounded-2xl bg-emerald-50 border border-emerald-200 flex items-center justify-center text-[#059669]">
                    <Bot className="h-6 w-6" />
                  </div>
                  <h2 className="text-base font-bold text-[#0B1F3A]">How can I help on campus today?</h2>
                  <p className="text-xs text-slate-500">
                    Choose a quick prompt below or type your campus question.
                  </p>
                </div>

                <div className="grid gap-2.5 sm:grid-cols-2">
                  {STARTERS[role].map((sp) => (
                    <button
                      key={sp.text}
                      type="button"
                      onClick={() => handleSend(undefined, sp)}
                      className="text-left rounded-2xl border border-[#E6EAF0] bg-[#FAFBFD] p-3.5 hover:border-emerald-400 hover:bg-emerald-50/40 transition cursor-pointer"
                    >
                      <div className="text-[10px] font-bold uppercase tracking-wider text-emerald-700 mb-1">
                        {MODE_META[sp.mode].label}
                      </div>
                      <p className="text-xs text-slate-700 leading-snug">{sp.text}</p>
                    </button>
                  ))}
                </div>
              </div>
            )}

            {messages.map((msg, idx) => (
              <motion.div
                key={idx}
                initial={{ opacity: 0, y: 6 }}
                animate={{ opacity: 1, y: 0 }}
                className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
              >
                <div
                  className={`max-w-[88%] rounded-2xl px-4 py-3 text-[13px] leading-relaxed ${
                    msg.role === 'user'
                      ? 'bg-[#0B1F3A] text-white'
                      : 'bg-[#F4FAF7] border border-emerald-200/80 text-slate-800'
                  }`}
                >
                  {msg.role === 'assistant' ? (
                    <div className="space-y-2.5">
                      <div className="flex flex-wrap items-center justify-between gap-3 text-[10px] font-semibold text-emerald-800 border-b border-emerald-200/70 pb-1.5">
                        <span className="inline-flex items-center gap-1">
                          <Sparkles className="h-3 w-3" />
                          Campus Assistant · Private
                        </span>
                        <div className="flex items-center gap-2 text-slate-500">
                          {msg.latency_ms != null && (
                            <span className="font-mono inline-flex items-center gap-1">
                              <Clock className="h-2.5 w-2.5" />
                              {(msg.latency_ms / 1000).toFixed(1)}s
                            </span>
                          )}
                          <button
                            type="button"
                            onClick={() => copyBubble(idx, msg.content)}
                            className="inline-flex items-center gap-1 hover:text-[#0B1F3A] cursor-pointer"
                          >
                            {copiedIdx === idx ? (
                              <>
                                <Check className="h-3 w-3 text-emerald-600" /> Copied
                              </>
                            ) : (
                              <>
                                <Copy className="h-3 w-3" /> Copy
                              </>
                            )}
                          </button>
                        </div>
                      </div>

                      <div className="space-y-1">{renderSafeMarkdown(msg.content)}</div>

                      {/* Structured Rule Check Verdict Card */}
                      {msg.rule_awareness && VERDICT_META[msg.rule_awareness.verdict] && (
                        <div className={`rounded-xl border p-3 text-xs space-y-1.5 ${VERDICT_META[msg.rule_awareness.verdict].cls}`}>
                          <div className="font-bold flex items-center gap-1.5">
                            <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />
                            Rule Check: {VERDICT_META[msg.rule_awareness.verdict].label}
                          </div>
                          {Array.isArray(msg.rule_awareness.key_points) && msg.rule_awareness.key_points.length > 0 && (
                            <ul className="space-y-1 pl-4 list-disc text-[11px]">
                              {msg.rule_awareness.key_points.map((pt, pi) => (
                                <li key={pi}>{pt}</li>
                              ))}
                            </ul>
                          )}
                          <div className="text-[11px] font-medium pt-0.5">
                            Next step: {msg.rule_awareness.next_step}
                          </div>
                        </div>
                      )}

                      {/* Structured Draft Check Hints + One-Click Prefill */}
                      {(msg.suggested_category || msg.suggested_block_hint) && (
                        <div className="flex flex-wrap items-center gap-1.5 pt-0.5">
                          {msg.suggested_category && (
                            <span className="rounded-full bg-white border border-emerald-200 px-2.5 py-0.5 text-[10px] font-semibold text-emerald-800 capitalize">
                              Topic: {String(msg.suggested_category).replace(/_/g, ' ')}
                            </span>
                          )}
                          {msg.suggested_block_hint && (
                            <span className="rounded-full bg-white border border-blue-200 px-2.5 py-0.5 text-[10px] font-semibold text-[#0B1F3A]">
                              Desk: {msg.suggested_block_hint}
                            </span>
                          )}
                        </div>
                      )}

                      {role === 'student' && msg.mode === 'complaint_check' && onUseInReport && idx > 0 && (
                        <button
                          type="button"
                          onClick={() =>
                            onUseInReport({
                              text: msg.complaint_hint?.improved_draft || messages[idx - 1]?.content || '',
                              blockHint: msg.suggested_block_hint,
                            })
                          }
                          className="inline-flex items-center gap-1.5 rounded-xl bg-[#D9532F] hover:bg-[#BE4423] px-3.5 py-1.5 text-[11px] font-semibold text-white cursor-pointer"
                        >
                          Use in Report a Problem
                          <ArrowRight className="h-3 w-3" />
                        </button>
                      )}
                    </div>
                  ) : (
                    <div className="whitespace-pre-wrap">{msg.content}</div>
                  )}
                </div>
              </motion.div>
            ))}

            {sending && (
              <div className="flex justify-start">
                <div className="rounded-2xl bg-[#F4FAF7] border border-emerald-200 px-4 py-3 text-xs text-emerald-800 flex items-center gap-2.5">
                  <span className="flex gap-1">
                    <span className="h-1.5 w-1.5 rounded-full bg-emerald-600 animate-bounce" />
                    <span className="h-1.5 w-1.5 rounded-full bg-emerald-600 animate-bounce" style={{ animationDelay: '0.15s' }} />
                    <span className="h-1.5 w-1.5 rounded-full bg-emerald-600 animate-bounce" style={{ animationDelay: '0.3s' }} />
                  </span>
                  <span>Thinking privately… {elapsedSec.toFixed(1)}s</span>
                </div>
              </div>
            )}
            <div ref={endRef} />
          </div>

          {chatErr && (
            <div className="mx-4 mb-2 flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
              <AlertCircle className="h-4 w-4 shrink-0 mt-0.5 text-rose-600" />
              <span>{chatErr}</span>
            </div>
          )}

          {/* Input Bar */}
          <div className="border-t border-slate-100 bg-[#FAFBFD] p-3.5 space-y-2">
            <form onSubmit={(e) => handleSend(e)} className="flex items-end gap-2">
              <textarea
                rows={2}
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault()
                    handleSend()
                  }
                }}
                placeholder={MODE_META[mode].placeholder}
                className="flex-1 resize-none rounded-xl border border-[#DCE2EC] bg-white px-3.5 py-2.5 text-xs sm:text-sm text-[#0B1F3A] focus:border-[#059669]"
              />
              <button
                type="submit"
                disabled={sending || !input.trim()}
                className="min-h-[44px] inline-flex items-center gap-1.5 rounded-xl bg-[#059669] hover:bg-emerald-700 px-4 py-2.5 text-xs font-semibold text-white disabled:opacity-50 cursor-pointer shrink-0"
              >
                <Send className="h-3.5 w-3.5" />
                Send
              </button>
            </form>
            <div className="flex flex-wrap items-center justify-between gap-2 text-[10px] text-slate-500">
              <span>Press Enter to send · Shift+Enter for a new line</span>
              {onOpenPolicyQa && (
                <button
                  type="button"
                  onClick={onOpenPolicyQa}
                  className="text-[#1D4ED8] hover:underline cursor-pointer"
                >
                  Need exact circular dates? Open Policy Q&amp;A →
                </button>
              )}
            </div>
          </div>
        </section>
      </div>

      {/* Mobile History Slide-Over */}
      <AnimatePresence>
        {historyOpen && (
          <div className="fixed inset-0 z-50 lg:hidden flex">
            <motion.div
              initial={{ x: -280 }}
              animate={{ x: 0 }}
              exit={{ x: -280 }}
              transition={SPRING_SNAPPY}
              className="w-72 max-w-[82vw] bg-white h-full p-4 shadow-2xl flex flex-col"
            >
              <div className="flex items-center justify-between pb-3 border-b border-slate-100">
                <span className="text-sm font-bold text-[#0B1F3A]">Saved Chats</span>
                <button type="button" onClick={() => setHistoryOpen(false)} className="p-1 text-slate-400">
                  <X className="h-4 w-4" />
                </button>
              </div>
              <button
                type="button"
                onClick={() => {
                  setActiveSessionId(null)
                  setMessages([])
                  setHistoryOpen(false)
                }}
                className="mt-3 w-full min-h-[40px] inline-flex items-center justify-center gap-2 rounded-xl bg-[#059669] text-white text-xs font-semibold"
              >
                <Plus className="h-4 w-4" /> New Chat
              </button>
              <div className="mt-3 flex-1 overflow-y-auto space-y-2">
                {renderSessionGroup('Today', todaySessions)}
                {renderSessionGroup('Earlier', earlierSessions)}
              </div>
            </motion.div>
            <div className="flex-1 bg-[#071529]/45" onClick={() => setHistoryOpen(false)} />
          </div>
        )}
      </AnimatePresence>

      {/* Delete Confirmation Modal */}
      <AnimatePresence>
        {deleteTarget && (
          <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#071529]/45 backdrop-blur-xs p-4">
            <motion.div
              initial={{ scale: 0.95, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              exit={{ scale: 0.95, opacity: 0 }}
              className="w-full max-w-sm rounded-2xl bg-white border border-[#E6EAF0] p-5 space-y-4 shadow-2xl"
            >
              <h3 className="text-sm font-bold text-[#0B1F3A]">Delete this conversation?</h3>
              <p className="text-xs text-slate-600">This removes the saved chat from your history permanently.</p>
              <div className="flex justify-end gap-2">
                <button
                  type="button"
                  onClick={() => setDeleteTarget(null)}
                  className="rounded-xl border border-[#E6EAF0] px-3.5 py-2 text-xs font-semibold text-slate-700 cursor-pointer"
                >
                  Cancel
                </button>
                <button
                  type="button"
                  onClick={confirmDeleteSession}
                  className="rounded-xl bg-rose-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-rose-700 cursor-pointer"
                >
                  Delete
                </button>
              </div>
            </motion.div>
          </div>
        )}
      </AnimatePresence>
    </div>
  )
}
