import React, { useCallback, useEffect, useState } from 'react'
import {
  LayoutDashboard,
  Users,
  ShieldCheck,
  ClipboardList,
  BookOpen,
  Bot,
  Cpu,
  Settings,
  UserPlus,
  BarChart3,
  ScrollText,
  CheckCircle2,
  AlertCircle,
  Download,
  RefreshCw,
  Trash2,
  Plus,
  Building2,
  Lock,
} from 'lucide-react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { ApiError, adminApi, module1Api, module3Api } from '../api/client'
import type {
  AdminDiagnostics,
  AllowlistEntry,
  CircularItem,
  DashboardSummary,
  TicketEventRecord,
  TicketRecord,
  UserPublic,
} from '../types/api'
import { AIModulesHub } from './AIModulesHub'
import { AppShell, type NavItem } from './AppShell'
import { OfflineAIAssistant } from './OfflineAIAssistant'
import { SeverityBadge, TicketStatusBadge } from './StatusPill'
import { TicketDrawer } from './TicketDrawer'

type AdminPage =
  | 'dashboard'
  | 'students'
  | 'wardens'
  | 'complaints'
  | 'circulars'
  | 'offline'
  | 'ai'
  | 'settings'

export function AdminDashboard() {
  const [page, setPage] = useState<AdminPage>('dashboard')
  const [searchQuery, setSearchQuery] = useState('')
  const [evaluatorMode, setEvaluatorMode] = useState(false)

  const [summary, setSummary] = useState<DashboardSummary | null>(null)
  const [users, setUsers] = useState<UserPublic[]>([])
  const [allowlist, setAllowlist] = useState<AllowlistEntry[]>([])
  const [tickets, setTickets] = useState<TicketRecord[]>([])
  const [circulars, setCirculars] = useState<CircularItem[]>([])
  const [auditEvents, setAuditEvents] = useState<TicketEventRecord[]>([])
  const [diag, setDiag] = useState<AdminDiagnostics | null>(null)
  const [selectedTicket, setSelectedTicket] = useState<TicketRecord | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)

  // Filters
  const [studentHostel, setStudentHostel] = useState('all')
  const [scopeFilter, setScopeFilter] = useState('all')
  const [statusFilter, setStatusFilter] = useState('all')
  const [urgencyFilter, setUrgencyFilter] = useState('all')
  const [chartMode, setChartMode] = useState<'week' | 'blocks'>('week')

  // Provision Staff Modal
  const [showAddStaff, setShowAddStaff] = useState(false)
  const [staffName, setStaffName] = useState('')
  const [staffEmail, setStaffEmail] = useState('')
  const [staffPass, setStaffPass] = useState('')
  const [staffRole, setStaffRole] = useState<'warden'>('warden')
  const [staffScope, setStaffScope] = useState<
    'Hostel-A' | 'Hostel-B' | 'Hostel-C' | 'Central-Mess' | 'Campus-Common'
  >('Hostel-A')
  const [staffNotice, setStaffNotice] = useState<string | null>(null)

  // Allowlist form
  const [alEmail, setAlEmail] = useState('')
  const [alName, setAlName] = useState('')
  const [alHostel, setAlHostel] = useState('Hostel-B')
  const [alRoll, setAlRoll] = useState('')

  // Circular form
  const [cId, setCId] = useState('')
  const [cTitle, setCTitle] = useState('')
  const [cSource, setCSource] = useState('')
  const [cCategory, setCCategory] = useState('general_inquiry')
  const [cScope, setCScope] = useState('All')
  const [cKeywords, setCKeywords] = useState('')
  const [cContent, setCContent] = useState('')
  const [reindexMsg, setReindexMsg] = useState<string | null>(null)

  const refreshAll = useCallback(async () => {
    setLoadError(null)
    const [sumR, usrR, alR, tktR, cirR, audR, diagR] = await Promise.allSettled([
      module1Api.dashboardSummary(),
      adminApi.listUsers(),
      adminApi.listAllowlist(),
      module1Api.listTickets({
        scope: scopeFilter,
        status: statusFilter,
        urgency: urgencyFilter,
        search: searchQuery,
      }),
      adminApi.listCirculars(),
      adminApi.listAuditEvents(100),
      adminApi.diagnostics(),
    ])
    const errors: string[] = []
    if (sumR.status === 'fulfilled') setSummary(sumR.value.data)
    else errors.push('Dashboard summary')
    if (usrR.status === 'fulfilled') setUsers(usrR.value.data)
    else errors.push('Users registry')
    if (alR.status === 'fulfilled') setAllowlist(alR.value.data)
    else errors.push('Student allowlist')
    if (tktR.status === 'fulfilled') setTickets(tktR.value.data.tickets)
    else errors.push('Tickets queue')
    if (cirR.status === 'fulfilled') setCirculars(cirR.value.data)
    else errors.push('Circulars')
    if (audR.status === 'fulfilled') setAuditEvents(audR.value.data)
    else errors.push('Audit events')
    if (diagR.status === 'fulfilled') setDiag(diagR.value.data)
    if (errors.length > 0) {
      setLoadError(`Unable to load: ${errors.join(', ')}. Ensure backend services (:8000, :8001) are running.`)
    }
  }, [scopeFilter, statusFilter, urgencyFilter, searchQuery])

  useEffect(() => {
    refreshAll()
  }, [refreshAll])

  const navItems: NavItem[] = [
    { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
    { id: 'students', label: 'Manage Students', icon: Users },
    { id: 'wardens', label: 'Manage Wardens', icon: ShieldCheck },
    { id: 'complaints', label: 'Campus Desk & Complaints', icon: ClipboardList },
    { id: 'circulars', label: 'Circulars & Bulletin', icon: BookOpen },
    { id: 'offline', label: 'Offline AI Bot', icon: Bot, badge: 'M4 · Local', badgeColor: 'emerald' },
    { id: 'ai', label: 'AI Modules', icon: Cpu, badge: 'M1–M4', badgeColor: 'cobalt' },
    { id: 'settings', label: 'System Settings', icon: Settings },
  ]

  const students = users.filter((u) => u.role === 'student')
  const staff = users.filter((u) => u.role === 'warden')
  const kpis = summary?.kpis

  const handleToggleUser = async (user: UserPublic) => {
    await adminApi.setUserActive(user.user_id, !user.is_active)
    await refreshAll()
  }

  const handleAddStaff = async (e: React.FormEvent) => {
    e.preventDefault()
    setStaffNotice(null)
    try {
      await adminApi.provisionWarden({
        email: staffEmail.trim(),
        password: staffPass,
        full_name: staffName.trim(),
        hostel_block: staffScope === 'Campus-Common' ? 'Hostel-A' : staffScope,
      })
      setShowAddStaff(false)
      setStaffName('')
      setStaffEmail('')
      setStaffPass('')
      setStaffNotice('Staff account provisioned cleanly.')
      await refreshAll()
    } catch (err) {
      setStaffNotice(err instanceof ApiError ? err.message : 'Unable to add staff account')
    }
  }

  const handleAddAllowlist = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!alEmail.trim() || !alName.trim()) return
    await adminApi.upsertAllowlist({
      email: alEmail.trim(),
      full_name: alName.trim(),
      hostel_block: alHostel,
      roll_number: alRoll.trim() || undefined,
      active: true,
    })
    setAlEmail('')
    setAlName('')
    setAlRoll('')
    await refreshAll()
  }

  const handleSaveCircular = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!cTitle.trim() || !cContent.trim()) return
    const id = cId.trim() || `CIR-${Date.now().toString().slice(-5)}`
    await adminApi.upsertCircular({
      id,
      title: cTitle.trim(),
      source: cSource.trim() || `Circular ${id} — KL University`,
      category: cCategory,
      target_scope: cScope,
      keywords: cKeywords
        .split(',')
        .map((s) => s.trim())
        .filter(Boolean),
      content: cContent.trim(),
    })
    setCId('')
    setCTitle('')
    setCSource('')
    setCKeywords('')
    setCContent('')
    await refreshAll()
  }

  const handleReindexRag = async () => {
    setReindexMsg('Re-indexing ChromaDB...')
    try {
      const env = await module3Api.ingest(400, 60)
      setReindexMsg(`ChromaDB synced cleanly: ${JSON.stringify(env.data)}`)
    } catch (err) {
      setReindexMsg(
        err instanceof ApiError
          ? err.message
          : 'Knowledge Search service (:8003) offline — run start_all_local.ps1 to re-index.',
      )
    }
  }

  return (
    <AppShell
      brandTitle="Campus Helpdesk"
      brandSubtitle="KL University · Admin"
      navItems={navItems}
      activeNav={page}
      onSelectNav={(id) => setPage(id as AdminPage)}
      searchQuery={searchQuery}
      onSearchChange={setSearchQuery}
      searchPlaceholder="Search anything across hostels, users, tickets..."
      scopeLabel="All Blocks"
      evaluatorMode={evaluatorMode}
      onToggleEvaluatorMode={() => setEvaluatorMode((v) => !v)}
    >
      {loadError && (
        <div className="mb-5 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-800">
          <span className="inline-flex items-center gap-2 font-medium">
            <AlertCircle className="h-4 w-4 text-rose-600 shrink-0" />
            {loadError}
          </span>
          <button
            type="button"
            onClick={() => refreshAll()}
            className="inline-flex items-center gap-1 rounded-lg bg-white border border-rose-200 px-3 py-1 font-semibold text-rose-700 hover:bg-rose-100 cursor-pointer"
          >
            <RefreshCw className="h-3 w-3" /> Retry
          </button>
        </div>
      )}

      {/* DASHBOARD */}
      {page === 'dashboard' && (
        <div className="space-y-6">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">Admin Dashboard</h1>
            <p className="text-sm text-slate-500 mt-0.5">
              Welcome back, Admin! Here&apos;s what&apos;s happening across KL University today.
            </p>
          </div>

          <div className="grid grid-cols-1 xl:grid-cols-12 gap-5 items-stretch animate-fade-up">
            {/* 4 Pastel KPI Cards */}
            <div className="xl:col-span-7 grid grid-cols-2 sm:grid-cols-4 gap-4">
              <div className="hover-lift rounded-2xl bg-[#EBF4FF] border border-blue-100 p-4 flex flex-col justify-between">
                <div className="flex items-center gap-2 text-xs font-semibold text-blue-700">
                  <span className="h-8 w-8 rounded-full bg-blue-600 text-white flex items-center justify-center">
                    <Users className="h-4 w-4" />
                  </span>
                  Total Students
                </div>
                <div className="text-3xl font-bold text-slate-900 mt-3">
                  {kpis?.total_students ?? students.length}
                </div>
              </div>

              <div className="hover-lift rounded-2xl bg-[#F3EEFF] border border-purple-100 p-4 flex flex-col justify-between">
                <div className="flex items-center gap-2 text-xs font-semibold text-purple-700">
                  <span className="h-8 w-8 rounded-full bg-purple-600 text-white flex items-center justify-center">
                    <ShieldCheck className="h-4 w-4" />
                  </span>
                  Total Wardens
                </div>
                <div className="text-3xl font-bold text-slate-900 mt-3">
                  {kpis?.total_wardens ?? 4}
                </div>
              </div>

              <div className="hover-lift rounded-2xl bg-[#E9F9F0] border border-emerald-100 p-4 flex flex-col justify-between">
                <div className="flex items-center gap-2 text-xs font-semibold text-emerald-700">
                  <span className="h-8 w-8 rounded-full bg-emerald-600 text-white flex items-center justify-center">
                    <ClipboardList className="h-4 w-4" />
                  </span>
                  Total Complaints
                </div>
                <div className="text-3xl font-bold text-slate-900 mt-3">
                  {kpis?.total_complaints ?? tickets.length}
                </div>
              </div>

              <div className="hover-lift rounded-2xl bg-[#FFF4E8] border border-orange-100 p-4 flex flex-col justify-between">
                <div className="flex items-center gap-2 text-xs font-semibold text-orange-700">
                  <span className="h-8 w-8 rounded-full bg-orange-500 text-white flex items-center justify-center">
                    <CheckCircle2 className="h-4 w-4" />
                  </span>
                  Resolved
                </div>
                <div className="text-3xl font-bold text-slate-900 mt-3">
                  {kpis?.resolved ?? 0}
                </div>
              </div>
            </div>

            {/* Quick Actions Card */}
            <div className="xl:col-span-5 rounded-2xl bg-white border border-slate-200 p-4 shadow-sm">
              <div className="text-sm font-bold text-slate-900 mb-3">Quick Actions</div>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
                <button
                  onClick={() => {
                    setPage('wardens')
                    setShowAddStaff(true)
                  }}
                  className="rounded-xl bg-[#EBF4FF] hover:bg-blue-100 p-3 text-center transition"
                >
                  <UserPlus className="h-5 w-5 text-blue-700 mx-auto" />
                  <div className="mt-1.5 text-[11px] font-bold text-slate-800">Add Warden</div>
                </button>
                <button
                  onClick={() => setPage('ai')}
                  className="rounded-xl bg-[#F3EEFF] hover:bg-purple-100 p-3 text-center transition"
                >
                  <BarChart3 className="h-5 w-5 text-purple-700 mx-auto" />
                  <div className="mt-1.5 text-[11px] font-bold text-slate-800">AI Modules</div>
                </button>
                <button
                  onClick={() => setPage('students')}
                  className="rounded-xl bg-[#E9F9F0] hover:bg-emerald-100 p-3 text-center transition"
                >
                  <Users className="h-5 w-5 text-emerald-700 mx-auto" />
                  <div className="mt-1.5 text-[11px] font-bold text-slate-800">Manage Students</div>
                </button>
                <button
                  onClick={() => setPage('settings')}
                  className="rounded-xl bg-[#FFF4E8] hover:bg-orange-100 p-3 text-center transition"
                >
                  <ScrollText className="h-5 w-5 text-orange-600 mx-auto" />
                  <div className="mt-1.5 text-[11px] font-bold text-slate-800">System Logs</div>
                </button>
              </div>
            </div>
          </div>

          {/* Middle Analytics Row */}
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
            <div className="lg:col-span-5 rounded-2xl bg-white border border-slate-200 p-5 shadow-sm">
              <div className="flex items-center justify-between mb-3">
                <h2 className="text-sm font-bold text-slate-900">Complaints Overview</h2>
                <select
                  value={chartMode}
                  onChange={(e) => setChartMode(e.target.value as 'week' | 'blocks')}
                  className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-700"
                >
                  <option value="week">This Week</option>
                  <option value="blocks">By Block</option>
                </select>
              </div>
              <div className="h-52">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart
                    data={
                      chartMode === 'week'
                        ? summary?.weekly_trend || []
                        : (summary?.block_health || []).map((b) => ({
                            day: b.scope,
                            complaints: b.total,
                          }))
                    }
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                    <XAxis dataKey="day" tick={{ fontSize: 11 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Line
                      type="monotone"
                      dataKey="complaints"
                      stroke="#2563EB"
                      strokeWidth={2.5}
                      dot={{ r: 3 }}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="lg:col-span-3 rounded-2xl bg-white border border-slate-200 p-5 shadow-sm">
              <h2 className="text-sm font-bold text-slate-900 mb-2">Complaints by Status</h2>
              <div className="h-44">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={summary?.status_breakdown || []}
                      dataKey="value"
                      nameKey="name"
                      innerRadius={42}
                      outerRadius={66}
                      paddingAngle={3}
                    >
                      {(summary?.status_breakdown || []).map((entry) => (
                        <Cell key={entry.name} fill={entry.color} />
                      ))}
                    </Pie>
                    <Tooltip />
                  </PieChart>
                </ResponsiveContainer>
              </div>
              <div className="space-y-1 text-xs">
                {(summary?.status_breakdown || []).map((s) => (
                  <div key={s.name} className="flex items-center justify-between">
                    <span className="flex items-center gap-2 text-slate-600">
                      <span
                        className="h-2.5 w-2.5 rounded-full"
                        style={{ backgroundColor: s.color }}
                      />
                      {s.name}
                    </span>
                    <span className="font-bold text-slate-800">{s.value}</span>
                  </div>
                ))}
              </div>
            </div>

            <div className="lg:col-span-4 space-y-5">
              <div className="rounded-2xl bg-white border border-slate-200 p-5 shadow-sm">
                <div className="flex items-center justify-between mb-3">
                  <h2 className="text-sm font-bold text-slate-900">Recent Activity</h2>
                  <button
                    onClick={() => setPage('settings')}
                    className="text-xs font-semibold text-blue-600 hover:underline"
                  >
                    View All -&gt;
                  </button>
                </div>
                <div className="space-y-2.5">
                  {(summary?.recent_activity || []).slice(0, 4).map((ev) => (
                    <div key={ev.event_id} className="flex items-start gap-2.5 text-xs">
                      <span className="mt-1.5 h-2 w-2 rounded-full bg-blue-600 shrink-0" />
                      <div className="min-w-0">
                        <div className="font-medium text-slate-800 truncate">
                          {ev.ticket_id} · {ev.event_type} ({ev.actor_role})
                        </div>
                        <div className="text-[11px] text-slate-400">
                          {new Date(ev.timestamp).toLocaleString()}
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>

              {/* Navy Campus Summary Card */}
              <div className="rounded-2xl bg-gradient-to-br from-[#0F2B5B] to-[#1D4E89] text-white p-5 shadow-sm">
                <div className="flex items-center gap-2 text-sm font-bold">
                  <Building2 className="h-4 w-4 text-amber-300" />
                  KL University Block Load
                </div>
                <p className="text-[11px] text-blue-100 mt-0.5 mb-3">
                  Smart. Secure. Isolated across Hostel A/B/C, Central Mess & Campus Common.
                </p>
                <div className="space-y-2">
                  {(summary?.block_health || []).map((b) => {
                    const pct = b.total ? Math.round((b.resolved / b.total) * 100) : 100
                    return (
                      <div key={b.scope} className="text-xs">
                        <div className="flex justify-between text-blue-100 mb-0.5">
                          <span>{b.scope}</span>
                          <span>
                            {b.open} active · SLA {b.sla_compliance_pct ?? 100}% · {pct}% resolved
                          </span>
                        </div>
                        <div className="h-1.5 rounded-full bg-white/15 overflow-hidden">
                          <div className="h-full bg-emerald-400" style={{ width: `${pct}%` }} />
                        </div>
                      </div>
                    )
                  })}
                </div>
                {kpis?.avg_rating !== undefined && kpis?.avg_rating !== null && (
                  <div className="mt-3 pt-2.5 border-t border-white/15 flex items-center justify-between text-xs text-blue-100">
                    <span>Student Satisfaction ({kpis.rated_count} ratings)</span>
                    <span className="font-bold text-amber-300">
                      {kpis.avg_rating}/5 ({kpis.satisfaction_rate_pct}%)
                    </span>
                  </div>
                )}
              </div>
            </div>
          </div>

          <div className="rounded-2xl bg-white border border-slate-200 p-5 shadow-sm">
            <h2 className="text-sm font-bold text-slate-900 mb-3">
              Category Breakdown Across University
            </h2>
            <div className="h-48">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={Object.entries(summary?.category_counts || {}).map(([category, count]) => ({
                    category,
                    count,
                  }))}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                  <XAxis dataKey="category" tick={{ fontSize: 11 }} />
                  <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="count" fill="#0F2B5B" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      )}

      {/* MANAGE STUDENTS */}
      {page === 'students' && (
        <div className="space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h1 className="text-2xl font-bold text-slate-900">Manage Students</h1>
              <p className="text-sm text-slate-500">
                View registered hostel students, filter by block, and manage allowlist approvals.
              </p>
            </div>
            <select
              value={studentHostel}
              onChange={(e) => setStudentHostel(e.target.value)}
              className="rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700"
            >
              <option value="all">All Hostels</option>
              <option value="Hostel-A">Hostel-A</option>
              <option value="Hostel-B">Hostel-B</option>
              <option value="Hostel-C">Hostel-C</option>
            </select>
          </div>

          <div className="rounded-2xl bg-white border border-slate-200 shadow-sm overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-slate-100 text-left text-xs uppercase text-slate-400">
                  <th className="px-5 py-3">Student</th>
                  <th className="px-5 py-3">Email</th>
                  <th className="px-5 py-3">Roll ID</th>
                  <th className="px-5 py-3">Hostel</th>
                  <th className="px-5 py-3">Status</th>
                  <th className="px-5 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {students
                  .filter((s) => studentHostel === 'all' || s.hostel_block === studentHostel)
                  .filter(
                    (s) =>
                      !searchQuery.trim() ||
                      s.full_name.toLowerCase().includes(searchQuery.toLowerCase()) ||
                      s.email.toLowerCase().includes(searchQuery.toLowerCase()),
                  )
                  .map((s) => (
                    <tr key={s.user_id} className="hover:bg-slate-50">
                      <td className="px-5 py-3 font-semibold text-slate-900">{s.full_name}</td>
                      <td className="px-5 py-3 text-slate-600">{s.email}</td>
                      <td className="px-5 py-3 font-mono text-xs text-slate-500">
                        {s.roll_number || '—'}
                      </td>
                      <td className="px-5 py-3">
                        <span className="rounded-full bg-blue-50 px-2.5 py-0.5 text-xs font-semibold text-blue-700">
                          {s.hostel_block || '—'}
                        </span>
                      </td>
                      <td className="px-5 py-3">
                        <span
                          className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                            s.is_active
                              ? 'bg-emerald-50 text-emerald-700'
                              : 'bg-rose-50 text-rose-700'
                          }`}
                        >
                          {s.is_active ? 'Active' : 'Suspended'}
                        </span>
                      </td>
                      <td className="px-5 py-3 text-right">
                        <button
                          onClick={() => handleToggleUser(s)}
                          className="rounded-lg border border-slate-200 px-3 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-100"
                        >
                          {s.is_active ? 'Deactivate' : 'Activate'}
                        </button>
                      </td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>

          {/* Allowlist Manager */}
          <div className="rounded-2xl bg-white border border-slate-200 p-6 shadow-sm space-y-4">
            <h2 className="text-base font-bold text-slate-900">Student Allowlist Registry</h2>
            <form onSubmit={handleAddAllowlist} className="grid grid-cols-1 md:grid-cols-5 gap-3">
              <input
                required
                value={alEmail}
                onChange={(e) => setAlEmail(e.target.value)}
                placeholder="student@campus.edu"
                className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs"
              />
              <input
                required
                value={alName}
                onChange={(e) => setAlName(e.target.value)}
                placeholder="Full Name"
                className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs"
              />
              <select
                value={alHostel}
                onChange={(e) => setAlHostel(e.target.value)}
                className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs"
              >
                <option value="Hostel-A">Hostel-A</option>
                <option value="Hostel-B">Hostel-B</option>
                <option value="Hostel-C">Hostel-C</option>
              </select>
              <input
                value={alRoll}
                onChange={(e) => setAlRoll(e.target.value)}
                placeholder="Roll No."
                className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs"
              />
              <button
                type="submit"
                className="inline-flex items-center justify-center gap-1 rounded-xl bg-[#0F2B5B] px-4 py-2 text-xs font-semibold text-white hover:bg-[#163B7A]"
              >
                <Plus className="h-3.5 w-3.5" /> Add Student
              </button>
            </form>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
              {allowlist.map((a) => (
                <div
                  key={a.email}
                  className="rounded-xl border border-slate-200 bg-slate-50 p-3 flex items-center justify-between text-xs"
                >
                  <div>
                    <div className="font-bold text-slate-800">{a.full_name}</div>
                    <div className="text-slate-500">
                      {a.email} · {a.hostel_block}
                    </div>
                  </div>
                  <button
                    onClick={async () => {
                      await adminApi.deleteAllowlist(a.email)
                      await refreshAll()
                    }}
                    className="p-1.5 text-slate-400 hover:text-rose-600"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* MANAGE WARDENS (STRICT 3-ROLE: 4 SCOPED WARDENS) */}
      {page === 'wardens' && (
        <div className="space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h1 className="text-2xl font-bold text-slate-900">
                Manage Wardens (4 Scoped Blocks &amp; Central Mess)
              </h1>
              <p className="text-sm text-slate-500">
                4 exclusive Wardens (Hostel-A, Hostel-B, Hostel-C, Central-Mess). Campus-Common
                (Academic, Library &amp; Transport) is owned directly by Admin.
              </p>
            </div>
            <button
              onClick={() => setShowAddStaff((v) => !v)}
              className="inline-flex items-center gap-1.5 rounded-xl bg-[#0F2B5B] px-4 py-2.5 text-xs font-semibold text-white hover:bg-[#163B7A]"
            >
              <UserPlus className="h-4 w-4" /> Provision Staff Account
            </button>
          </div>

          {staffNotice && (
            <div className="rounded-xl border border-blue-200 bg-blue-50 px-4 py-2.5 text-xs text-blue-900">
              {staffNotice}
            </div>
          )}

          {showAddStaff && (
            <form
              onSubmit={handleAddStaff}
              className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm grid grid-cols-1 md:grid-cols-5 gap-3 items-end"
            >
              <div>
                <label className="text-[11px] font-semibold text-slate-500">Full Name</label>
                <input
                  required
                  value={staffName}
                  onChange={(e) => setStaffName(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs"
                />
              </div>
              <div>
                <label className="text-[11px] font-semibold text-slate-500">Email</label>
                <input
                  required
                  type="email"
                  value={staffEmail}
                  onChange={(e) => setStaffEmail(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs"
                />
              </div>
              <div>
                <label className="text-[11px] font-semibold text-slate-500">Temp Password</label>
                <input
                  required
                  minLength={8}
                  type="password"
                  value={staffPass}
                  onChange={(e) => setStaffPass(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs"
                />
              </div>
              <div>
                <label className="text-[11px] font-semibold text-slate-500">Warden Scope</label>
                <div className="mt-1 flex gap-1.5">
                  <select
                    value={staffRole}
                    onChange={() => setStaffRole('warden')}
                    className="rounded-xl border border-slate-200 bg-slate-50 px-2 py-2 text-xs"
                  >
                    <option value="warden">Warden</option>
                  </select>
                  <select
                    value={staffScope}
                    onChange={(e) =>
                      setStaffScope(
                        e.target.value as 'Hostel-A' | 'Hostel-B' | 'Hostel-C' | 'Central-Mess',
                      )
                    }
                    className="rounded-xl border border-slate-200 bg-slate-50 px-2 py-2 text-xs"
                  >
                    <option value="Hostel-A">Hostel-A</option>
                    <option value="Hostel-B">Hostel-B</option>
                    <option value="Hostel-C">Hostel-C</option>
                    <option value="Central-Mess">Central-Mess</option>
                  </select>
                </div>
              </div>
              <button
                type="submit"
                className="rounded-xl bg-blue-600 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-700"
              >
                Create Staff
              </button>
            </form>
          )}

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {staff.map((member) => {
              const scopeName = member.assigned_scope || member.hostel_block || 'Campus-Common'
              const bh = (summary?.block_health || []).find((b) => b.scope === scopeName)
              return (
                <div
                  key={member.user_id}
                  className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm flex flex-col justify-between gap-4"
                >
                  <div>
                    <div className="flex items-center justify-between">
                      <span className="rounded-full bg-[#0F2B5B] px-3 py-0.5 text-[11px] font-bold text-white">
                        {scopeName}
                      </span>
                      <span className="text-[11px] font-semibold uppercase text-slate-400">
                        {member.role}
                      </span>
                    </div>
                    <h3 className="mt-3 text-base font-bold text-slate-900">{member.full_name}</h3>
                    <p className="text-xs text-slate-500">{member.email}</p>
                    {bh && (
                      <div className="mt-3 grid grid-cols-3 gap-2 rounded-xl bg-slate-50 p-2.5 text-center text-xs">
                        <div>
                          <div className="text-slate-400">Total</div>
                          <div className="font-bold text-slate-900">{bh.total}</div>
                        </div>
                        <div>
                          <div className="text-slate-400">Active</div>
                          <div className="font-bold text-amber-600">{bh.open}</div>
                        </div>
                        <div>
                          <div className="text-slate-400">Resolved</div>
                          <div className="font-bold text-emerald-600">{bh.resolved}</div>
                        </div>
                      </div>
                    )}
                  </div>
                  <div className="flex items-center justify-between border-t border-slate-100 pt-3 text-xs">
                    <span className={member.is_active ? 'text-emerald-700 font-semibold' : 'text-rose-600 font-semibold'}>
                      {member.is_active ? 'Active & Isolated' : 'Suspended'}
                    </span>
                    <button
                      onClick={() => handleToggleUser(member)}
                      className="rounded-lg border border-slate-200 px-3 py-1 font-semibold text-slate-700 hover:bg-slate-50"
                    >
                      {member.is_active ? 'Suspend' : 'Enable'}
                    </button>
                  </div>
                </div>
              )
            })}
          </div>
        </div>
      )}

      {/* COMPLAINTS */}
      {page === 'complaints' && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h1 className="text-2xl font-bold text-slate-900">All University Complaints</h1>
              <p className="text-sm text-slate-500">
                Inspect routed tickets across all hostels, Central Mess, and common areas; reassign misrouted tickets with audit logs.
              </p>
            </div>
            <button
              onClick={() => module1Api.downloadCsv()}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <Download className="h-3.5 w-3.5" /> Export CSV
            </button>
          </div>

          <div className="flex flex-wrap gap-2">
            <select
              value={scopeFilter}
              onChange={(e) => setScopeFilter(e.target.value)}
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-medium"
            >
              <option value="all">All Scopes</option>
              <option value="Hostel-A">Hostel-A</option>
              <option value="Hostel-B">Hostel-B</option>
              <option value="Hostel-C">Hostel-C</option>
              <option value="Central-Mess">Central-Mess</option>
              <option value="Campus-Common">Campus-Common</option>
            </select>
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-medium"
            >
              <option value="all">All Statuses</option>
              <option value="open">Pending</option>
              <option value="assigned">Assigned</option>
              <option value="in_progress">In progress</option>
              <option value="escalated">Escalated</option>
              <option value="resolved">Resolved</option>
            </select>
            <select
              value={urgencyFilter}
              onChange={(e) => setUrgencyFilter(e.target.value)}
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-medium"
            >
              <option value="all">All Priorities</option>
              <option value="critical">Critical</option>
              <option value="high">High</option>
              <option value="medium">Medium</option>
              <option value="low">Low</option>
            </select>
          </div>

          <div className="rounded-2xl bg-white border border-slate-200 shadow-sm overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-slate-100 text-left text-xs uppercase text-slate-400">
                  <th className="px-4 py-3">Ticket ID</th>
                  <th className="px-4 py-3">Title</th>
                  <th className="px-4 py-3">Scope / Handler</th>
                  <th className="px-4 py-3">Priority</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {tickets.map((t) => (
                  <tr key={t.ticket_id} className="hover:bg-slate-50">
                    <td className="px-4 py-3 font-mono text-xs font-semibold text-[#0F2B5B]">
                      {t.ticket_id}
                    </td>
                    <td className="px-4 py-3">
                      <div className="font-semibold text-slate-900">{t.title}</div>
                      <div className="text-xs text-slate-500">
                        {t.owner_name} · {t.category}
                      </div>
                    </td>
                    <td className="px-4 py-3 text-xs">
                      <div className="font-semibold text-slate-800">{t.assigned_scope}</div>
                      <div className="text-slate-500">{t.assigned_handler || t.assigned_warden}</div>
                    </td>
                    <td className="px-4 py-3">
                      <SeverityBadge level={t.urgency} />
                    </td>
                    <td className="px-4 py-3">
                      <TicketStatusBadge status={t.status} />
                    </td>
                    <td className="px-4 py-3 text-right">
                      <button
                        onClick={() => setSelectedTicket(t)}
                        className="rounded-lg bg-[#0F2B5B] px-3 py-1.5 text-xs font-semibold text-white hover:bg-[#163B7A]"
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
      )}

      {/* CIRCULARS */}
      {page === 'circulars' && (
        <div className="space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h1 className="text-2xl font-bold text-slate-900">Circulars & Campus Bulletin</h1>
              <p className="text-sm text-slate-500">
                Publish hostel policies stored in MongoDB and re-index ChromaDB for grounded Q&amp;A.
              </p>
            </div>
            <button
              onClick={handleReindexRag}
              className="inline-flex items-center gap-1.5 rounded-xl bg-[#0F2B5B] px-4 py-2 text-xs font-semibold text-white hover:bg-[#163B7A]"
            >
              <RefreshCw className="h-3.5 w-3.5" /> Re-index Knowledge Base (ChromaDB)
            </button>
          </div>

          {reindexMsg && (
            <div className="rounded-xl border border-blue-200 bg-blue-50 px-4 py-2.5 text-xs text-blue-900">
              {reindexMsg}
            </div>
          )}

          <form
            onSubmit={handleSaveCircular}
            className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm space-y-3"
          >
            <h2 className="text-sm font-bold text-slate-900">Publish / Update Official Circular</h2>
            <div className="grid grid-cols-1 md:grid-cols-4 gap-3">
              <input
                value={cId}
                onChange={(e) => setCId(e.target.value)}
                placeholder="Circular ID (auto if blank)"
                className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs"
              />
              <input
                required
                value={cTitle}
                onChange={(e) => setCTitle(e.target.value)}
                placeholder="Title"
                className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs"
              />
              <select
                value={cCategory}
                onChange={(e) => setCCategory(e.target.value)}
                className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs"
              >
                <option value="general_inquiry">General Policy</option>
                <option value="mess_food">Mess & Dining</option>
                <option value="water_supply">Water / RO</option>
                <option value="electrical">Electrical SLA</option>
                <option value="security">Security / Curfew</option>
              </select>
              <select
                value={cScope}
                onChange={(e) => setCScope(e.target.value)}
                className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs"
              >
                <option value="All">All Campus</option>
                <option value="Hostel-A">Hostel-A</option>
                <option value="Hostel-B">Hostel-B</option>
                <option value="Hostel-C">Hostel-C</option>
                <option value="Central-Mess">Central-Mess</option>
              </select>
            </div>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              <input
                value={cSource}
                onChange={(e) => setCSource(e.target.value)}
                placeholder="Source label (e.g., Circular HM-2026-09)"
                className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs"
              />
              <input
                value={cKeywords}
                onChange={(e) => setCKeywords(e.target.value)}
                placeholder="Comma keywords (e.g., ro, water, curfew)"
                className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs"
              />
            </div>
            <textarea
              required
              rows={3}
              value={cContent}
              onChange={(e) => setCContent(e.target.value)}
              placeholder="Circular policy body..."
              className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-xs"
            />
            <button
              type="submit"
              className="rounded-xl bg-blue-600 px-5 py-2 text-xs font-semibold text-white hover:bg-blue-700"
            >
              Save Circular
            </button>
          </form>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {circulars.map((c) => (
              <div key={c.id} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <div className="text-xs font-mono text-blue-700">
                      {c.id} · {c.target_scope || 'All'}
                    </div>
                    <h3 className="text-sm font-bold text-slate-900 mt-0.5">{c.title}</h3>
                  </div>
                  <button
                    onClick={async () => {
                      await adminApi.deleteCircular(c.id)
                      await refreshAll()
                    }}
                    className="p-1.5 text-slate-400 hover:text-rose-600"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
                <p className="text-xs text-slate-600 mt-2 leading-relaxed">{c.content}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* OFFLINE AI BOT (M4 — 100% Local Ollama + Routing Lab) */}
      {page === 'offline' && (
        <OfflineAIAssistant onOpenAskRag={() => setPage('ai')} />
      )}

      {/* AI MODULES (Admin only!) */}
      {page === 'ai' && <AIModulesHub />}

      {/* SYSTEM SETTINGS & AUDIT LOGS */}
      {page === 'settings' && (
        <div className="space-y-6">
          <div>
            <h1 className="text-2xl font-bold text-slate-900">System Settings & Audit Logs</h1>
            <p className="text-sm text-slate-500">
              Security architecture, live database & LLM health, and immutable ticket event history.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-2.5 text-xs">
              <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
                <Lock className="h-4 w-4 text-[#0F2B5B]" /> Security Posture
              </div>
              <div className="flex justify-between py-1 border-b border-slate-100">
                <span className="text-slate-500">Password Hashing</span>
                <span className="font-semibold text-slate-800">Argon2id + bcrypt verifier</span>
              </div>
              <div className="flex justify-between py-1 border-b border-slate-100">
                <span className="text-slate-500">JWT Access / Refresh</span>
                <span className="font-semibold text-slate-800">HS256 · 15m access / 7d rotated</span>
              </div>
              <div className="flex justify-between py-1 border-b border-slate-100">
                <span className="text-slate-500">Warden Isolation</span>
                <span className="font-semibold text-emerald-700">Strict Server-Side 403 Scope</span>
              </div>
              <div className="flex justify-between py-1">
                <span className="text-slate-500">Public Registration</span>
                <span className="font-semibold text-slate-800">Student-only (403 on escalation)</span>
              </div>
            </div>

            {diag && (
              <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-2.5 text-xs">
                <div className="flex items-center gap-2 text-sm font-bold text-slate-900">
                  <AlertCircle className="h-4 w-4 text-blue-600" /> Provider Snapshot
                </div>
                <div className="flex justify-between py-1 border-b border-slate-100">
                  <span className="text-slate-500">Storage Backend</span>
                  <span className="font-bold uppercase text-emerald-700">{diag.storage_backend}</span>
                </div>
                <div className="flex justify-between py-1 border-b border-slate-100">
                  <span className="text-slate-500">Gemini Model</span>
                  <span className="font-mono text-slate-800">{diag.gemini.model}</span>
                </div>
                <div className="flex justify-between py-1 border-b border-slate-100">
                  <span className="text-slate-500">Ollama Local</span>
                  <span className="font-semibold text-slate-800">
                    {diag.ollama.online ? `Online (${diag.ollama.models.join(', ')})` : 'Offline'}
                  </span>
                </div>
                <div className="flex justify-between py-1">
                  <span className="text-slate-500">Last Gemini Error</span>
                  <span className="text-rose-600 truncate max-w-[220px]">
                    {diag.gemini.last_error || 'None'}
                  </span>
                </div>
              </div>
            )}
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm overflow-x-auto">
            <h2 className="text-sm font-bold text-slate-900 mb-3">
              Recent Audit Events ({auditEvents.length})
            </h2>
            <table className="w-full text-xs">
              <thead>
                <tr className="border-b border-slate-100 text-left text-slate-400">
                  <th className="py-2 pr-3">Timestamp</th>
                  <th className="py-2 pr-3">Ticket ID</th>
                  <th className="py-2 pr-3">Actor Role</th>
                  <th className="py-2 pr-3">Event Type</th>
                  <th className="py-2">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {auditEvents.map((ev) => (
                  <tr key={ev.event_id}>
                    <td className="py-2 pr-3 text-slate-500 whitespace-nowrap">
                      {new Date(ev.timestamp).toLocaleString()}
                    </td>
                    <td className="py-2 pr-3 font-mono font-semibold text-[#0F2B5B]">{ev.ticket_id}</td>
                    <td className="py-2 pr-3 capitalize">{ev.actor_role}</td>
                    <td className="py-2 pr-3 font-semibold">{ev.event_type}</td>
                    <td className="py-2 font-mono text-[11px] text-slate-600 max-w-md truncate">
                      {JSON.stringify(ev.details)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <TicketDrawer
        ticket={selectedTicket}
        onClose={() => setSelectedTicket(null)}
        onUpdated={(updated) => {
          setSelectedTicket(updated)
          refreshAll()
        }}
        evaluatorMode={evaluatorMode}
      />
    </AppShell>
  )
}
