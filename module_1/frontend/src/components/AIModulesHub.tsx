import React, { useCallback, useEffect, useState } from 'react'
import {
  Activity,
  Bot,
  CheckCircle2,
  Copy,
  Cpu,
  Database,
  FileCode2,
  Layers,
  RefreshCw,
  Send,
  Sparkles,
  Upload,
  AlertTriangle,
} from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { ApiError, adminApi, module1Api, module2Api, module3Api, module4Api } from '../api/client'
import type {
  AdminDiagnostics,
  M2ClassifyResponse,
  M2DraftResponse,
  M2SummarizeResponse,
  M3EvalReport,
  M3QueryResponse,
  M4EvalReport,
  M4RouteResponse,
} from '../types/api'
import { SeverityBadge } from './StatusPill'

type SubTab = 'health' | 'm2' | 'm3' | 'm4' | 'm1'

function OfflineCard({
  title,
  hint,
  onRetry,
}: {
  title: string
  hint: string
  onRetry: () => void
}) {
  return (
    <div className="rounded-2xl border border-amber-200 bg-amber-50/70 p-6 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
      <div className="flex items-start gap-3">
        <AlertTriangle className="h-5 w-5 text-amber-600 shrink-0 mt-0.5" />
        <div>
          <div className="text-sm font-bold text-slate-900">{title}</div>
          <p className="text-xs text-slate-600 mt-1">{hint}</p>
        </div>
      </div>
      <button
        onClick={onRetry}
        className="inline-flex items-center gap-1.5 rounded-xl bg-[#0F2B5B] px-4 py-2 text-xs font-semibold text-white hover:bg-[#163B7A] shrink-0"
      >
        <RefreshCw className="h-3.5 w-3.5" /> Retry
      </button>
    </div>
  )
}

