import React, { useCallback, useEffect, useState } from 'react'
import {
  LayoutDashboard,
  ClipboardList,
  Building2,
  BookOpen,
  Bot,
  Settings,
  AlertCircle,
  Clock,
  CheckCircle2,
  Download,
  Wrench,
  Send,
  Eye,
  EyeOff,
  ArrowRightLeft,
} from 'lucide-react'
import { ApiError, authApi, module1Api, module3Api } from '../api/client'
import { useAuth } from '../context/AuthContext'
import type { CircularItem, DashboardSummary, M3QueryResponse, TicketRecord } from '../types/api'
import { AppShell, type NavItem } from './AppShell'
import { CampusAssistant } from './CampusAssistant'
import { ErrorBoundary } from './ErrorBoundary'
import { SeverityBadge, TicketStatusBadge } from './StatusPill'
import { TicketDrawer } from './TicketDrawer'

type WardenPage = 'dashboard' | 'complaints' | 'management' | 'policy' | 'offline' | 'settings'

export function WardenDashboard() {
  const { session } = useAuth()
  const [page, setPage] = useState<WardenPage>('dashboard')
  const [searchQuery, setSearchQuery] = useState('')
  const [summary, setSummary] = useState<DashboardSummary | null>(null)
  const [tickets, setTickets] = useState<TicketRecord[]>([])
  const [circulars, setCirculars] = useState<CircularItem[]>([])
  const [selectedTicket, setSelectedTicket] = useState<TicketRecord | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)

  const [statusFilter, setStatusFilter] = useState('all')
  const [urgencyFilter, setUrgencyFilter] = useState('all')
  const [onlyReview, setOnlyReview] = useState(false)

  // Block bulletin form
  const [bTitle, setBTitle] = useState('')
  const [bContent, setBContent] = useState('')
  const [bNotice, setBNotice] = useState<string | null>(null)

  // Policy Assistant
  const [ragQ, setRagQ] = useState('')
  const [ragRes, setRagRes] = useState<M3QueryResponse | null>(null)
  const [ragBusy, setRagBusy] = useState(false)

  // Password update
  const [curPw, setCurPw] = useState('')
  const [newPw, setNewPw] = useState('')
  const [showCur, setShowCur] = useState(false)
  const [showNew, setShowNew] = useState(false)
  const [pwMsg, setPwMsg] = useState<string | null>(null)

  const scope = session?.user.assigned_scope || session?.user.hostel_block || 'Hostel-B'
  const isMess = scope === 'Central-Mess'

  const refreshData = useCallback(async () => {
    setLoadError(null)
    const [sumR, tktR, circR] = await Promise.allSettled([
      module1Api.dashboardSummary(),
      module1Api.listTickets({
        status: statusFilter,
        urgency: urgencyFilter,
        needs_review: onlyReview,
        search: searchQuery,
      }),
      module1Api.listCirculars(),
    ])
    const failed: string[] = []
    if (sumR.status === 'fulfilled') setSummary(sumR.value.data)
    else failed.push('summary')
    if (tktR.status === 'fulfilled') setTickets(tktR.value.data.tickets)
    else failed.push('complaints')
    if (circR.status === 'fulfilled') setCirculars(circR.value.data)
    else failed.push('circulars')
    if (failed.length > 0) {
      setLoadError(`Unable to load ${failed.join(', ')}. Ensure backend (:8001) is online.`)
    }
  }, [statusFilter, urgencyFilter, onlyReview, searchQuery])

  useEffect(() => {
    refreshData()
  }, [refreshData])

  const navItems: NavItem[] = [
    { id: 'dashboard', label: 'My Queue', icon: LayoutDashboard },
    { id: 'complaints', label: isMess ? 'Mess Complaints' : 'All Assigned', icon: ClipboardList },
    { id: 'management', label: isMess ? 'Mess Info' : 'Hostel Info', icon: Building2 },
    { id: 'policy', label: 'Policy Q&A', icon: BookOpen, badge: 'Circulars', badgeColor: 'cobalt' },
    { id: 'offline', label: 'Campus Assistant', icon: Bot, badge: 'Offline', badgeColor: 'emerald' },
    { id: 'settings', label: 'Settings', icon: Settings },
  ]

  const kpis = summary?.kpis
  const resPct = kpis?.resolution_rate_pct ?? 0
  const gaugeRadius = 42
  const gaugeCirc = 2 * Math.PI * gaugeRadius
  const gaugeOffset = gaugeCirc * (1 - resPct / 100)

  const handlePostBulletin = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!bTitle.trim() || !bContent.trim()) return
    setBNotice(null)
    try {
      await module1Api.postBulletin({
        id: `BLT-${Date.now().toString().slice(-4)}`,
        title: bTitle.trim(),
        source: `${scope} Warden Notice — ${session?.user.full_name}`,
        category: isMess ? 'mess_food' : 'security',
        target_scope: scope,
        keywords: [scope.toLowerCase(), bTitle.toLowerCase()],
        content: bContent.trim(),
      })
      setBTitle('')
      setBContent('')
      setBNotice(`Published notice for ${scope} students.`)
      await refreshData()
    } catch (err) {
      setBNotice(err instanceof ApiError ? err.message : 'Unable to publish bulletin')
    }
  }

  const handlePolicyLookup = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!ragQ.trim()) return
    setRagBusy(true)
    try {
      const env = await module3Api.query(ragQ.trim(), 5)
      setRagRes(env.data)
    } catch {
      const m1 = await module1Api.askText(ragQ.trim())
      setRagRes({
        answer: m1.data.answer,
        citations: [m1.data.source],
        chunks: [],
        k: 1,
        provider: m1.providerMode,
        chroma_endpoint: 'circular_lookup',
      })
    } finally {
      setRagBusy(false)
    }
  }

  const handleChangePassword = async (e: React.FormEvent) => {
    e.preventDefault()
    setPwMsg(null)
    try {
      await authApi.changePassword(curPw, newPw)
      setCurPw('')
      setNewPw('')
      setPwMsg('Password updated successfully.')
    } catch (err) {
      setPwMsg(err instanceof ApiError ? err.message : 'Password update failed')
    }
  }

  return (
    <AppShell
      brandTitle="Campus Helpdesk"
      brandSubtitle="KL University · Warden"
      navItems={navItems}
      activeNav={page}
      onSelectNav={(id) => setPage(id as WardenPage)}
      searchQuery={searchQuery}
      onSearchChange={setSearchQuery}
      searchPlaceholder="Search block complaints..."
      scopeLabel={scope}
    >
      {loadError && (
        <div className="mb-5 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-800">
          <span className="inline-flex items-center gap-2 font-medium">
            <AlertCircle className="h-4 w-4 text-rose-600 shrink-0" />
            {loadError}
          </span>
          <button
            type="button"
            onClick={() => refreshData()}
            className="rounded-lg bg-white border border-rose-200 px-3 py-1 font-semibold text-rose-700 hover:bg-rose-100 cursor-pointer"
          >
            Retry
          </button>
        </div>
      )}
      {/* ----------------------------------------------------------------- */}
      {/* WARDEN DASHBOARD (Matches Middle Panel of Reference Image B!)     */}
      {/* ----------------------------------------------------------------- */}
      {page === 'dashboard' && (
        <div className="space-y-6">
          <div>
            <h1 className="font-display text-2xl font-bold text-[#0F2B5B]">Warden Dashboard</h1>
            <p className="text-xs text-slate-600">
              {isMess
                ? 'Manage Central Mess food quality, hygiene & sick-tray complaints across all hostels.'
                : `Manage ${scope} issues and track complaints.`}
            </p>
          </div>

          <div className="grid gap-4 lg:grid-cols-12 animate-fade-up">
            {/* 3 Pastel KPI Cards */}
            <div className="lg:col-span-8 grid grid-cols-1 sm:grid-cols-3 gap-4">
              <div className="hover-lift rounded-2xl bg-[#EBF4FF] border border-[#D4E6FF] p-4 flex items-center gap-3.5">
                <div className="h-11 w-11 rounded-full bg-[#2563EB] text-white flex items-center justify-center shrink-0">
                  <AlertCircle className="h-5 w-5" />
                </div>
                <div>
                  <div className="text-xs font-medium text-slate-600">Pending / Open</div>
                  <div className="text-2xl font-bold text-[#14223B] tabular-nums">
                    {kpis?.open_requests ?? 0}
                  </div>
                </div>
              </div>

              <div className="hover-lift rounded-2xl bg-[#E9F9F0] border border-[#CBEED9] p-4 flex items-center gap-3.5">
                <div className="h-11 w-11 rounded-full bg-[#16A34A] text-white flex items-center justify-center shrink-0">
                  <Clock className="h-5 w-5" />
                </div>
                <div>
                  <div className="text-xs font-medium text-slate-600">In Progress</div>
                  <div className="text-2xl font-bold text-[#14223B] tabular-nums">
                    {kpis?.in_progress ?? 0}
                  </div>
                </div>
              </div>

              <div className="hover-lift rounded-2xl bg-[#F3EEFF] border border-[#E2D6FE] p-4 flex items-center gap-3.5">
                <div className="h-11 w-11 rounded-full bg-[#7C3AED] text-white flex items-center justify-center shrink-0">
                  <CheckCircle2 className="h-5 w-5" />
                </div>
                <div>
                  <div className="text-xs font-medium text-slate-600">Resolved</div>
                  <div className="text-2xl font-bold text-[#14223B] tabular-nums">
                    {kpis?.resolved ?? 0}
                  </div>
                </div>
              </div>
            </div>

            {/* Scope Banner Card (Green highlight matching Reference Image B) */}
            <div className="lg:col-span-4 rounded-2xl bg-gradient-to-r from-[#E8F8EF] to-[#DCFCE7] border border-[#BBEAD0] p-5 flex items-center justify-between">
              <div className="flex items-center gap-3">
                <div className="h-10 w-10 rounded-full bg-[#16A34A] text-white flex items-center justify-center shrink-0">
                  <CheckCircle2 className="h-5 w-5" />
                </div>
                <div>
                  <div className="text-base font-bold text-[#0F2B5B]">{scope}</div>
                  <div className="text-xs text-emerald-800">
                    {isMess ? 'You are managing Central Dining & Hygiene' : 'You are managing this hostel'}
                  </div>
                </div>
              </div>
              <Building2 className="h-10 w-10 text-emerald-600/35 shrink-0" />
            </div>
          </div>

          <div className="grid gap-6 lg:grid-cols-12">
            {/* Recent Complaints Table */}
            <div className="lg:col-span-8 rounded-2xl bg-white border border-[#E5ECF6] card-shadow overflow-hidden">
              <div className="px-5 py-4 border-b border-[#EEF2F7] flex items-center justify-between">
                <h2 className="text-sm font-bold text-[#0F2B5B]">Recent Complaints</h2>
                <button
                  type="button"
                  onClick={() => setPage('complaints')}
                  className="text-xs font-semibold text-blue-700 hover:underline cursor-pointer"
                >
                  View All →
                </button>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="bg-[#F8FAFC] text-slate-500 border-b border-[#EEF2F7]">
                    <tr>
                      <th className="px-4 py-3 font-semibold">#</th>
                      <th className="px-4 py-3 font-semibold">Issue</th>
                      <th className="px-4 py-3 font-semibold">Location</th>
                      <th className="px-4 py-3 font-semibold">Status</th>
                      <th className="px-4 py-3 font-semibold">Date</th>
                      <th className="px-4 py-3 font-semibold">Actions</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#EEF2F7]">
                    {tickets.slice(0, 6).map((t) => (
                      <tr key={t.ticket_id} className="hover:bg-[#F8FAFF]">
                        <td className="px-4 py-3 font-mono font-bold text-[#0F2B5B]">
                          #{t.ticket_id}
                        </td>
                        <td className="px-4 py-3 font-medium text-slate-900 max-w-[240px]">
                          <div className="truncate">{t.title}</div>
                          {t.location_override_used && (
                            <span className="mt-0.5 inline-flex items-center rounded-full bg-amber-100 border border-amber-300 px-2 py-0.5 text-[9px] font-semibold text-amber-900">
                              Override: misheard {t.detected_text_block || 'other block'}
                            </span>
                          )}
                        </td>
                        <td className="px-4 py-3 text-slate-600">
                          {t.location_detail || t.assigned_scope}
                        </td>
                        <td className="px-4 py-3">
                          <TicketStatusBadge status={t.status} />
                        </td>
                        <td className="px-4 py-3 text-slate-500">
                          {new Date(t.created_at).toLocaleDateString()}
                        </td>
                        <td className="px-4 py-3">
                          <button
                            type="button"
                            onClick={() => setSelectedTicket(t)}
                            className="rounded-lg bg-[#0F2B5B] px-3 py-1 text-[11px] font-semibold text-white hover:bg-[#173E7E] cursor-pointer"
                          >
                            View
                          </button>
                        </td>
                      </tr>
                    ))}
                    {tickets.length === 0 && (
                      <tr>
                        <td colSpan={6} className="px-4 py-8 text-center text-slate-500">
                          No active complaints in {scope}.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>

            {/* Right Column: Quick Actions + Hostel Stats Gauge */}
            <div className="lg:col-span-4 space-y-6">
              <div className="rounded-2xl bg-white border border-[#E5ECF6] card-shadow p-5 space-y-2.5">
                <h3 className="text-sm font-bold text-[#0F2B5B] mb-2">Quick Actions</h3>
                <button
                  type="button"
                  onClick={() => {
                    if (tickets[0]) setSelectedTicket(tickets[0])
                    else setPage('complaints')
                  }}
                  className="w-full flex items-center gap-2.5 rounded-xl bg-[#F4F8FF] border border-blue-100 px-4 py-2.5 text-xs font-semibold text-[#0F2B5B] hover:bg-blue-50 cursor-pointer"
                >
                  <Wrench className="h-4 w-4 text-blue-600" />
                  Update Latest Complaint
                </button>
                <button
                  type="button"
                  onClick={() => setPage('management')}
                  className="w-full flex items-center gap-2.5 rounded-xl bg-[#F8FAFC] border border-slate-200 px-4 py-2.5 text-xs font-semibold text-slate-700 hover:bg-slate-100 cursor-pointer"
                >
                  <Building2 className="h-4 w-4 text-[#0F2B5B]" />
                  {isMess ? 'View Mess Info & Notices' : 'View Hostel Info & Notices'}
                </button>
                <button
                  type="button"
                  onClick={() => {
                    if (tickets[0]) setSelectedTicket(tickets[0])
                  }}
                  className="w-full flex items-center gap-2.5 rounded-xl bg-[#F8FAFC] border border-slate-200 px-4 py-2.5 text-xs font-semibold text-slate-700 hover:bg-slate-100 cursor-pointer"
                >
                  <ArrowRightLeft className="h-4 w-4 text-amber-600" />
                  Escalate / Transfer to Admin Desk
                </button>
              </div>

              <div className="rounded-2xl bg-white border border-[#E5ECF6] card-shadow p-5 flex flex-col items-center text-center">
                <h3 className="text-sm font-bold text-[#0F2B5B] self-start mb-3">
                  {isMess ? 'Mess Stats' : 'Hostel Stats'}
                </h3>
                <div className="relative h-28 w-28 flex items-center justify-center">
                  <svg className="h-28 w-28 -rotate-90" viewBox="0 0 100 100">
                    <circle
                      cx="50"
                      cy="50"
                      r={gaugeRadius}
                      fill="none"
                      stroke="#E2E8F0"
                      strokeWidth="10"
                    />
                    <circle
                      cx="50"
                      cy="50"
                      r={gaugeRadius}
                      fill="none"
                      stroke="#16A34A"
                      strokeWidth="10"
                      strokeLinecap="round"
                      strokeDasharray={gaugeCirc}
                      strokeDashoffset={gaugeOffset}
                      className="transition-[stroke-dashoffset] duration-700 ease-out"
                    />
                  </svg>
                  <span className="absolute text-xl font-bold text-[#0F2B5B] tabular-nums">
                    {resPct}%
                  </span>
                </div>
                <div className="mt-2 text-xs font-semibold text-slate-700">Issues Resolved</div>
                <div className="text-[11px] text-slate-500">
                  {kpis?.resolved ?? 0} of {kpis?.total_complaints ?? 0} scoped tickets
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* ----------------------------------------------------------------- */}
      {/* WARDEN COMPLAINTS QUEUE + CSV EXPORT                              */}
      {/* ----------------------------------------------------------------- */}
      {page === 'complaints' && (
        <div className="space-y-4">
          <div className="rounded-2xl bg-white border border-[#E5ECF6] card-shadow p-4 flex flex-wrap items-center justify-between gap-3">
            <h1 className="font-display text-xl font-bold text-[#0F2B5B]">
              {scope} Complaints ({tickets.length})
            </h1>
            <div className="flex flex-wrap items-center gap-2">
              <select
                value={statusFilter}
                onChange={(e) => setStatusFilter(e.target.value)}
                className="rounded-xl border border-[#DCE4F0] bg-[#FAFBFD] px-3 py-1.5 text-xs"
              >
                <option value="all">All Statuses</option>
                <option value="open">Pending</option>
                <option value="assigned">Assigned</option>
                <option value="in_progress">In Progress</option>
                <option value="resolved">Resolved</option>
              </select>
              <select
                value={urgencyFilter}
                onChange={(e) => setUrgencyFilter(e.target.value)}
                className="rounded-xl border border-[#DCE4F0] bg-[#FAFBFD] px-3 py-1.5 text-xs"
              >
                <option value="all">All Priorities</option>
                <option value="critical">Critical</option>
                <option value="high">High</option>
                <option value="medium">Medium</option>
                <option value="low">Low</option>
              </select>
              <label className="inline-flex items-center gap-1.5 rounded-xl border border-[#DCE4F0] px-3 py-1.5 text-xs cursor-pointer">
                <input
                  type="checkbox"
                  checked={onlyReview}
                  onChange={(e) => setOnlyReview(e.target.checked)}
                />
                Needs Review
              </label>
              <button
                type="button"
                onClick={() => module1Api.downloadCsv()}
                className="inline-flex items-center gap-1.5 rounded-xl bg-[#0F2B5B] px-3.5 py-1.5 text-xs font-semibold text-white cursor-pointer"
              >
                <Download className="h-3.5 w-3.5" />
                Export CSV
              </button>
            </div>
          </div>

          <div className="rounded-2xl bg-white border border-[#E5ECF6] card-shadow overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-[#F8FAFC] text-slate-500 border-b border-[#EEF2F7]">
                  <tr>
                    <th className="px-4 py-3 font-semibold">Ticket ID</th>
                    <th className="px-4 py-3 font-semibold">Issue</th>
                    <th className="px-4 py-3 font-semibold">Student</th>
                    <th className="px-4 py-3 font-semibold">Priority</th>
                    <th className="px-4 py-3 font-semibold">Status</th>
                    <th className="px-4 py-3 font-semibold">Technician</th>
                    <th className="px-4 py-3 font-semibold">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EEF2F7]">
                  {tickets.map((t) => (
                    <tr key={t.ticket_id} className="hover:bg-[#F8FAFF]">
                      <td className="px-4 py-3 font-mono font-bold text-[#0F2B5B]">
                        #{t.ticket_id}
                      </td>
                      <td className="px-4 py-3 font-medium text-slate-900">
                        {t.title}
                        {t.is_overdue && (
                          <span className="ml-2 rounded bg-rose-100 px-1.5 py-0.5 text-[10px] font-bold text-rose-700">
                            OVERDUE
                          </span>
                        )}
                      </td>
                      <td className="px-4 py-3 text-slate-600">{t.owner_name}</td>
                      <td className="px-4 py-3">
                        <SeverityBadge level={t.urgency} />
                      </td>
                      <td className="px-4 py-3">
                        <TicketStatusBadge status={t.status} />
                      </td>
                      <td className="px-4 py-3 text-slate-600">
                        {t.assigned_technician || 'Unassigned'}
                      </td>
                      <td className="px-4 py-3">
                        <button
                          type="button"
                          onClick={() => setSelectedTicket(t)}
                          className="rounded-lg bg-[#0F2B5B] px-3 py-1 text-[11px] font-semibold text-white cursor-pointer"
                        >
                          Manage
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* ----------------------------------------------------------------- */}
      {/* HOSTEL / MESS MANAGEMENT + BLOCK BULLETINS                        */}
      {/* ----------------------------------------------------------------- */}
      {page === 'management' && (
        <div className="grid gap-6 lg:grid-cols-12">
          <div className="lg:col-span-6 rounded-2xl bg-white border border-[#E5ECF6] card-shadow p-6 space-y-4">
            <h2 className="font-display text-xl font-bold text-[#0F2B5B]">
              Post Notice to {scope} Bulletin
            </h2>
            <p className="text-xs text-slate-600">
              Students in {scope} will see this notice immediately in their Campus Bulletin card.
            </p>
            <form onSubmit={handlePostBulletin} className="space-y-3">
              <input
                type="text"
                required
                value={bTitle}
                onChange={(e) => setBTitle(e.target.value)}
                placeholder="Notice title (e.g., Overhead tank cleaning 6-8 PM)"
                className="w-full rounded-xl border border-[#DCE4F0] bg-[#FAFBFD] px-3.5 py-2 text-xs"
              />
              <textarea
                rows={3}
                required
                value={bContent}
                onChange={(e) => setBContent(e.target.value)}
                placeholder="Notice details..."
                className="w-full rounded-xl border border-[#DCE4F0] bg-[#FAFBFD] p-3 text-xs"
              />
              {bNotice && (
                <div className="rounded-xl bg-emerald-50 border border-emerald-200 px-3 py-2 text-xs text-emerald-700">
                  {bNotice}
                </div>
              )}
              <button
                type="submit"
                className="rounded-xl bg-[#0F2B5B] px-4 py-2 text-xs font-semibold text-white cursor-pointer"
              >
                Publish {scope} Bulletin
              </button>
            </form>
          </div>

          <div className="lg:col-span-6 rounded-2xl bg-white border border-[#E5ECF6] card-shadow p-6 space-y-3">
            <h2 className="font-display text-xl font-bold text-[#0F2B5B]">
              {scope} Overview &amp; Active Circulars
            </h2>
            <div className="grid grid-cols-2 gap-3 text-xs">
              <div className="rounded-xl bg-[#F8FAFC] border border-slate-200 p-3">
                <div className="text-slate-500">Registered Residents</div>
                <div className="mt-1 text-xl font-bold text-[#0F2B5B]">
                  {kpis?.scope_students ?? 0}
                </div>
              </div>
              <div className="rounded-xl bg-[#F8FAFC] border border-slate-200 p-3">
                <div className="text-slate-500">SLA Overdue Tickets</div>
                <div className="mt-1 text-xl font-bold text-rose-600">
                  {kpis?.overdue ?? 0}
                </div>
              </div>
            </div>
            <div className="space-y-2 max-h-60 overflow-y-auto pt-2">
              {circulars.map((c) => (
                <div key={c.id} className="rounded-xl bg-[#FAFBFD] border border-slate-200 p-3 text-xs">
                  <div className="font-bold text-[#0F2B5B]">
                    {c.id} · {c.title}
                  </div>
                  <p className="mt-1 text-slate-600">{c.content}</p>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* POLICY Q&A                                                        */}
      {page === 'policy' && (
        <ErrorBoundary sectionName="Policy Q&A" onGoHome={() => setPage('dashboard')}>
          <div className="max-w-3xl rounded-2xl bg-white border border-[#E6EAF0] card-shadow p-6 space-y-4">
            <h2 className="font-display text-2xl font-normal text-[#0B1F3A]">
              Policy &amp; Guidelines Lookup
            </h2>
            <form onSubmit={handlePolicyLookup} className="flex gap-2">
              <input
                type="text"
                value={ragQ}
                onChange={(e) => setRagQ(e.target.value)}
                placeholder="Check response targets, mess rebate rules, late gate passes..."
                className="flex-1 rounded-xl border border-[#DCE2EC] bg-[#FAFBFD] px-3.5 py-2 text-xs"
              />
              <button
                type="submit"
                disabled={ragBusy}
                className="inline-flex items-center gap-1.5 rounded-xl bg-[#0B1F3A] px-4 py-2 text-xs font-semibold text-white cursor-pointer"
              >
                <Send className="h-3.5 w-3.5" />
                {ragBusy ? 'Checking...' : 'Lookup'}
              </button>
            </form>
            {ragRes && (
              <div className="rounded-xl bg-[#FAFBFD] border border-slate-200 p-4 space-y-2 text-xs">
                <p className="text-slate-800 leading-relaxed">{ragRes.answer}</p>
                <div className="flex flex-wrap gap-1.5">
                  {ragRes.citations.map((c) => (
                    <span
                      key={c}
                      className="rounded-full bg-blue-50 border border-blue-200 px-2.5 py-0.5 text-[10px] font-semibold text-[#0B1F3A]"
                    >
                      {c}
                    </span>
                  ))}
                </div>
                {ragRes.chunks.length > 0 && (
                  <details open className="mt-2 rounded-lg border border-slate-200 bg-white p-2.5">
                    <summary className="cursor-pointer font-semibold text-[#0B1F3A] text-[11px]">
                      Referenced Official Sources ({ragRes.chunks.length})
                    </summary>
                    <div className="mt-2 space-y-1.5">
                      {ragRes.chunks.map((ch) => (
                        <div key={ch.chunk_id} className="rounded bg-[#F8FAFC] p-2 border border-slate-100">
                          <div className="font-semibold text-[#0B1F3A] text-[10px]">
                            {ch.citation} · {Math.round(Math.min(1, Math.max(0, ch.score)) * 100)}% match
                          </div>
                          <p className="mt-0.5 text-slate-600 text-[11px]">{ch.text}</p>
                        </div>
                      ))}
                    </div>
                  </details>
                )}
              </div>
            )}
          </div>
        </ErrorBoundary>
      )}

      {/* ----------------------------------------------------------------- */}
      {/* SETTINGS                                                          */}
      {/* ----------------------------------------------------------------- */}
      {page === 'settings' && (
        <div className="max-w-xl rounded-2xl bg-white border border-[#E5ECF6] card-shadow p-6 space-y-4">
          <h2 className="font-display text-xl font-bold text-[#0F2B5B]">Warden Profile &amp; Security</h2>
          <div className="rounded-xl bg-[#F8FAFC] border border-slate-200 p-4 text-xs space-y-1">
            <div>
              <strong>Name:</strong> {session?.user.full_name}
            </div>
            <div>
              <strong>Assigned Scope:</strong> {scope} (managed by Admin)
            </div>
            <div>
              <strong>Email:</strong> {session?.user.email}
            </div>
          </div>

          <form onSubmit={handleChangePassword} className="space-y-3 pt-2">
            <div className="text-xs font-bold text-slate-800">Change Password</div>
            <div className="relative">
              <input
                type={showCur ? 'text' : 'password'}
                required
                value={curPw}
                onChange={(e) => setCurPw(e.target.value)}
                placeholder="Current password"
                className="w-full rounded-xl border border-[#DCE4F0] px-3.5 py-2 pr-10 text-xs"
              />
              <button
                type="button"
                onClick={() => setShowCur((p) => !p)}
                className="absolute inset-y-0 right-0 px-3 text-slate-400"
              >
                {showCur ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
            <div className="relative">
              <input
                type={showNew ? 'text' : 'password'}
                required
                minLength={8}
                value={newPw}
                onChange={(e) => setNewPw(e.target.value)}
                placeholder="New password (8+ chars)"
                className="w-full rounded-xl border border-[#DCE4F0] px-3.5 py-2 pr-10 text-xs"
              />
              <button
                type="button"
                onClick={() => setShowNew((p) => !p)}
                className="absolute inset-y-0 right-0 px-3 text-slate-400"
              >
                {showNew ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </div>
            {pwMsg && <p className="text-xs text-blue-700">{pwMsg}</p>}
            <button
              type="submit"
              className="rounded-xl bg-[#0F2B5B] px-4 py-2 text-xs font-semibold text-white cursor-pointer"
            >
              Update Password
            </button>
          </form>
        </div>
      )}

      {page === 'offline' && (
        <ErrorBoundary sectionName="Campus Assistant" onGoHome={() => setPage('dashboard')}>
          <CampusAssistant onOpenPolicyQa={() => setPage('policy')} />
        </ErrorBoundary>
      )}

      <TicketDrawer
        ticket={selectedTicket}
        onClose={() => setSelectedTicket(null)}
        onUpdated={(u) => {
          setSelectedTicket(u)
          refreshData()
        }}
      />
    </AppShell>
  )
}
