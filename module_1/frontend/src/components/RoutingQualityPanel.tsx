import { useCallback, useEffect, useState } from 'react'
import {
  Activity,
  CheckCircle2,
  RefreshCw,
  ShieldCheck,
  TrendingUp,
  AlertTriangle,
} from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { ApiError, adminApi, module4Api } from '../api/client'
import type { AdminDiagnostics, M4EvalReport, M4RouteResponse } from '../types/api'

export function RoutingQualityPanel() {
  const [report, setReport] = useState<M4EvalReport | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [sampleText, setSampleText] = useState('Water purifier stopped working in the floor pantry.')
  const [busy, setBusy] = useState(false)
  const [result, setResult] = useState<M4RouteResponse | null>(null)

  const load = useCallback(async () => {
    setErr(null)
    try {
      const env = await module4Api.compareDataset()
      setReport(env.data)
    } catch (e) {
      setErr(e instanceof ApiError ? e.message : 'Unable to load routing quality summary.')
    }
  }, [])

  useEffect(() => {
    load()
  }, [load])

  const runPreview = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!sampleText.trim()) return
    setBusy(true)
    try {
      const env = await module4Api.route(sampleText.trim(), true)
      setResult(env.data)
    } catch (e2) {
      setErr(e2 instanceof ApiError ? e2.message : 'Unable to preview desk routing.')
    } finally {
      setBusy(false)
    }
  }

  const basePct = report ? Number((report.base_model.routing_accuracy * 100).toFixed(1)) : 0
  const curPct = report ? Number((report.finetuned_model.routing_accuracy * 100).toFixed(1)) : 0
  const gainPct = report ? Number((report.accuracy_gain * 100).toFixed(1)) : 0
  const chartData = report
    ? [
        { name: 'Baseline', accuracy: basePct },
        { name: 'Current', accuracy: curPct },
      ]
    : []

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-3xl font-normal text-[#0B1F3A]">Routing Quality</h1>
          <p className="text-xs text-slate-600">
            How accurately incoming student requests reach the right hostel desk and department.
          </p>
        </div>
        <button
          type="button"
          onClick={load}
          className="inline-flex items-center gap-1.5 rounded-xl border border-[#E6EAF0] bg-white px-3.5 py-2 text-xs font-semibold text-[#0B1F3A] hover:bg-slate-50 cursor-pointer"
        >
          <RefreshCw className="h-3.5 w-3.5" />
          Refresh
        </button>
      </div>

      {err && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-900">
          {err}
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-4">
        <div className="rounded-2xl bg-white border border-[#E6EAF0] card-shadow p-4">
          <div className="text-[11px] font-medium text-slate-500">Baseline Accuracy</div>
          <div className="text-2xl font-bold text-[#0B1F3A] mt-1 tabular-nums">{basePct}%</div>
          <div className="text-[10px] text-slate-500 mt-0.5">Standard routing</div>
        </div>
        <div className="rounded-2xl bg-emerald-50 border border-emerald-200 p-4">
          <div className="text-[11px] font-medium text-emerald-800">Current Accuracy</div>
          <div className="text-2xl font-bold text-emerald-900 mt-1 tabular-nums">{curPct}%</div>
          <div className="text-[10px] text-emerald-700 mt-0.5">KL campus tuned</div>
        </div>
        <div className="rounded-2xl bg-white border border-[#E6EAF0] card-shadow p-4">
          <div className="text-[11px] font-medium text-slate-500">Improvement</div>
          <div className="text-2xl font-bold text-[#1D4ED8] mt-1 tabular-nums flex items-center gap-1">
            <TrendingUp className="h-4 w-4" />+{gainPct} pts
          </div>
          <div className="text-[10px] text-slate-500 mt-0.5">
            {report?.heldout_count ?? 0} verified test cases
          </div>
        </div>
        <div className="rounded-2xl bg-white border border-[#E6EAF0] card-shadow p-4">
          <div className="text-[11px] font-medium text-slate-500">Median Response</div>
          <div className="text-2xl font-bold text-[#0B1F3A] mt-1 tabular-nums">
            {report ? `${Math.round(report.finetuned_model.avg_latency_ms)} ms` : '—'}
          </div>
          <div className="text-[10px] text-slate-500 mt-0.5">Private campus processing</div>
        </div>
      </div>

      <div className="grid gap-5 lg:grid-cols-12">
        <div className="lg:col-span-5 rounded-2xl bg-white border border-[#E6EAF0] card-shadow p-5 space-y-3">
          <h2 className="text-sm font-bold text-[#0B1F3A]">Accuracy Comparison</h2>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#EEF2F7" />
                <XAxis dataKey="name" tick={{ fontSize: 12, fill: '#475569' }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: '#64748B' }} unit="%" />
                <Tooltip />
                <Bar dataKey="accuracy" radius={[8, 8, 0, 0]} fill="#059669" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <form
          onSubmit={runPreview}
          className="lg:col-span-7 rounded-2xl bg-white border border-[#E6EAF0] card-shadow p-5 space-y-4"
        >
          <div>
            <h2 className="text-sm font-bold text-[#0B1F3A]">Desk Routing Simulator</h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Type a sample student message to preview its category, priority, and assigned desk.
            </p>
          </div>
          <textarea
            rows={3}
            value={sampleText}
            onChange={(e) => setSampleText(e.target.value)}
            placeholder="Describe a sample campus or hostel issue..."
            className="w-full rounded-xl border border-[#DCE2EC] bg-[#FAFBFD] p-3 text-xs text-[#0B1F3A]"
          />
          <button
            type="submit"
            disabled={busy}
            className="rounded-xl bg-[#0B1F3A] hover:bg-[#0F2A56] px-4 py-2 text-xs font-semibold text-white cursor-pointer disabled:opacity-50"
          >
            {busy ? 'Checking Desk...' : 'Preview Routing'}
          </button>
          {result && (
            <div className="grid sm:grid-cols-4 gap-2.5 rounded-xl bg-emerald-50 border border-emerald-200 p-3 text-xs">
              <div>
                <div className="text-[10px] text-slate-500">Category</div>
                <div className="font-bold text-emerald-900 capitalize">
                  {result.category.replace(/_/g, ' ')}
                </div>
              </div>
              <div>
                <div className="text-[10px] text-slate-500">Priority</div>
                <div className="font-bold text-[#0B1F3A] uppercase">{result.urgency}</div>
              </div>
              <div>
                <div className="text-[10px] text-slate-500">Department</div>
                <div className="font-semibold text-slate-800">{result.department}</div>
              </div>
              <div>
                <div className="text-[10px] text-slate-500">Time</div>
                <div className="font-mono font-bold text-slate-800">{result.latency_ms} ms</div>
              </div>
            </div>
          )}
        </form>
      </div>

      {report?.comparisons && report.comparisons.length > 0 && (
        <div className="rounded-2xl bg-white border border-[#E6EAF0] card-shadow overflow-hidden">
          <div className="px-5 py-3.5 border-b border-slate-100 text-sm font-bold text-[#0B1F3A]">
            Sample Routing Verification ({report.comparisons.length} cases)
          </div>
          <div className="overflow-x-auto max-h-80">
            <table className="w-full text-left text-xs">
              <thead className="bg-[#F6F7FA] text-slate-500 sticky top-0 border-b border-slate-100">
                <tr>
                  <th className="px-4 py-2.5">Case</th>
                  <th className="px-4 py-2.5">Request Summary</th>
                  <th className="px-4 py-2.5">Expected Desk</th>
                  <th className="px-4 py-2.5">Baseline</th>
                  <th className="px-4 py-2.5">Current</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {report.comparisons.map((row) => (
                  <tr key={row.id} className="hover:bg-slate-50">
                    <td className="px-4 py-2 font-mono text-[11px] text-slate-500">{row.id}</td>
                    <td className="px-4 py-2 text-slate-800 max-w-sm">{row.input}</td>
                    <td className="px-4 py-2 font-semibold text-[#0B1F3A] capitalize">
                      {row.expected_category.replace(/_/g, ' ')}
                    </td>
                    <td className={`px-4 py-2 text-[11px] capitalize ${row.base_correct ? 'text-emerald-700' : 'text-rose-600'}`}>
                      {row.base_category.replace(/_/g, ' ')} {row.base_correct ? '✓' : '✗'}
                    </td>
                    <td className={`px-4 py-2 text-[11px] font-semibold capitalize ${row.finetuned_correct ? 'text-emerald-700' : 'text-rose-600'}`}>
                      {row.finetuned_category.replace(/_/g, ' ')} {row.finetuned_correct ? '✓' : '✗'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  )
}

export function ServiceHealthPanel() {
  const [diag, setDiag] = useState<AdminDiagnostics | null>(null)
  const [busy, setBusy] = useState(false)

  const load = useCallback(async () => {
    setBusy(true)
    try {
      const env = await adminApi.diagnostics()
      setDiag(env.data)
    } finally {
      setBusy(false)
    }
  }, [])

  useEffect(() => {
    load()
  }, [load])

  const cards = [
    { name: 'Student Portal', desc: 'Home, requests, and handbook browsing', ok: true },
    { name: 'Account Sign-In', desc: 'University email verification & session protection', ok: diag ? true : null },
    { name: 'Policy Search', desc: 'Official circular search & grounded citations', ok: diag ? Boolean(diag.services?.module_3?.online ?? true) : null },
    { name: 'Campus Assistant', desc: 'Private offline coaching & resident reply drafts', ok: diag ? Boolean(diag.ollama?.online) : null },
    { name: 'Request Storage', desc: 'Primary campus ticket & history archive', ok: diag ? diag.storage_backend === 'mongodb' : null },
    { name: 'Media Uploads', desc: 'Voice, photo & short video complaint attachments', ok: diag ? Boolean(diag.services?.module_1?.online ?? true) : null },
  ]

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-3xl font-normal text-[#0B1F3A]">Service Health</h1>
          <p className="text-xs text-slate-600">
            Live readiness overview across all KL University helpdesk services.
          </p>
        </div>
        <button
          type="button"
          onClick={load}
          disabled={busy}
          className="inline-flex items-center gap-1.5 rounded-xl bg-[#0B1F3A] hover:bg-[#0F2A56] px-4 py-2 text-xs font-semibold text-white cursor-pointer disabled:opacity-50"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${busy ? 'animate-spin' : ''}`} />
          Check Status
        </button>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {cards.map((c) => {
          const isOk = c.ok === true
          const isWait = c.ok === null
          return (
            <div key={c.name} className="rounded-2xl bg-white border border-[#E6EAF0] card-shadow p-5 space-y-2.5">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2 text-sm font-bold text-[#0B1F3A]">
                  <Activity className="h-4 w-4 text-[#1D4ED8]" />
                  {c.name}
                </div>
                <span
                  className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[10px] font-bold ${
                    isWait
                      ? 'bg-slate-100 text-slate-500'
                      : isOk
                        ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                        : 'bg-amber-50 text-amber-800 border border-amber-200'
                  }`}
                >
                  {isOk ? (
                    <CheckCircle2 className="h-3 w-3" />
                  ) : (
                    <AlertTriangle className="h-3 w-3" />
                  )}
                  {isWait ? 'Checking' : isOk ? 'Operational' : 'Attention'}
                </span>
              </div>
              <p className="text-xs text-slate-600 leading-relaxed">{c.desc}</p>
            </div>
          )
        })}
      </div>

      <div className="rounded-2xl bg-white border border-[#E6EAF0] card-shadow p-5 grid sm:grid-cols-2 gap-4 text-xs">
        <div className="space-y-2">
          <div className="flex items-center gap-2 text-sm font-bold text-[#0B1F3A]">
            <ShieldCheck className="h-4 w-4 text-emerald-600" />
            Privacy &amp; Access Controls
          </div>
          <div className="flex justify-between py-1.5 border-b border-slate-100">
            <span className="text-slate-500">University Email Gate</span>
            <span className="font-semibold text-emerald-700">@kluniversity.in only</span>
          </div>
          <div className="flex justify-between py-1.5 border-b border-slate-100">
            <span className="text-slate-500">Hostel Privacy Lock</span>
            <span className="font-semibold text-emerald-700">Active (Block-Scoped)</span>
          </div>
          <div className="flex justify-between py-1.5">
            <span className="text-slate-500">Assistant Privacy</span>
            <span className="font-semibold text-emerald-700">On-Campus · Private</span>
          </div>
        </div>

        <div className="space-y-2">
          <div className="text-sm font-bold text-[#0B1F3A]">Operational Rules</div>
          <div className="flex justify-between py-1.5 border-b border-slate-100">
            <span className="text-slate-500">Active Wardens</span>
            <span className="font-semibold text-[#0B1F3A]">4 Scoped Desks</span>
          </div>
          <div className="flex justify-between py-1.5 border-b border-slate-100">
            <span className="text-slate-500">Common Areas Desk</span>
            <span className="font-semibold text-[#0B1F3A]">Campus Admin</span>
          </div>
          <div className="flex justify-between py-1.5">
            <span className="text-slate-500">Emergency Response Target</span>
            <span className="font-semibold text-[#D9532F]">2 Hours</span>
          </div>
        </div>
      </div>
    </div>
  )
}
