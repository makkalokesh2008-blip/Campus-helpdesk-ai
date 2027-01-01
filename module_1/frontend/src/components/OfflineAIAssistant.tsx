import React, { useCallback, useEffect, useRef, useState } from 'react'
import {
  Bot,
  Send,
  ShieldCheck,
  RefreshCw,
  Trash2,
  Plus,
  BookOpen,
  AlertCircle,
  CheckCircle2,
  Sparkles,
  FileText,
  FlaskConical,
  MessageSquare,
  ArrowRight,
  Clock,
  WifiOff,
} from 'lucide-react'
import { ApiError, module4Api } from '../api/client'
import { useAuth } from '../context/AuthContext'
import type {
  M4ChatMessage,
  M4ChatMode,
  M4EvalReport,
  M4RouteResponse,
  M4SessionSummary,
  M4StatusResponse,
} from '../types/api'

interface OfflineAIAssistantProps {
  onUseInReport?: (prefill: { text: string; blockHint?: string | null }) => void
  onOpenAskRag?: () => void
}

const MODE_META: Record<
  M4ChatMode,
  { label: string; desc: string; staffOnly?: boolean; placeholder: string }
> = {
  chat: {
    label: 'General Chat',
    desc: 'Offline Q&A on hostel life, helpdesk process & etiquette.',
    placeholder: 'Ask anything offline (runs strictly on local Ollama qwen2.5:1.5b)...',
  },
  rule_feedback: {
    label: 'Rule-Awareness',
    desc: 'Test your understanding of hostel & mess rules and get coaching.',
    placeholder: 'e.g., Is it okay to share my biometric ID or report a Hostel-A issue from Hostel-B?',
  },
  complaint_check: {
    label: 'Check My Complaint',
    desc: 'Draft & polish a complaint before filing so it routes cleanly.',
    placeholder: 'Paste your rough complaint to check category, tone & block scope...',
  },
  reply_coach: {
    label: 'Reply Coach',
    desc: 'Staff-only polite SLA reply drafting for wardens & admin.',
    staffOnly: true,
    placeholder: 'Paste a resident complaint to draft a polite, policy-aligned staff reply...',
  },
}

const STARTER_PROMPTS: Record<'student' | 'warden' | 'admin', Array<{ mode: M4ChatMode; text: string }>> = {
  student: [
    { mode: 'complaint_check', text: 'Ceiling fan in my room is making a buzzing noise and sparks slightly.' },
    { mode: 'rule_feedback', text: 'Can I submit a hostel room ticket for my friend living in another hostel block?' },
    { mode: 'chat', text: 'How should I decide between Central Mess and Campus Common when reporting an issue?' },
  ],
  warden: [
    { mode: 'reply_coach', text: 'Student reported bathroom tap leak in Room 214 yesterday and asks for an ETA.' },
    { mode: 'rule_feedback', text: 'When should a warden escalate a complaint to Admin Campus Desk?' },
    { mode: 'chat', text: 'Give a 3-point checklist for verifying electrical safety issues before closing a ticket.' },
  ],
  admin: [
    { mode: 'reply_coach', text: 'Shuttle bus #4 skipped Library stop during evening peak hours; draft an official update.' },
    { mode: 'rule_feedback', text: 'Explain how our strict 3-role RBAC prevents cross-hostel unauthorized routing.' },
    { mode: 'chat', text: 'Compare offline local Ollama qwen2.5:1.5b vs cloud RAG for campus helpdesk governance.' },
  ],
}