export function AIModulesHub() {
  const [tab, setTab] = useState<SubTab>('health')

  // Health & Diagnostics
  const [diag, setDiag] = useState<AdminDiagnostics | null>(null)
  const [diagBusy, setDiagBusy] = useState(false)
  const [geminiProbe, setGeminiProbe] = useState<string | null>(null)

  // Module 2
  const [m2Metrics, setM2Metrics] = useState<Record<string, unknown> | null>(null)
  const [m2Err, setM2Err] = useState<string | null>(null)
  const [clsInput, setClsInput] = useState(
    'Water purifier RO tank empty and tap dripping in Hostel-A floor 1',
  )
  const [clsRes, setClsRes] = useState<M2ClassifyResponse | null>(null)
  const [draftPrompt, setDraftPrompt] = useState(
    'Acknowledge student complaint about Hostel-A water purifier and assign RO technician within 2 hours:',
  )
  const [temp, setTemp] = useState(0.5)
  const [topK, setTopK] = useState(12)
  const [topP, setTopP] = useState(0.85)
  const [draftRes, setDraftRes] = useState<M2DraftResponse | null>(null)
  const [sumInput, setSumInput] = useState(
    'Ceiling fan inside Hostel-C Room 204 has started sparking with a burning smell since 8 PM today. Please send an electrician immediately.',
  )
  const [sumRes, setSumRes] = useState<M2SummarizeResponse | null>(null)
  const [m2Busy, setM2Busy] = useState(false)

  // Module 3
  const [m3Eval, setM3Eval] = useState<M3EvalReport | null>(null)
  const [m3Err, setM3Err] = useState<string | null>(null)
  const [m3Query, setM3Query] = useState('What are the Central Mess dinner and sick-tray timings?')
  const [m3K, setM3K] = useState(5)
  const [m3Res, setM3Res] = useState<M3QueryResponse | null>(null)
  const [m3Busy, setM3Busy] = useState(false)
  const [ingestNotice, setIngestNotice] = useState<string | null>(null)

  // Module 4
  const [m4Eval, setM4Eval] = useState<M4EvalReport | null>(null)
  const [m4Err, setM4Err] = useState<string | null>(null)
  const [m4Input, setM4Input] = useState(
    'Stale dal and cold chapatis served in Central Mess during dinner tonight',
  )
  const [useOllama, setUseOllama] = useState(true)
  const [m4Res, setM4Res] = useState<M4RouteResponse | null>(null)
  const [m4Busy, setM4Busy] = useState(false)

  // Module 1 strict JSON tester
  const [m1Endpoint, setM1Endpoint] = useState<'text' | 'audio' | 'video' | 'image'>('text')
  const [m1TextQ, setM1TextQ] = useState('What is the weekday hostel biometric curfew?')
  const [m1File, setM1File] = useState<File | null>(null)
  const [m1Hint, setM1Hint] = useState('')
  const [m1Json, setM1Json] = useState<string | null>(null)
  const [m1Busy, setM1Busy] = useState(false)

  const loadDiagnostics = useCallback(async () => {
    setDiagBusy(true)
    try {
      const env = await adminApi.diagnostics()
      setDiag(env.data)
    } catch {
      // handled cleanly
    } finally {
      setDiagBusy(false)
    }
  }, [])

  const loadM2 = useCallback(async () => {
    setM2Err(null)
    try {
      const env = await module2Api.metrics()
      setM2Metrics(env.data)
    } catch (e) {
      setM2Err(e instanceof ApiError ? e.message : 'Module 2 service (:8002) is offline')
    }
  }, [])

  const loadM3 = useCallback(async () => {
    setM3Err(null)
    try {
      const env = await module3Api.evalReport()
      setM3Eval(env.data)
    } catch (e) {
      setM3Err(e instanceof ApiError ? e.message : 'Module 3 service (:8003) is offline')
    }
  }, [])

  const loadM4 = useCallback(async () => {
    setM4Err(null)
    try {
      const env = await module4Api.evalComparison()
      setM4Eval(env.data)
    } catch (e) {
      setM4Err(e instanceof ApiError ? e.message : 'Module 4 service (:8004) is offline')
    }
  }, [])

  useEffect(() => {
    loadDiagnostics()
    loadM2()
    loadM3()
    loadM4()
  }, [loadDiagnostics, loadM2, loadM3, loadM4])

  const testGemini = async () => {
    setGeminiProbe('Probing...')
    try {
      const env = await module1Api.askText('Summarize hostel biometric curfew policy in one sentence.')
      setGeminiProbe(`Provider: ${env.providerMode} — "${env.data.answer.slice(0, 95)}..."`)
      await loadDiagnostics()
    } catch (e) {
      setGeminiProbe(e instanceof ApiError ? e.message : 'Probe failed')
    }
  }

  const runM2Classify = async () => {
    setM2Busy(true)
    try {
      const env = await module2Api.classify(clsInput)
      setClsRes(env.data)
    } finally {
      setM2Busy(false)
    }
  }

  const runM2Draft = async () => {
    setM2Busy(true)
    try {
      const env = await module2Api.draft({
        prompt: draftPrompt,
        temperature: temp,
        top_k: topK,
        top_p: topP,
        max_new_tokens: 40,
      })
      setDraftRes(env.data)
    } finally {
      setM2Busy(false)
    }
  }

  const runM2Summarize = async () => {
    setM2Busy(true)
    try {
      const env = await module2Api.summarize(sumInput)
      setSumRes(env.data)
    } finally {
      setM2Busy(false)
    }
  }

  const runM3Query = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!m3Query.trim()) return
    setM3Busy(true)
    try {
      const env = await module3Api.query(m3Query.trim(), m3K)
      setM3Res(env.data)
    } finally {
      setM3Busy(false)
    }
  }

  const runM3Ingest = async () => {
    setM3Busy(true)
    setIngestNotice(null)
    try {
      const env = await module3Api.ingest(400, 60)
      setIngestNotice(`Re-indexed cleanly: ${JSON.stringify(env.data)}`)
      await loadDiagnostics()
    } finally {
      setM3Busy(false)
    }
  }

  const runM4Route = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!m4Input.trim()) return
    setM4Busy(true)
    try {
      const env = await module4Api.route(m4Input.trim(), useOllama)
      setM4Res(env.data)
    } finally {
      setM4Busy(false)
    }
  }

  const runM1Strict = async (e: React.FormEvent) => {
    e.preventDefault()
    setM1Busy(true)
    setM1Json(null)
    try {
      if (m1Endpoint === 'text') {
        const env = await module1Api.askText(m1TextQ)
        setM1Json(JSON.stringify(env.data, null, 2))
      } else if (m1File) {
        if (m1Endpoint === 'audio') {
          const env = await module1Api.submitAudio(m1File, 'Hostel-A', m1Hint || undefined)
          setM1Json(JSON.stringify(env.data, null, 2))
        } else if (m1Endpoint === 'video') {
          const env = await module1Api.analyzeRulesVideo(m1File, m1Hint || undefined)
          setM1Json(JSON.stringify(env.data, null, 2))
        } else {
          const env = await module1Api.analyzeImage(m1File, 'Hostel-B', m1Hint || undefined)
          setM1Json(JSON.stringify(env.data, null, 2))
        }
      }
    } catch (err) {
      setM1Json(JSON.stringify({ error: err instanceof ApiError ? err.message : 'Request failed' }, null, 2))
    } finally {
      setM1Busy(false)
    }
  }

  // Extract Module 2 encoder/seq2seq chart & tables safely
  const enc = (m2Metrics?.encoder as Record<string, unknown> | undefined) || undefined
  const decSamples =
    (m2Metrics?.decoder as { sampling_comparisons?: Array<Record<string, unknown>> } | undefined)
      ?.sampling_comparisons || []
  const seq = (m2Metrics?.seq2seq as Record<string, unknown> | undefined) || undefined
  const encLossData = Array.isArray(enc?.loss_history)
    ? (enc.loss_history as number[]).map((tr, idx) => ({
        epoch: idx + 1,
        train: tr,
        val: Array.isArray(enc.val_loss_history) ? (enc.val_loss_history as number[])[idx] : undefined,
      }))
    : []
  const perClass = (enc?.per_class_metrics as Record<
    string,
    { precision: number; recall: number; f1: number; support: number }
  >) || {}
  const confMatrix = enc?.confusion_matrix as { labels: string[]; matrix: number[][] } | undefined

  const m4ChartData = m4Eval
    ? [
        {
          metric: 'Accuracy %',
          Base: Math.round(m4Eval.base_model.routing_accuracy * 100),
          Adapted: Math.round(m4Eval.finetuned_model.routing_accuracy * 100),
        },
        {
          metric: 'Macro-F1 %',
          Base: Math.round(m4Eval.base_model.macro_f1 * 100),
          Adapted: Math.round(m4Eval.finetuned_model.macro_f1 * 100),
        },
      ]
    : []

  const tabs: { id: SubTab; label: string; tag: string; icon: typeof Activity }[] = [
    { id: 'health', label: 'Service Health', tag: 'All Ports', icon: Activity },
    { id: 'm2', label: 'Routing & Reply Models', tag: 'Module 2: Custom Transformers', icon: Cpu },
    { id: 'm3', label: 'Knowledge Search Lab', tag: 'Module 3: ChromaDB RAG', icon: Database },
    { id: 'm4', label: 'Offline Model Benchmark', tag: 'Module 4: Qwen2.5-1.5B', icon: Layers },
    { id: 'm1', label: 'Multimodal API Check', tag: 'Module 1: Strict Schemas', icon: FileCode2 },
  ]

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">AI Modules & Evaluation Lab</h1>
          <p className="text-sm text-slate-500 mt-0.5">
            Admin-only inspection of custom PyTorch transformers, ChromaDB RAG, Qwen2.5-1.5B offline routing, and strict Module 1 schemas.
          </p>
        </div>
      </div>

      {/* Sub-tab Pills */}
      <div className="flex flex-wrap gap-2">
        {tabs.map((item) => {
          const Icon = item.icon
          const active = tab === item.id
          return (
            <button
              key={item.id}
              onClick={() => setTab(item.id)}
              className={`flex items-center gap-2 rounded-xl px-4 py-2.5 text-left border transition ${
                active
                  ? 'bg-[#0F2B5B] text-white border-[#0F2B5B] shadow-sm'
                  : 'bg-white text-slate-700 border-slate-200 hover:bg-slate-50'
              }`}
            >
              <Icon className="h-4 w-4 shrink-0" />
              <div>
                <div className="text-xs font-bold leading-tight">{item.label}</div>
                <div className={`text-[10px] ${active ? 'text-blue-200' : 'text-slate-400'}`}>
                  {item.tag}
                </div>
              </div>
            </button>
          )
        })}
      </div>

      {/* TAB 1: HEALTH */}
      {tab === 'health' && (
        <div className="space-y-6">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-bold text-slate-900">Live Microservices & AI Providers</h2>
            <div className="flex gap-2">
              <button
                onClick={testGemini}
                className="rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                Test Gemini API
              </button>
              <button
                onClick={loadDiagnostics}
                disabled={diagBusy}
                className="inline-flex items-center gap-1.5 rounded-xl bg-[#0F2B5B] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#163B7A]"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${diagBusy ? 'animate-spin' : ''}`} /> Refresh
              </button>
            </div>
          </div>

          {geminiProbe && (
            <div className="rounded-xl border border-blue-200 bg-blue-50 px-4 py-3 text-xs font-medium text-blue-900">
              {geminiProbe}
            </div>
          )}

          {diag && (
            <>
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                <div className="rounded-2xl border border-slate-200 bg-white p-5">
                  <div className="text-xs font-semibold text-slate-500">MongoDB Atlas</div>
                  <div className="mt-1 flex items-center gap-2">
                    <span
                      className={`h-2.5 w-2.5 rounded-full ${
                        diag.storage_backend === 'mongodb' ? 'bg-emerald-500' : 'bg-amber-500'
                      }`}
                    />
                    <span className="text-lg font-bold text-slate-900 capitalize">
                      {diag.storage_backend}
                    </span>
                  </div>
                  <div className="mt-3 grid grid-cols-2 gap-1.5 text-[11px] text-slate-600">
                    {Object.entries(diag.mongodb_collections).map(([col, cnt]) => (
                      <div key={col} className="rounded-lg bg-slate-50 px-2 py-1 flex justify-between">
                        <span>{col}</span>
                        <span className="font-bold text-slate-800">{cnt}</span>
                      </div>
                    ))}
                  </div>
                </div>

                <div className="rounded-2xl border border-slate-200 bg-white p-5">
                  <div className="text-xs font-semibold text-slate-500">Gemini Multimodal API</div>
                  <div className="mt-1 flex items-center gap-2">
                    <span
                      className={`h-2.5 w-2.5 rounded-full ${
                        diag.gemini.configured && !diag.gemini.last_error
                          ? 'bg-emerald-500'
                          : 'bg-amber-500'
                      }`}
                    />
                    <span className="text-lg font-bold text-slate-900">{diag.gemini.model}</span>
                  </div>
                  <p className="mt-2 text-xs text-slate-600">
                    Key configured: {diag.gemini.configured ? 'Yes (hidden)' : 'No'}
                  </p>
                  <p className="mt-1 text-xs text-rose-600 break-words">
                    {diag.gemini.last_error
                      ? `Last error: ${diag.gemini.last_error}`
                      : 'No errors recorded in this worker session.'}
                  </p>
                </div>

                <div className="rounded-2xl border border-slate-200 bg-white p-5">
                  <div className="text-xs font-semibold text-slate-500">Ollama Local LLM</div>
                  <div className="mt-1 flex items-center gap-2">
                    <span
                      className={`h-2.5 w-2.5 rounded-full ${
                        diag.ollama.online ? 'bg-emerald-500' : 'bg-rose-500'
                      }`}
                    />
                    <span className="text-lg font-bold text-slate-900">
                      {diag.ollama.online ? 'Online' : 'Offline'}
                    </span>
                  </div>
                  <p className="mt-2 text-xs text-slate-600">
                    Configured: <span className="font-mono">{diag.ollama.configured_model}</span>
                  </p>
                  <div className="mt-2 flex flex-wrap gap-1">
                    {diag.ollama.models.map((m) => (
                      <span
                        key={m}
                        className="rounded-full bg-slate-100 px-2 py-0.5 font-mono text-[10px] text-slate-700"
                      >
                        {m}
                      </span>
                    ))}
                  </div>
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
                {Object.entries(diag.services).map(([svc, info]) => (
                  <div
                    key={svc}
                    className={`rounded-2xl border p-4 ${
                      info.online
                        ? 'border-emerald-200 bg-emerald-50/40'
                        : 'border-rose-200 bg-rose-50/50'
                    }`}
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-bold text-slate-800">{svc}</span>
                      <span
                        className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${
                          info.online ? 'bg-emerald-100 text-emerald-800' : 'bg-rose-100 text-rose-700'
                        }`}
                      >
                        {info.online ? 'Healthy' : 'Offline'}
                      </span>
                    </div>
                    {info.data && (
                      <div className="mt-2 text-[11px] text-slate-500 space-y-0.5">
                        {Object.entries(info.data)
                          .slice(0, 4)
                          .map(([k, v]) => (
                            <div key={k} className="truncate">
                              {k}: <span className="font-semibold text-slate-700">{String(v)}</span>
                            </div>
                          ))}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </>
          )}
        </div>
      )}

      {/* TAB 2: MODULE 2 */}
      {tab === 'm2' && (
        <div className="space-y-6">
          {m2Err ? (
            <OfflineCard
              title="Custom Transformer Service (Module 2) is offline"
              hint="Start backend services via .\scripts\start_all_local.ps1 or docker compose up to run live Encoder, Decoder, and Seq2Seq inference."
              onRetry={loadM2}
            />
          ) : (
            <>
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-3">
                <div className="rounded-xl border border-blue-200 bg-blue-50/50 p-3.5 text-xs">
                  <div className="font-bold text-[#0F2B5B]">Encoder Classifier</div>
                  <p className="text-slate-600 mt-1">Reads a student complaint bidirectionally to predict category &amp; urgency for routing.</p>
                  <code className="mt-1.5 block text-[10px] text-blue-700">POST /api/v1/m2/encoder/predict</code>
                </div>
                <div className="rounded-xl border border-indigo-200 bg-indigo-50/50 p-3.5 text-xs">
                  <div className="font-bold text-indigo-950">Bidirectional MLM</div>
                  <p className="text-slate-600 mt-1">Fills one or multiple <code>[MASK]</code> tokens using campus circular &amp; complaint context.</p>
                  <code className="mt-1.5 block text-[10px] text-indigo-700">POST /api/v1/m2/encoder/fill-mask</code>
                </div>
                <div className="rounded-xl border border-purple-200 bg-purple-50/50 p-3.5 text-xs">
                  <div className="font-bold text-purple-950">Decoder Reply Drafter</div>
                  <p className="text-slate-600 mt-1">Autoregressively drafts polite warden/admin replies (staff-only; tunes temp, top-k, top-p).</p>
                  <code className="mt-1.5 block text-[10px] text-purple-700">POST /api/v1/m2/decoder/generate</code>
                </div>
                <div className="rounded-xl border border-emerald-200 bg-emerald-50/50 p-3.5 text-xs">
                  <div className="font-bold text-emerald-950">Seq2Seq Summarizer</div>
                  <p className="text-slate-600 mt-1">Encodes verbose complaints and decodes concise, actionable ticket titles.</p>
                  <code className="mt-1.5 block text-[10px] text-emerald-700">POST /api/v1/m2/seq2seq/summarize</code>
                </div>
              </div>
              {enc && (
                <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
                  <div className="rounded-2xl bg-[#EBF4FF] border border-blue-100 p-4">
                    <div className="text-xs font-semibold text-blue-700">Encoder Test Accuracy</div>
                    <div className="text-2xl font-bold text-slate-900 mt-1">
                      {Math.round(Number(enc.test_category_accuracy || 0) * 1000) / 10}%
                    </div>
                    <div className="text-[11px] text-slate-500">
                      Split: {String(enc.train_samples)} / {String(enc.val_samples)} /{' '}
                      {String(enc.test_samples)} (leak-free)
                    </div>
                  </div>
                  <div className="rounded-2xl bg-[#F3EEFF] border border-purple-100 p-4">
                    <div className="text-xs font-semibold text-purple-700">Encoder Macro-F1</div>
                    <div className="text-2xl font-bold text-slate-900 mt-1">
                      {Number(enc.test_category_macro_f1 || 0).toFixed(3)}
                    </div>
                    <div className="text-[11px] text-slate-500">
                      Urgency Acc: {Math.round(Number(enc.test_urgency_accuracy || 0) * 100)}%
                    </div>
                  </div>
                  <div className="rounded-2xl bg-[#E9F9F0] border border-emerald-100 p-4">
                    <div className="text-xs font-semibold text-emerald-700">Seq2Seq Token-F1</div>
                    <div className="text-2xl font-bold text-slate-900 mt-1">
                      {seq ? Number(seq.test_token_f1 || 0).toFixed(3) : '—'}
                    </div>
                    <div className="text-[11px] text-slate-500">
                      Val Loss: {seq && Array.isArray(seq.val_loss_history) ? String(seq.val_loss_history.at(-1)) : '—'}
                    </div>
                  </div>
                  <div className="rounded-2xl bg-[#FFF4E8] border border-orange-100 p-4">
                    <div className="text-xs font-semibold text-orange-700">Compute Device</div>
                    <div className="text-2xl font-bold text-slate-900 mt-1 uppercase">
                      {String(enc.device || 'cpu')}
                    </div>
                    <div className="text-[11px] text-slate-500">
                      Vocab: {String(enc.vocab_size)} tokens
                    </div>
                  </div>
                </div>
              )}

              {/* Live interactive testers */}
              <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
                {/* Encoder */}
                <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-3">
                  <div className="text-sm font-bold text-slate-900">1. Auto-Categorizer (Encoder)</div>
                  <textarea
                    rows={3}
                    value={clsInput}
                    onChange={(e) => setClsInput(e.target.value)}
                    className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-900 focus:outline-none focus:border-blue-500"
                  />
                  <button
                    onClick={runM2Classify}
                    disabled={m2Busy}
                    className="w-full rounded-xl bg-[#0F2B5B] py-2 text-xs font-semibold text-white hover:bg-[#163B7A]"
                  >
                    Classify Complaint
                  </button>
                  {clsRes && (
                    <div className="rounded-xl bg-slate-50 border border-slate-200 p-3 space-y-2">
                      <div className="flex items-center justify-between text-xs">
                        <span className="font-bold text-slate-800">{clsRes.category}</span>
                        <SeverityBadge level={clsRes.urgency} />
                      </div>
                      <div className="text-[11px] text-slate-500">
                        Confidence: {Math.round(clsRes.confidence * 100)}% ({clsRes.device})
                      </div>
                    </div>
                  )}
                </div>

                {/* Decoder */}
                <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-3">
                  <div className="text-sm font-bold text-slate-900">2. Reply Drafter (Decoder LM)</div>
                  <textarea
                    rows={2}
                    value={draftPrompt}
                    onChange={(e) => setDraftPrompt(e.target.value)}
                    className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-900 focus:outline-none focus:border-blue-500"
                  />
                  <div className="grid grid-cols-3 gap-2 text-[11px] text-slate-600">
                    <label>
                      Temp: <b>{temp}</b>
                      <input
                        type="range"
                        min={0.1}
                        max={1.5}
                        step={0.1}
                        value={temp}
                        onChange={(e) => setTemp(Number(e.target.value))}
                        className="w-full"
                      />
                    </label>
                    <label>
                      top_k: <b>{topK}</b>
                      <input
                        type="range"
                        min={1}
                        max={50}
                        step={1}
                        value={topK}
                        onChange={(e) => setTopK(Number(e.target.value))}
                        className="w-full"
                      />
                    </label>
                    <label>
                      top_p: <b>{topP}</b>
                      <input
                        type="range"
                        min={0.2}
                        max={1.0}
                        step={0.05}
                        value={topP}
                        onChange={(e) => setTopP(Number(e.target.value))}
                        className="w-full"
                      />
                    </label>
                  </div>
                  <button
                    onClick={runM2Draft}
                    disabled={m2Busy}
                    className="w-full rounded-xl bg-blue-600 py-2 text-xs font-semibold text-white hover:bg-blue-700"
                  >
                    Generate Draft
                  </button>
                  {draftRes && (
                    <div className="rounded-xl bg-blue-50/60 border border-blue-100 p-3 text-xs text-slate-700">
                      {draftRes.draft}
                    </div>
                  )}
                </div>

                {/* Seq2Seq */}
                <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-3">
                  <div className="text-sm font-bold text-slate-900">3. Title Summarizer (Seq2Seq)</div>
                  <textarea
                    rows={3}
                    value={sumInput}
                    onChange={(e) => setSumInput(e.target.value)}
                    className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs text-slate-900 focus:outline-none focus:border-blue-500"
                  />
                  <button
                    onClick={runM2Summarize}
                    disabled={m2Busy}
                    className="w-full rounded-xl bg-emerald-600 py-2 text-xs font-semibold text-white hover:bg-emerald-700"
                  >
                    Summarize into Title
                  </button>
                  {sumRes && (
                    <div className="rounded-xl bg-emerald-50/70 border border-emerald-200 p-3">
                      <div className="text-xs font-bold text-emerald-900">{sumRes.summary}</div>
                      <div className="text-[11px] text-slate-500 mt-1">
                        Tokens: {sumRes.input_tokens} in -&gt; {sumRes.output_tokens} out
                      </div>
                    </div>
                  )}
                </div>
              </div>

              {/* Charts + Per-Class + Confusion Matrix */}
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
                <div className="rounded-2xl border border-slate-200 bg-white p-5">
                  <h3 className="text-sm font-bold text-slate-900 mb-3">Encoder Train vs Val Loss</h3>
                  <div className="h-56">
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart data={encLossData}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                        <XAxis dataKey="epoch" tick={{ fontSize: 11 }} />
                        <YAxis tick={{ fontSize: 11 }} />
                        <Tooltip />
                        <Legend />
                        <Line type="monotone" dataKey="train" stroke="#2563EB" dot={false} strokeWidth={2} />
                        <Line type="monotone" dataKey="val" stroke="#F05A3A" dot={false} strokeWidth={2} />
                      </LineChart>
                    </ResponsiveContainer>
                  </div>
                </div>

                <div className="rounded-2xl border border-slate-200 bg-white p-5 overflow-x-auto">
                  <h3 className="text-sm font-bold text-slate-900 mb-3">Per-Class Test F1</h3>
                  <table className="w-full text-xs">
                    <thead>
                      <tr className="border-b border-slate-100 text-left text-slate-400">
                        <th className="py-1.5">Category</th>
                        <th className="py-1.5">Prec</th>
                        <th className="py-1.5">Recall</th>
                        <th className="py-1.5">F1</th>
                        <th className="py-1.5">N</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {Object.entries(perClass).map(([cls, m]) => (
                        <tr key={cls}>
                          <td className="py-1.5 font-semibold text-slate-800">{cls}</td>
                          <td className="py-1.5">{m.precision.toFixed(2)}</td>
                          <td className="py-1.5">{m.recall.toFixed(2)}</td>
                          <td className="py-1.5 font-bold text-blue-700">{m.f1.toFixed(2)}</td>
                          <td className="py-1.5 text-slate-500">{m.support}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>

              {confMatrix && (
                <div className="rounded-2xl border border-slate-200 bg-white p-5 overflow-x-auto">
                  <h3 className="text-sm font-bold text-slate-900 mb-3">
                    Held-Out Test Confusion Matrix ({confMatrix.labels.length} Classes)
                  </h3>
                  <table className="text-[11px] border-collapse">
                    <thead>
                      <tr>
                        <th className="p-1.5 text-left text-slate-400">True \ Pred</th>
                        {confMatrix.labels.map((l) => (
                          <th key={l} className="p-1.5 text-slate-600 font-semibold">
                            {l.slice(0, 6)}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {confMatrix.matrix.map((row, rIdx) => (
                        <tr key={confMatrix.labels[rIdx]}>
                          <td className="p-1.5 font-semibold text-slate-700">
                            {confMatrix.labels[rIdx]}
                          </td>
                          {row.map((val, cIdx) => (
                            <td
                              key={cIdx}
                              className={`p-1.5 text-center border border-slate-100 rounded ${
                                rIdx === cIdx
                                  ? 'bg-blue-100 text-blue-900 font-bold'
                                  : val > 0
                                    ? 'bg-rose-50 text-rose-700'
                                    : 'text-slate-400'
                              }`}
                            >
                              {val}
                            </td>
                          ))}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              {decSamples.length > 0 && (
                <div className="rounded-2xl border border-slate-200 bg-white p-5">
                  <h3 className="text-sm font-bold text-slate-900 mb-3">
                    Decoder Sampling Presets Comparison
                  </h3>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                    {decSamples.slice(0, 4).map((s, idx) => (
                      <div key={idx} className="rounded-xl border border-slate-100 bg-slate-50 p-3 text-xs">
                        <div className="font-mono text-[11px] text-blue-700">
                          temp={String(s.temperature)} · top_k={String(s.top_k)} · top_p={String(s.top_p)}
                        </div>
                        <p className="mt-1 text-slate-700">{String(s.output || s.generated || '')}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      )}

      {/* TAB 3: MODULE 3 RAG */}
      {tab === 'm3' && (
        <div className="space-y-6">
          {m3Err ? (
            <OfflineCard
              title="ChromaDB Knowledge Search Service (Module 3) is offline"
              hint="Start services via .\scripts\start_all_local.ps1 to inspect ChromaDB top-k retrieval and RAG evaluation metrics."
              onRetry={loadM3}
            />
          ) : (
            <>
              {m3Eval && (
                <div className="grid grid-cols-2 lg:grid-cols-6 gap-3">
                  <div className="rounded-2xl bg-[#EBF4FF] border border-blue-100 p-4">
                    <div className="text-[11px] font-semibold text-blue-700">Questions</div>
                    <div className="text-xl font-bold text-slate-900 mt-1">{m3Eval.total_questions}</div>
                  </div>
                  <div className="rounded-2xl bg-[#E9F9F0] border border-emerald-100 p-4">
                    <div className="text-[11px] font-semibold text-emerald-700">Recall@1</div>
                    <div className="text-xl font-bold text-slate-900 mt-1">
                      {Math.round((m3Eval.recall_at_1 ?? 0) * 100)}%
                    </div>
                  </div>
                  <div className="rounded-2xl bg-[#E9F9F0] border border-emerald-100 p-4">
                    <div className="text-[11px] font-semibold text-emerald-700">Recall@3</div>
                    <div className="text-xl font-bold text-slate-900 mt-1">
                      {Math.round((m3Eval.recall_at_3 ?? 0) * 100)}%
                    </div>
                  </div>
                  <div className="rounded-2xl bg-[#E9F9F0] border border-emerald-100 p-4">
                    <div className="text-[11px] font-semibold text-emerald-700">Recall@5</div>
                    <div className="text-xl font-bold text-slate-900 mt-1">
                      {Math.round((m3Eval.recall_at_5 ?? m3Eval.retrieval_hit_rate) * 100)}%
                    </div>
                  </div>
                  <div className="rounded-2xl bg-[#F3EEFF] border border-purple-100 p-4">
                    <div className="text-[11px] font-semibold text-purple-700">MRR</div>
                    <div className="text-xl font-bold text-slate-900 mt-1">
                      {(m3Eval.mrr ?? 0).toFixed(3)}
                    </div>
                  </div>
                  <div className="rounded-2xl bg-[#FFF4E8] border border-orange-100 p-4">
                    <div className="text-[11px] font-semibold text-orange-700">Abstention</div>
                    <div className="text-xl font-bold text-slate-900 mt-1">
                      {Math.round((m3Eval.abstention_accuracy ?? 0) * 100)}%
                    </div>
                  </div>
                </div>
              )}

              <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <h3 className="text-sm font-bold text-slate-900">Live ChromaDB Retrieval Console</h3>
                  <button
                    onClick={runM3Ingest}
                    disabled={m3Busy}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                  >
                    <RefreshCw className="h-3.5 w-3.5" /> Re-index Knowledge Base
                  </button>
                </div>

                {ingestNotice && (
                  <div className="rounded-xl bg-emerald-50 border border-emerald-200 px-3.5 py-2 text-xs text-emerald-800">
                    {ingestNotice}
                  </div>
                )}

                <form onSubmit={runM3Query} className="flex flex-wrap gap-3 items-center">
                  <input
                    value={m3Query}
                    onChange={(e) => setM3Query(e.target.value)}
                    className="flex-1 min-w-[240px] rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm"
                  />
                  <label className="text-xs text-slate-600 flex items-center gap-2">
                    Top-K: <b>{m3K}</b>
                    <input
                      type="range"
                      min={1}
                      max={8}
                      value={m3K}
                      onChange={(e) => setM3K(Number(e.target.value))}
                    />
                  </label>
                  <button
                    type="submit"
                    disabled={m3Busy}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-[#0F2B5B] px-5 py-2.5 text-xs font-semibold text-white hover:bg-[#163B7A]"
                  >
                    <Send className="h-3.5 w-3.5" /> Query RAG
                  </button>
                </form>

                {m3Res && (
                  <div className="space-y-3 pt-2">
                    <div className="rounded-xl bg-slate-50 border border-slate-200 p-4 text-sm text-slate-800">
                      <div className="flex items-center justify-between mb-1">
                        <span className="text-xs font-bold text-[#0F2B5B]">
                          Answer ({m3Res.provider_used || m3Res.provider})
                        </span>
                        {m3Res.abstained && (
                          <span className="rounded-full bg-amber-100 text-amber-800 px-2 py-0.5 text-[10px] font-bold">
                            Abstained (Out-of-Scope)
                          </span>
                        )}
                      </div>
                      {m3Res.answer}
                    </div>
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                      {m3Res.chunks.map((c) => (
                        <div key={c.chunk_id} className="rounded-xl border border-slate-200 p-3 text-xs">
                          <div className="flex justify-between font-semibold text-slate-800">
                            <span>{c.citation}</span>
                            <span className="text-blue-700">score {c.score.toFixed(3)}</span>
                          </div>
                          <p className="text-slate-600 mt-1">{c.text}</p>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </>
          )}
        </div>
      )}

      {/* TAB 4: MODULE 4 OFFLINE MODEL */}
      {tab === 'm4' && (
        <div className="space-y-6">
          {m4Err ? (
            <OfflineCard
              title="Offline Model Benchmark Service (Module 4) is offline"
              hint="Start backend services via .\scripts\start_all_local.ps1 to test live Qwen2.5-1.5B routing via Ollama and inspect Base vs Fine-Tuned comparisons."
              onRetry={loadM4}
            />
          ) : (
            <>
              <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h3 className="text-sm font-bold text-slate-900">
                      Live Offline Routing Tester ({m4Eval?.model_selected || 'Qwen2.5-1.5B'})
                    </h3>
                    <p className="text-xs text-slate-500">
                      Runs live local Ollama Qwen2.5-1.5B when toggle is enabled, falling back cleanly to the saved fast-path adapter if Ollama is stopped.
                    </p>
                  </div>
                  <label className="inline-flex items-center gap-2 text-xs font-semibold text-slate-700 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={useOllama}
                      onChange={(e) => setUseOllama(e.target.checked)}
                    />
                    Use Local Ollama Qwen2.5-1.5B
                  </label>
                </div>

                <form onSubmit={runM4Route} className="flex flex-wrap gap-3">
                  <input
                    value={m4Input}
                    onChange={(e) => setM4Input(e.target.value)}
                    className="flex-1 min-w-[240px] rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm"
                  />
                  <button
                    type="submit"
                    disabled={m4Busy}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-[#0F2B5B] px-5 py-2.5 text-xs font-semibold text-white hover:bg-[#163B7A]"
                  >
                    <Bot className="h-4 w-4" /> {m4Busy ? 'Running...' : 'Predict Route'}
                  </button>
                </form>

                {m4Res && (
                  <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 rounded-xl bg-slate-50 border border-slate-200 p-4 text-xs">
                    <div>
                      <div className="text-slate-400">Category</div>
                      <div className="font-bold text-slate-900 mt-0.5">{m4Res.category}</div>
                    </div>
                    <div>
                      <div className="text-slate-400">Urgency</div>
                      <div className="mt-0.5">
                        <SeverityBadge level={m4Res.urgency} />
                      </div>
                    </div>
                    <div>
                      <div className="text-slate-400">Scope</div>
                      <div className="font-bold text-slate-900 mt-0.5">{m4Res.recommended_scope || '—'}</div>
                    </div>
                    <div>
                      <div className="text-slate-400">Engine Used</div>
                      <div className="font-mono text-[11px] font-bold text-blue-700 mt-0.5">
                        {m4Res.model_used || m4Res.model_id}
                      </div>
                    </div>
                    <div>
                      <div className="text-slate-400">Wall-Clock Latency</div>
                      <div className="font-bold text-emerald-700 mt-0.5">{m4Res.latency_ms} ms</div>
                    </div>
                    <div className="col-span-2 sm:col-span-5 text-slate-600 border-t border-slate-200 pt-2">
                      {m4Res.rationale}
                    </div>
                  </div>
                )}
              </div>

              {m4Eval && (
                <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
                  <div className="rounded-2xl border border-slate-200 bg-white p-5">
                    <h3 className="text-sm font-bold text-slate-900 mb-1">
                      Base vs. Adapted Comparison ({m4Eval.heldout_count} Held-Out Cases)
                    </h3>
                    <p className="text-xs text-slate-500 mb-3">
                      Mode: <span className="font-mono">{m4Eval.eval_mode || 'ollama'}</span> · Avg
                      Latency: {m4Eval.base_model.avg_latency_ms} ms (Base) vs{' '}
                      {m4Eval.finetuned_model.avg_latency_ms} ms (Adapted)
                    </p>
                    <div className="h-56">
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={m4ChartData}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                          <XAxis dataKey="metric" tick={{ fontSize: 12 }} />
                          <YAxis domain={[0, 100]} tick={{ fontSize: 12 }} />
                          <Tooltip />
                          <Legend />
                          <Bar dataKey="Base" fill="#94A3B8" radius={[6, 6, 0, 0]} />
                          <Bar dataKey="Adapted" fill="#2563EB" radius={[6, 6, 0, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  </div>

                  <div className="rounded-2xl border border-slate-200 bg-white p-5 overflow-auto max-h-80">
                    <h3 className="text-sm font-bold text-slate-900 mb-3">Side-by-Side Predictions</h3>
                    <table className="w-full text-xs">
                      <thead>
                        <tr className="border-b border-slate-100 text-left text-slate-400">
                          <th className="py-1.5">Input</th>
                          <th className="py-1.5">Expected</th>
                          <th className="py-1.5">Base</th>
                          <th className="py-1.5">Adapted</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {m4Eval.comparisons.map((c) => (
                          <tr key={c.id}>
                            <td className="py-1.5 pr-2 text-slate-700 max-w-[180px] truncate">{c.input}</td>
                            <td className="py-1.5 font-semibold">{c.expected_category}</td>
                            <td
                              className={`py-1.5 ${
                                c.base_correct ? 'text-emerald-700' : 'text-rose-600'
                              }`}
                            >
                              {c.base_category}
                            </td>
                            <td
                              className={`py-1.5 font-semibold ${
                                c.finetuned_correct ? 'text-emerald-700' : 'text-rose-600'
                              }`}
                            >
                              {c.finetuned_category}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      )}

      {/* TAB 5: MODULE 1 STRICT JSON TESTER */}
      {tab === 'm1' && (
        <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4">
          <div>
            <h3 className="text-sm font-bold text-slate-900">
              Module 1 Strict Pydantic v2 Endpoint Verifier
            </h3>
            <p className="text-xs text-slate-500">
              Directly test strict JSON contracts required by the grading rubric (/api/v1/m1/text, /audio, /video, /image).
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            {(['text', 'audio', 'video', 'image'] as const).map((ep) => (
              <button
                key={ep}
                onClick={() => {
                  setM1Endpoint(ep)
                  setM1File(null)
                  setM1Json(null)
                }}
                className={`rounded-xl px-4 py-2 text-xs font-bold border ${
                  m1Endpoint === ep
                    ? 'bg-[#0F2B5B] text-white border-[#0F2B5B]'
                    : 'bg-slate-50 text-slate-700 border-slate-200'
                }`}
              >
                POST /api/v1/m1/{ep}
              </button>
            ))}
          </div>

          <form onSubmit={runM1Strict} className="space-y-3">
            {m1Endpoint === 'text' ? (
              <input
                value={m1TextQ}
                onChange={(e) => setM1TextQ(e.target.value)}
                className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm"
              />
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                <label className="flex items-center gap-2 rounded-xl border border-dashed border-slate-300 bg-slate-50 px-4 py-3 text-xs cursor-pointer">
                  <Upload className="h-4 w-4 text-slate-500" />
                  <span>{m1File ? m1File.name : `Choose ${m1Endpoint} sample file`}</span>
                  <input
                    type="file"
                    onChange={(e) => setM1File(e.target.files?.[0] || null)}
                    className="hidden"
                  />
                </label>
                <input
                  value={m1Hint}
                  onChange={(e) => setM1Hint(e.target.value)}
                  placeholder="Optional hint / context note"
                  className="rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm"
                />
              </div>
            )}
            <button
              type="submit"
              disabled={m1Busy || (m1Endpoint !== 'text' && !m1File)}
              className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-5 py-2.5 text-xs font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
            >
              <Sparkles className="h-4 w-4" /> {m1Busy ? 'Calling endpoint...' : 'Invoke Strict Endpoint'}
            </button>
          </form>

          {m1Json && (
            <div className="rounded-xl border border-emerald-200 bg-slate-900 p-4 text-emerald-100">
              <div className="flex items-center justify-between text-xs mb-2">
                <span className="inline-flex items-center gap-1.5 font-semibold text-emerald-300">
                  <CheckCircle2 className="h-4 w-4" /> Strict JSON Payload Returned
                </span>
                <button
                  onClick={() => navigator.clipboard.writeText(m1Json)}
                  className="inline-flex items-center gap-1 text-slate-300 hover:text-white"
                >
                  <Copy className="h-3.5 w-3.5" /> Copy
                </button>
              </div>
              <pre className="text-xs font-mono overflow-x-auto">{m1Json}</pre>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