function renderSafeMarkdown(text: string): React.ReactNode[] {
  const lines = text.split('\n')
  return lines.map((line, i) => {
    const trimmed = line.trim()
    if (!trimmed) return <div key={i} className="h-2" />
    const isBullet = /^[-*•]\s+/.test(trimmed)
    const content = isBullet ? trimmed.replace(/^[-*•]\s+/, '') : trimmed
    const parts = content.split(/(\*\*[^*]+\*\*|`[^`]+`)/g).map((seg, j) => {
      if (seg.startsWith('**') && seg.endsWith('**')) {
        return (
          <strong key={j} className="font-semibold text-slate-900">
            {seg.slice(2, -2)}
          </strong>
        )
      }
      if (seg.startsWith('`') && seg.endsWith('`')) {
        return (
          <code
            key={j}
            className="rounded bg-slate-100 px-1 py-0.5 font-mono text-[11px] text-emerald-800"
          >
            {seg.slice(1, -1)}
          </code>
        )
      }
      return <React.Fragment key={j}>{seg}</React.Fragment>
    })
    if (isBullet) {
      return (
        <div key={i} className="flex items-start gap-2 pl-1">
          <span className="mt-1.5 h-1.5 w-1.5 rounded-full bg-emerald-600 shrink-0" />
          <span>{parts}</span>
        </div>
      )
    }
    return <p key={i}>{parts}</p>
  })
}

export function OfflineAIAssistant({ onUseInReport, onOpenAskRag }: OfflineAIAssistantProps) {
  const { session } = useAuth()
  const role = session?.user.role || 'student'
  const isStaff = role === 'warden' || role === 'admin'
  const isAdmin = role === 'admin'

  const [tab, setTab] = useState<'assistant' | 'lab'>('assistant')
  const [status, setStatus] = useState<M4StatusResponse | null>(null)
  const [statusError, setStatusError] = useState<string | null>(null)

  const [mode, setMode] = useState<M4ChatMode>('chat')
  const [sessions, setSessions] = useState<M4SessionSummary[]>([])
  const [activeSessionId, setActiveSessionId] = useState<string | null>(null)
  const [messages, setMessages] = useState<M4ChatMessage[]>([])
  const [input, setInput] = useState('')
  const [sending, setSending] = useState(false)
  const [chatError, setChatError] = useState<string | null>(null)

  // Admin Routing Lab & Evaluation state
  const [labText, setLabText] = useState('RO water purifier not working on Hostel-B Wing 2 pantry.')
  const [labBusy, setLabBusy] = useState(false)
  const [labRouteRes, setLabRouteRes] = useState<M4RouteResponse | null>(null)
  const [compareData, setCompareData] = useState<M4EvalReport | null>(null)
  const [modelCardText, setModelCardText] = useState<string | null>(null)
  const [chartUrls, setChartUrls] = useState<Record<string, string>>({})
  const endRef = useRef<HTMLDivElement | null>(null)

  const loadStatusAndSessions = useCallback(async () => {
    setStatusError(null)
    const [stR, ssR] = await Promise.allSettled([module4Api.status(), module4Api.listSessions()])
    if (stR.status === 'fulfilled') setStatus(stR.value.data)
    else setStatusError('Module 4 service (:8004) unreachable.')
    if (ssR.status === 'fulfilled') setSessions(ssR.value.data)
  }, [])

  useEffect(() => {
    loadStatusAndSessions()
  }, [loadStatusAndSessions])

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, sending])

  useEffect(() => {
    if (!isAdmin || tab !== 'lab') return
    let mounted = true
    const created: string[] = []
    module4Api
      .compareDataset()
      .then((env) => {
        if (mounted) setCompareData(env.data)
      })
      .catch(() => {})
    module4Api
      .modelCard()
      .then((env) => {
        if (mounted) setModelCardText(env.data.markdown || env.data.content || '')
      })
      .catch(() => {})
    const names = [
      'accuracy_comparison.png',
      'per_category_accuracy.png',
      'latency_comparison.png',
    ]
    Promise.all(
      names.map(async (n) => {
        const url = await module4Api.fetchArtifactBlobUrl(n)
        if (url) created.push(url)
        return [n, url] as const
      }),
    ).then((pairs) => {
      if (!mounted) return
      const map: Record<string, string> = {}
      pairs.forEach(([k, v]) => {
        if (v) map[k] = v
      })
      setChartUrls(map)
    })
    return () => {
      mounted = false
      created.forEach((u) => URL.revokeObjectURL(u))
    }
  }, [isAdmin, tab])

  const openSession = async (sessionId: string) => {
    setChatError(null)
    try {
      const env = await module4Api.getSession(sessionId)
      setActiveSessionId(env.data.session_id)
      setMode(env.data.mode)
      setMessages(env.data.messages || [])
    } catch (err) {
      setChatError(err instanceof ApiError ? err.message : 'Unable to load conversation.')
    }
  }

  const removeSession = async (sessionId: string, e: React.MouseEvent) => {
    e.stopPropagation()
    try {
      await module4Api.deleteSession(sessionId)
      setSessions((prev) => prev.filter((s) => s.session_id !== sessionId))
      if (activeSessionId === sessionId) {
        setActiveSessionId(null)
        setMessages([])
      }
    } catch (err) {
      setChatError(err instanceof ApiError ? err.message : 'Unable to delete session.')
    }
  }

  const startNewChat = () => {
    setActiveSessionId(null)
    setMessages([])
    setChatError(null)
  }

  const sendMessage = async (e?: React.FormEvent, preset?: { mode: M4ChatMode; text: string }) => {
    e?.preventDefault()
    const text = (preset?.text ?? input).trim()
    const effectiveMode = preset?.mode ?? mode
    if (!text || sending) return
    if (preset) setMode(preset.mode)
    setInput('')
    setChatError(null)

    const userMsg: M4ChatMessage = {
      role: 'user',
      content: text,
      mode: effectiveMode,
      timestamp: new Date().toISOString(),
    }
    const nextHistory = [...messages, userMsg]
    setMessages(nextHistory)
    setSending(true)

    try {
      const env = await module4Api.chat({
        message: text,
        mode: effectiveMode,
        session_id: activeSessionId || undefined,
        history: messages.slice(-6).map((m) => ({ role: m.role, content: m.content })),
      })
      setActiveSessionId(env.data.session_id)
      setMessages((prev) => [
        ...prev,
        {
          role: 'assistant',
          content: env.data.reply,
          mode: env.data.mode,
          timestamp: new Date().toISOString(),
          latency_ms: env.data.latency_ms,
          suggested_category: env.data.suggested_category,
          suggested_block_hint: env.data.suggested_block_hint,
          needs_citation_warning: env.data.needs_citation_warning,
        },
      ])
      module4Api
        .listSessions()
        .then((s) => setSessions(s.data))
        .catch(() => {})
    } catch (err) {
      setChatError(
        err instanceof ApiError
          ? err.message
          : 'Local Ollama (qwen2.5:1.5b) is unavailable. Module 4 never falls back to cloud APIs.',
      )
      setMessages((prev) => prev.slice(0, -1))
      setInput(text)
    } finally {
      setSending(false)
    }
  }

  const runLabRoute = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!labText.trim()) return
    setLabBusy(true)
    try {
      const env = await module4Api.route(labText.trim(), true)
      setLabRouteRes(env.data)
    } catch (err) {
      setChatError(err instanceof ApiError ? err.message : 'Unable to run offline route test.')
    } finally {
      setLabBusy(false)
    }
  }

  const visibleModes = (Object.keys(MODE_META) as M4ChatMode[]).filter(
    (m) => !MODE_META[m].staffOnly || isStaff,
  )

  return (
    <div className="space-y-5">
      {/* Header Banner (Emerald Offline Local Identity — Distinct from Cobalt M3 RAG!) */}
      <div className="rounded-3xl bg-gradient-to-r from-[#064E3B] via-[#047857] to-[#065F46] text-white p-5 sm:p-6 card-shadow flex flex-wrap items-center justify-between gap-4">
        <div className="space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1.5 rounded-full bg-white/15 border border-white/25 px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wider text-emerald-100">
              <ShieldCheck className="h-3.5 w-3.5 text-emerald-200" />
              M4 · 100% Local Offline Ollama
            </span>
            <span className="inline-flex items-center gap-1 rounded-full bg-emerald-950/50 border border-emerald-300/25 px-2.5 py-0.5 text-[10px] font-mono text-emerald-100">
              Zero Cloud API Calls
            </span>
          </div>
          <h1 className="font-display text-2xl sm:text-3xl font-bold tracking-tight">
            Offline AI Assistant
          </h1>
          <p className="text-xs text-emerald-100/90 max-w-2xl">
            Private, on-premise assistant powered strictly by{' '}
            <strong className="font-mono">{status?.active_model || 'qwen2.5:1.5b'}</strong> on
            your host machine. Use it for rule-awareness coaching, polishing complaints, and
            staff reply drafts without sending data to the cloud.
          </p>
        </div>

        <div className="flex flex-col sm:items-end gap-2">
          <div className="inline-flex items-center gap-2 rounded-2xl bg-white/12 border border-white/20 px-3.5 py-2 text-xs">
            <span
              className={`h-2.5 w-2.5 rounded-full ${
                status?.ollama_reachable ? 'bg-emerald-300 animate-pulse' : 'bg-rose-400'
              }`}
            />
            <span className="font-semibold">
              {status?.ollama_reachable ? 'Ollama Online' : 'Ollama Offline'}
            </span>
            {status?.latency_ms != null && (
              <span className="font-mono text-[10px] text-emerald-200">
                {status.latency_ms} ms
              </span>
            )}
          </div>
          <div className="flex items-center gap-2">
            {onOpenAskRag && (
              <button
                type="button"
                onClick={onOpenAskRag}
                className="inline-flex items-center gap-1.5 rounded-xl bg-white/15 hover:bg-white/25 border border-white/20 px-3 py-1.5 text-[11px] font-semibold text-white cursor-pointer"
              >
                <BookOpen className="h-3.5 w-3.5" />
                Need Circular Citations? → M3 RAG
              </button>
            )}
            <button
              type="button"
              onClick={loadStatusAndSessions}
              className="rounded-xl bg-white/15 hover:bg-white/25 border border-white/20 p-1.5 text-white cursor-pointer"
              aria-label="Refresh Ollama status"
            >
              <RefreshCw className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      </div>

      {/* Admin Sub-tabs: Assistant vs Routing Lab & Evaluation */}
      {isAdmin && (
        <div className="inline-flex rounded-2xl border border-[#DCE4F0] bg-white p-1 card-shadow">
          <button
            type="button"
            onClick={() => setTab('assistant')}
            className={`inline-flex items-center gap-2 rounded-xl px-4 py-2 text-xs font-semibold cursor-pointer ${
              tab === 'assistant'
                ? 'bg-emerald-700 text-white'
                : 'text-slate-600 hover:bg-slate-50'
            }`}
          >
            <MessageSquare className="h-3.5 w-3.5" />
            Offline Assistant Chat
          </button>
          <button
            type="button"
            onClick={() => setTab('lab')}
            className={`inline-flex items-center gap-2 rounded-xl px-4 py-2 text-xs font-semibold cursor-pointer ${
              tab === 'lab'
                ? 'bg-emerald-700 text-white'
                : 'text-slate-600 hover:bg-slate-50'
            }`}
          >
            <FlaskConical className="h-3.5 w-3.5" />
            Routing Lab &amp; Evaluation
          </button>
        </div>
      )}

      {statusError && (
        <div className="flex items-center gap-2 rounded-2xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900">
          <WifiOff className="h-4 w-4 text-amber-600 shrink-0" />
          <span>{statusError}</span>
        </div>
      )}

      {tab === 'assistant' && (
        <div className="grid gap-5 lg:grid-cols-12">
          {/* Left Session History Rail */}
          <div className="lg:col-span-3 rounded-2xl bg-white border border-[#E5ECF6] card-shadow p-3.5 flex flex-col max-h-[640px]">
            <button
              type="button"
              onClick={startNewChat}
              className="w-full min-h-[42px] inline-flex items-center justify-center gap-2 rounded-xl bg-emerald-700 hover:bg-emerald-800 text-white text-xs font-semibold cursor-pointer transition"
            >
              <Plus className="h-4 w-4" />
              New Offline Chat
            </button>

            <div className="mt-3 text-[10px] font-bold uppercase tracking-wider text-slate-400 px-1">
              Your Saved Sessions ({sessions.length})
            </div>

            <div className="mt-2 flex-1 overflow-y-auto space-y-1.5 pr-1">
              {sessions.length === 0 ? (
                <p className="text-[11px] text-slate-400 px-2 py-6 text-center">
                  No saved offline sessions yet. Your chats stay private to your account.
                </p>
              ) : (
                sessions.map((s) => (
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
                      <div className="text-[10px] text-slate-500 mt-0.5 flex items-center gap-1.5">
                        <span className="capitalize">{s.mode.replace('_', ' ')}</span>
                        <span>·</span>
                        <span>{s.message_count} msgs</span>
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={(e) => removeSession(s.session_id, e)}
                      aria-label="Delete session"
                      className="opacity-60 group-hover:opacity-100 rounded p-1 text-slate-400 hover:text-rose-600 cursor-pointer shrink-0"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                ))
              )}
            </div>

            <div className="mt-3 pt-2.5 border-t border-slate-100 text-[10px] text-slate-500 leading-relaxed">
              <strong className="text-emerald-800">Privacy Lock:</strong> Stored per user in
              MongoDB ({status?.storage_backend || 'local'}). Zero cloud calls permitted.
            </div>
          </div>

          {/* Right Chat Workspace */}
          <div className="lg:col-span-9 rounded-2xl bg-white border border-[#E5ECF6] card-shadow flex flex-col min-h-[540px] max-h-[680px] overflow-hidden">
            {/* Mode Switcher */}
            <div className="p-3.5 border-b border-[#EEF2F7] bg-[#F8FBFA] flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap gap-1.5">
                {visibleModes.map((m) => (
                  <button
                    key={m}
                    type="button"
                    onClick={() => setMode(m)}
                    className={`rounded-xl px-3 py-1.5 text-xs font-semibold transition cursor-pointer ${
                      mode === m
                        ? 'bg-emerald-700 text-white shadow-xs'
                        : 'bg-white border border-slate-200 text-slate-600 hover:border-emerald-300 hover:text-emerald-800'
                    }`}
                  >
                    {MODE_META[m].label}
                  </button>
                ))}
              </div>
              <span className="text-[11px] text-slate-500 hidden sm:inline">
                {MODE_META[mode].desc}
              </span>
            </div>

            {/* Messages Area */}
            <div className="flex-1 overflow-y-auto p-4 sm:p-5 space-y-4">
              {messages.length === 0 && (
                <div className="py-6 space-y-4 max-w-2xl mx-auto">
                  <div className="text-center space-y-1.5">
                    <div className="mx-auto h-11 w-11 rounded-2xl bg-emerald-50 border border-emerald-200 flex items-center justify-center text-emerald-700">
                      <Bot className="h-6 w-6" />
                    </div>
                    <h2 className="text-base font-bold text-[#0F2B5B]">
                      Ask Local Ollama ({status?.active_model || 'qwen2.5:1.5b'})
                    </h2>
                    <p className="text-xs text-slate-500">
                      Runs completely offline on host hardware. Choose a starter prompt or type below.
                    </p>
                  </div>
                  <div className="grid gap-2 sm:grid-cols-3">
                    {STARTER_PROMPTS[role].map((sp) => (
                      <button
                        key={sp.text}
                        type="button"
                        onClick={() => sendMessage(undefined, sp)}
                        className="text-left rounded-2xl border border-[#DCE4F0] bg-[#FAFBFD] p-3 hover:border-emerald-400 hover:bg-emerald-50/40 transition cursor-pointer"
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
                <div
                  key={idx}
                  className={`flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
                >
                  <div
                    className={`max-w-[85%] rounded-2xl px-4 py-3 text-xs leading-relaxed ${
                      msg.role === 'user'
                        ? 'bg-[#0F2B5B] text-white'
                        : 'bg-[#F4FAF7] border border-emerald-200/80 text-slate-800'
                    }`}
                  >
                    {msg.role === 'assistant' ? (
                      <div className="space-y-2">
                        <div className="flex flex-wrap items-center justify-between gap-2 text-[10px] text-emerald-800 font-semibold border-b border-emerald-200/70 pb-1.5">
                          <span className="inline-flex items-center gap-1">
                            <Sparkles className="h-3 w-3" />
                            Local Ollama · Offline Verified
                          </span>
                          {msg.latency_ms != null && (
                            <span className="font-mono text-slate-500 inline-flex items-center gap-1">
                              <Clock className="h-2.5 w-2.5" />
                              {msg.latency_ms} ms
                            </span>
                          )}
                        </div>
                        <div className="space-y-1 text-[13px]">{renderSafeMarkdown(msg.content)}</div>

                        {(msg.suggested_category || msg.suggested_block_hint) && (
                          <div className="flex flex-wrap items-center gap-1.5 pt-1">
                            {msg.suggested_category && (
                              <span className="rounded-full bg-white border border-emerald-200 px-2 py-0.5 text-[10px] font-semibold text-emerald-800">
                                Category: {msg.suggested_category}
                              </span>
                            )}
                            {msg.suggested_block_hint && (
                              <span className="rounded-full bg-white border border-blue-200 px-2 py-0.5 text-[10px] font-semibold text-[#0F2B5B]">
                                Suggested Scope: {msg.suggested_block_hint}
                              </span>
                            )}
                          </div>
                        )}

                        {msg.needs_citation_warning && onOpenAskRag && (
                          <div className="rounded-xl bg-sky-50 border border-sky-200 px-3 py-2 text-[11px] text-sky-900 flex flex-wrap items-center justify-between gap-2">
                            <span>
                              Need exact official dates or circular numbers? Check{' '}
                              <strong>Ask a Question (M3 · RAG)</strong>.
                            </span>
                            <button
                              type="button"
                              onClick={onOpenAskRag}
                              className="font-bold text-sky-800 underline cursor-pointer"
                            >
                              Open M3 RAG →
                            </button>
                          </div>
                        )}

                        {role === 'student' &&
                          msg.mode === 'complaint_check' &&
                          onUseInReport &&
                          idx > 0 && (
                            <button
                              type="button"
                              onClick={() =>
                                onUseInReport({
                                  text: messages[idx - 1]?.content || '',
                                  blockHint: msg.suggested_block_hint,
                                })
                              }
                              className="inline-flex items-center gap-1.5 rounded-xl bg-[#F05A3A] hover:bg-[#DC4829] px-3 py-1.5 text-[11px] font-semibold text-white cursor-pointer"
                            >
                              Use in Report a Problem
                              <ArrowRight className="h-3 w-3" />
                            </button>
                          )}
                      </div>
                    ) : (
                      <div className="whitespace-pre-wrap text-[13px]">{msg.content}</div>
                    )}
                  </div>
                </div>
              ))}

              {sending && (
                <div className="flex justify-start">
                  <div className="rounded-2xl bg-[#F4FAF7] border border-emerald-200 px-4 py-3 text-xs text-emerald-800 flex items-center gap-2">
                    <RefreshCw className="h-3.5 w-3.5 animate-spin" />
                    Generating locally on Ollama ({status?.active_model || 'qwen2.5:1.5b'})...
                  </div>
                </div>
              )}
              <div ref={endRef} />
            </div>

            {chatError && (
              <div className="mx-4 mb-2 flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
                <AlertCircle className="h-4 w-4 shrink-0 mt-0.5 text-rose-600" />
                <span>{chatError}</span>
              </div>
            )}

            {/* Input Composer */}
            <form
              onSubmit={(e) => sendMessage(e)}
              className="p-3.5 border-t border-[#EEF2F7] bg-[#FAFBFD] flex items-end gap-2"
            >
              <textarea
                rows={2}
                value={input}
                onChange={(e) => setInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' && !e.shiftKey) {
                    e.preventDefault()
                    sendMessage()
                  }
                }}
                placeholder={MODE_META[mode].placeholder}
                className="flex-1 resize-none rounded-xl border border-[#DCE4F0] bg-white px-3.5 py-2.5 text-xs sm:text-sm text-slate-900 focus:border-emerald-600 focus:outline-none"
              />
              <button
                type="submit"
                disabled={sending || !input.trim()}
                className="min-h-[44px] inline-flex items-center gap-1.5 rounded-xl bg-emerald-700 hover:bg-emerald-800 px-4 py-2.5 text-xs font-semibold text-white disabled:opacity-50 cursor-pointer shrink-0"
              >
                <Send className="h-3.5 w-3.5" />
                Send
              </button>
            </form>
          </div>
        </div>
      )}

      {/* Admin-Only Routing Lab & Honest Evaluation */}
      {isAdmin && tab === 'lab' && (
        <div className="space-y-5">
          <div className="grid gap-4 sm:grid-cols-4">
            <div className="rounded-2xl bg-white border border-[#E5ECF6] card-shadow p-4">
              <div className="text-[11px] font-semibold text-slate-500">Base Accuracy</div>
              <div className="text-2xl font-bold text-slate-900 mt-1 tabular-nums">
                {compareData ? `${(compareData.base_model.routing_accuracy * 100).toFixed(1)}%` : '—'}
              </div>
              <div className="text-[10px] text-slate-500">Zero-shot qwen2.5:1.5b</div>
            </div>
            <div className="rounded-2xl bg-emerald-50 border border-emerald-200 p-4">
              <div className="text-[11px] font-semibold text-emerald-800">Adapted Accuracy</div>
              <div className="text-2xl font-bold text-emerald-900 mt-1 tabular-nums">
                {compareData
                  ? `${(compareData.finetuned_model.routing_accuracy * 100).toFixed(1)}%`
                  : '—'}
              </div>
              <div className="text-[10px] text-emerald-700">Rubric-adapted prompt</div>
            </div>
            <div className="rounded-2xl bg-white border border-[#E5ECF6] card-shadow p-4">
              <div className="text-[11px] font-semibold text-slate-500">Accuracy Gain</div>
              <div className="text-2xl font-bold text-[#0F2B5B] mt-1 tabular-nums">
                {compareData ? `+${(compareData.accuracy_gain * 100).toFixed(1)} pp` : '—'}
              </div>
              <div className="text-[10px] text-slate-500">
                n = {compareData?.heldout_count ?? 0} held-out cases
              </div>
            </div>
            <div className="rounded-2xl bg-white border border-[#E5ECF6] card-shadow p-4">
              <div className="text-[11px] font-semibold text-slate-500">Cloud Calls Allowed</div>
              <div className="text-2xl font-bold text-emerald-700 mt-1 flex items-center gap-1.5">
                <CheckCircle2 className="h-5 w-5" />
                ZERO
              </div>
              <div className="text-[10px] text-slate-500">Verified offline local-only</div>
            </div>
          </div>

          {/* Interactive Offline Route Test */}
          <form
            onSubmit={runLabRoute}
            className="rounded-2xl bg-white border border-[#E5ECF6] card-shadow p-5 space-y-3"
          >
            <h2 className="text-sm font-bold text-[#0F2B5B]">
              Live Local Ollama Complaint Router (`/api/v1/m4/route`)
            </h2>
            <div className="flex flex-wrap gap-2">
              <input
                type="text"
                value={labText}
                onChange={(e) => setLabText(e.target.value)}
                className="flex-1 min-w-[240px] rounded-xl border border-[#DCE4F0] bg-[#FAFBFD] px-3.5 py-2 text-xs"
              />
              <button
                type="submit"
                disabled={labBusy}
                className="rounded-xl bg-emerald-700 px-4 py-2 text-xs font-semibold text-white cursor-pointer disabled:opacity-50"
              >
                {labBusy ? 'Routing...' : 'Test Local Route'}
              </button>
            </div>
            {labRouteRes && (
              <div className="grid gap-2 sm:grid-cols-4 rounded-xl bg-emerald-50 border border-emerald-200 p-3 text-xs">
                <div>
                  <div className="text-[10px] text-slate-500">Category</div>
                  <div className="font-bold text-emerald-900">{labRouteRes.category}</div>
                </div>
                <div>
                  <div className="text-[10px] text-slate-500">Urgency</div>
                  <div className="font-bold text-[#0F2B5B] uppercase">{labRouteRes.urgency}</div>
                </div>
                <div>
                  <div className="text-[10px] text-slate-500">Department</div>
                  <div className="font-semibold text-slate-800">{labRouteRes.department}</div>
                </div>
                <div>
                  <div className="text-[10px] text-slate-500">Latency</div>
                  <div className="font-mono font-bold text-slate-800">
                    {labRouteRes.latency_ms} ms
                  </div>
                </div>
              </div>
            )}
          </form>

          {/* Real Matplotlib Charts from eval_comparison.json */}
          <div className="grid gap-4 lg:grid-cols-3">
            {[
              { file: 'accuracy_comparison.png', label: 'Base vs Adapted Accuracy' },
              { file: 'per_category_accuracy.png', label: 'Per-Category Routing Accuracy' },
              { file: 'latency_comparison.png', label: 'Local CPU Inference Latency' },
            ].map((ch) => (
              <div
                key={ch.file}
                className="rounded-2xl bg-white border border-[#E5ECF6] card-shadow p-3 space-y-2"
              >
                <div className="text-xs font-bold text-[#0F2B5B]">{ch.label}</div>
                {chartUrls[ch.file] ? (
                  <img
                    src={chartUrls[ch.file]}
                    alt={ch.label}
                    className="w-full rounded-xl border border-slate-100"
                  />
                ) : (
                  <div className="h-44 rounded-xl bg-slate-50 flex items-center justify-center text-[11px] text-slate-400">
                    Loading artifact chart...
                  </div>
                )}
              </div>
            ))}
          </div>

          {/* Held-out Side-by-Side Table */}
          {compareData && (
            <div className="rounded-2xl bg-white border border-[#E5ECF6] card-shadow overflow-hidden">
              <div className="px-5 py-3.5 border-b border-[#EEF2F7] text-sm font-bold text-[#0F2B5B]">
                Held-out Side-by-Side Comparisons ({compareData.comparisons.length} cases)
              </div>
              <div className="overflow-x-auto max-h-80">
                <table className="w-full text-left text-xs">
                  <thead className="bg-[#F8FAFC] text-slate-500 sticky top-0 border-b border-[#EEF2F7]">
                    <tr>
                      <th className="px-4 py-2.5">ID</th>
                      <th className="px-4 py-2.5">Complaint</th>
                      <th className="px-4 py-2.5">Expected</th>
                      <th className="px-4 py-2.5">Base</th>
                      <th className="px-4 py-2.5">Adapted</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#EEF2F7]">
                    {compareData.comparisons.map((row) => (
                      <tr key={row.id} className="hover:bg-slate-50">
                        <td className="px-4 py-2 font-mono text-[11px] text-slate-500">{row.id}</td>
                        <td className="px-4 py-2 max-w-sm text-slate-800">{row.input}</td>
                        <td className="px-4 py-2 font-semibold text-[#0F2B5B]">
                          {row.expected_category}
                        </td>
                        <td
                          className={`px-4 py-2 font-mono text-[11px] ${
                            row.base_correct ? 'text-emerald-700' : 'text-rose-600'
                          }`}
                        >
                          {row.base_category} {row.base_correct ? '✓' : '✗'}
                        </td>
                        <td
                          className={`px-4 py-2 font-mono text-[11px] font-semibold ${
                            row.finetuned_correct ? 'text-emerald-700' : 'text-rose-600'
                          }`}
                        >
                          {row.finetuned_category} {row.finetuned_correct ? '✓' : '✗'}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* Honest Model Card */}
          {modelCardText && (
            <details className="rounded-2xl bg-white border border-[#E5ECF6] card-shadow p-4 text-xs">
              <summary className="cursor-pointer font-bold text-[#0F2B5B] inline-flex items-center gap-2">
                <FileText className="h-4 w-4 text-emerald-700" />
                View Module 4 Model Card (Honest CPU/Adapter Disclosure)
              </summary>
              <pre className="mt-3 whitespace-pre-wrap rounded-xl bg-slate-50 border border-slate-200 p-4 font-mono text-[11px] text-slate-700 leading-relaxed max-h-96 overflow-y-auto">
                {modelCardText}
              </pre>
            </details>
          )}
        </div>
      )}
    </div>
  )
}
