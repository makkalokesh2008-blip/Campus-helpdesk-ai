import React, { useEffect, useState } from 'react'
import {
  Bell,
  Building2,
  ChevronDown,
  LogOut,
  Menu,
  Search,
  RefreshCw,
  Code2,
  X,
} from 'lucide-react'
import { module1Api } from '../api/client'
import { useAuth } from '../context/AuthContext'
import type { TicketEventRecord } from '../types/api'

export interface NavItem {
  id: string
  label: string
  icon: React.ComponentType<{ className?: string }>
  badge?: string
  badgeColor?: 'cobalt' | 'emerald' | 'amber'
}

interface AppShellProps {
  brandTitle: string
  brandSubtitle: string
  navItems: NavItem[]
  footerItems?: NavItem[]
  activeNav: string
  onSelectNav: (id: string) => void
  searchQuery: string
  onSearchChange: (q: string) => void
  searchPlaceholder?: string
  scopeLabel: string
  evaluatorMode?: boolean
  onToggleEvaluatorMode?: () => void
  children: React.ReactNode
}

const CAMPUS_NAME = import.meta.env.VITE_CAMPUS_NAME || 'KL University'

function formatCountdown(seconds: number): string {
  const mins = Math.floor(seconds / 60)
  const secs = seconds % 60
  return `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`
}

export function AppShell({
  brandTitle,
  brandSubtitle,
  navItems,
  footerItems = [],
  activeNav,
  onSelectNav,
  searchQuery,
  onSearchChange,
  searchPlaceholder = 'Search requests, rules, or tickets...',
  scopeLabel,
  evaluatorMode = false,
  onToggleEvaluatorMode,
  children,
}: AppShellProps) {
  const { session, secondsRemaining, isRefreshing, forceRefresh, logout } = useAuth()
  const [mobileOpen, setMobileOpen] = useState(false)
  const [notifOpen, setNotifOpen] = useState(false)
  const [profileOpen, setProfileOpen] = useState(false)
  const [notifications, setNotifications] = useState<TicketEventRecord[]>([])

  useEffect(() => {
    let active = true
    module1Api
      .notifications(10)
      .then((env) => {
        if (active) setNotifications(env.data)
      })
      .catch(() => {})
    return () => {
      active = false
    }
  }, [activeNav])

  if (!session) return null

  const initials = session.user.full_name
    .split(' ')
    .map((p) => p[0])
    .join('')
    .slice(0, 2)
    .toUpperCase()

  const sidebarContent = (
    <div className="flex h-full flex-col justify-between bg-gradient-to-b from-[#0F2B5B] via-[#123269] to-[#0B2046] text-white">
      <div>
        {/* Brand */}
        <div className="flex items-center justify-between px-5 py-5 border-b border-white/10">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-white/15 border border-white/20">
              <Building2 className="h-5 w-5 text-amber-300" />
            </div>
            <div>
              <div className="text-sm font-bold tracking-tight text-white">{brandTitle}</div>
              <div className="text-[11px] text-blue-200">{brandSubtitle}</div>
            </div>
          </div>
          <button
            type="button"
            onClick={() => setMobileOpen(false)}
            className="lg:hidden rounded-lg p-1 text-blue-200 hover:bg-white/10"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Nav Items */}
        <nav className="px-3 py-4 space-y-1">
          {navItems.map((item) => {
            const Icon = item.icon
            const isActive = activeNav === item.id
            const badgeClass =
              item.badgeColor === 'emerald'
                ? isActive
                  ? 'bg-emerald-400/25 text-emerald-100 border-emerald-300/40'
                  : 'bg-emerald-500/20 text-emerald-200 border-emerald-400/30'
                : item.badgeColor === 'amber'
                  ? 'bg-amber-400/20 text-amber-100 border-amber-300/35'
                  : isActive
                    ? 'bg-sky-400/25 text-sky-100 border-sky-300/40'
                    : 'bg-sky-500/20 text-sky-200 border-sky-400/30'
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => {
                  onSelectNav(item.id)
                  setMobileOpen(false)
                }}
                className={`w-full min-h-[44px] flex items-center justify-between gap-2 rounded-xl px-3.5 py-2.5 text-[13px] font-medium transition cursor-pointer ${
                  isActive
                    ? 'bg-[#2563EB] text-white shadow-sm'
                    : 'text-blue-100/85 hover:bg-white/10 hover:text-white'
                }`}
              >
                <span className="flex items-center gap-3 min-w-0">
                  <Icon className="h-4 w-4 shrink-0" />
                  <span className="truncate">{item.label}</span>
                </span>
                {item.badge && (
                  <span
                    className={`shrink-0 rounded-full border px-1.5 py-0.5 text-[9px] font-bold tracking-wide ${badgeClass}`}
                  >
                    {item.badge}
                  </span>
                )}
              </button>
            )
          })}
        </nav>
      </div>

      {/* Subtle Campus Skyline & Footer */}
      <div className="px-3 pb-4 space-y-1">
        <div className="px-2 pb-2 opacity-20 pointer-events-none">
          <svg viewBox="0 0 220 48" className="w-full h-11 text-white" fill="currentColor">
            <rect x="8" y="20" width="26" height="28" rx="2" />
            <rect x="40" y="10" width="38" height="38" rx="2" />
            <rect x="84" y="16" width="44" height="32" rx="2" />
            <polygon points="106,4 82,16 130,16" />
            <rect x="134" y="12" width="36" height="36" rx="2" />
            <rect x="176" y="22" width="34" height="26" rx="2" />
          </svg>
        </div>

        {footerItems.map((item) => {
          const Icon = item.icon
          const isActive = activeNav === item.id
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => {
                onSelectNav(item.id)
                setMobileOpen(false)
              }}
              className={`w-full flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-[13px] font-medium transition cursor-pointer ${
                isActive
                  ? 'bg-[#2563EB] text-white'
                  : 'text-blue-100/85 hover:bg-white/10 hover:text-white'
              }`}
            >
              <Icon className="h-4 w-4 shrink-0" />
              <span>{item.label}</span>
            </button>
          )
        })}

        <button
          type="button"
          onClick={() => logout()}
          className="w-full flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-[13px] font-medium text-blue-100/80 hover:bg-rose-500/20 hover:text-white transition cursor-pointer"
        >
          <LogOut className="h-4 w-4 shrink-0" />
          <span>Sign Out</span>
        </button>
      </div>
    </div>
  )

  return (
    <div className="min-h-screen flex bg-[#F5F7FB]">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:block w-60 shrink-0 sticky top-0 h-screen">
        {sidebarContent}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="w-64 h-full">{sidebarContent}</div>
          <div className="flex-1 bg-slate-900/40" onClick={() => setMobileOpen(false)} />
        </div>
      )}

      {/* Main Column */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top Bar */}
        <header className="sticky top-0 z-20 bg-white/95 backdrop-blur-md border-b border-[#E8EDF5] px-4 sm:px-7 py-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3 flex-1 min-w-[200px] max-w-md">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              className="lg:hidden rounded-lg p-2 text-slate-600 hover:bg-slate-100"
              aria-label="Open menu"
            >
              <Menu className="h-5 w-5" />
            </button>

            <div className="relative flex-1">
              <Search className="h-4 w-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => onSearchChange(e.target.value)}
                placeholder={searchPlaceholder}
                className="w-full rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] pl-9 pr-3 py-2 text-xs text-slate-800 placeholder:text-slate-400 focus:border-[#0F2B5B] focus:bg-white focus:outline-none"
              />
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            <span className="hidden sm:inline-flex items-center gap-1.5 rounded-full border border-[#E2E8F0] bg-[#F8FAFC] px-3 py-1.5 text-xs font-medium text-[#0F2B5B]">
              {CAMPUS_NAME}
            </span>

            <span className="inline-flex items-center gap-1.5 rounded-full border border-blue-200 bg-blue-50 px-3 py-1.5 text-xs font-semibold text-blue-800">
              {scopeLabel}
            </span>

            {/* Notifications */}
            <div className="relative">
              <button
                type="button"
                onClick={() => {
                  setNotifOpen((p) => !p)
                  setProfileOpen(false)
                }}
                className="relative rounded-full border border-[#E2E8F0] bg-white p-2 text-slate-600 hover:bg-slate-50 cursor-pointer"
                aria-label="Notifications"
              >
                <Bell className="h-4 w-4" />
                {notifications.length > 0 && (
                  <span className="absolute -top-1 -right-1 h-4 min-w-[16px] px-1 rounded-full bg-rose-500 text-white text-[10px] font-bold flex items-center justify-center">
                    {Math.min(notifications.length, 9)}
                  </span>
                )}
              </button>

              {notifOpen && (
                <div className="absolute right-0 mt-2 w-80 rounded-2xl border border-[#E2E8F0] bg-white card-shadow p-3 z-40">
                  <div className="flex items-center justify-between pb-2 border-b border-slate-100">
                    <span className="text-xs font-bold text-[#0F2B5B]">Recent Activity</span>
                    <button
                      type="button"
                      onClick={() => setNotifOpen(false)}
                      className="text-slate-400 hover:text-slate-600"
                    >
                      <X className="h-3.5 w-3.5" />
                    </button>
                  </div>
                  <div className="mt-2 max-h-64 overflow-y-auto space-y-2">
                    {notifications.length === 0 ? (
                      <p className="text-xs text-slate-500 py-4 text-center">No recent updates.</p>
                    ) : (
                      notifications.map((ev) => (
                        <div
                          key={ev.event_id}
                          className="rounded-xl bg-[#F8FAFC] border border-slate-100 p-2.5 text-xs"
                        >
                          <div className="flex items-center justify-between font-semibold text-[#0F2B5B]">
                            <span>#{ev.ticket_id}</span>
                            <span className="text-[10px] text-slate-500 capitalize">
                              {ev.event_type.replace('_', ' ')}
                            </span>
                          </div>
                          <div className="mt-0.5 text-[11px] text-slate-500">
                            {new Date(ev.timestamp).toLocaleString()}
                          </div>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              )}
            </div>

            {/* Profile Dropdown */}
            <div className="relative">
              <button
                type="button"
                onClick={() => {
                  setProfileOpen((p) => !p)
                  setNotifOpen(false)
                }}
                className="flex items-center gap-2 rounded-full border border-[#E2E8F0] bg-white pl-1.5 pr-3 py-1 hover:bg-slate-50 cursor-pointer"
              >
                <span className="h-7 w-7 rounded-full bg-[#0F2B5B] text-white text-xs font-bold flex items-center justify-center">
                  {initials}
                </span>
                <div className="hidden sm:block text-left leading-tight">
                  <div className="text-xs font-semibold text-slate-900">
                    {session.user.full_name}
                  </div>
                  <div className="text-[10px] uppercase tracking-wider text-slate-500">
                    {session.user.role}
                  </div>
                </div>
                <ChevronDown className="h-3.5 w-3.5 text-slate-400" />
              </button>

              {profileOpen && (
                <div className="absolute right-0 mt-2 w-64 rounded-2xl border border-[#E2E8F0] bg-white card-shadow p-3 z-40 space-y-2.5 text-xs">
                  <div className="pb-2 border-b border-slate-100">
                    <div className="font-semibold text-slate-900">{session.user.full_name}</div>
                    <div className="text-slate-500 font-mono text-[11px]">{session.user.email}</div>
                  </div>
                  <div className="flex items-center justify-between text-slate-600">
                    {session.user.role === 'admin' ? (
                      <>
                        <span className="font-mono text-[11px]">
                          Session JWT {formatCountdown(secondsRemaining)}
                        </span>
                        <button
                          type="button"
                          onClick={() => forceRefresh()}
                          disabled={isRefreshing}
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2 py-1 text-[11px] hover:bg-slate-50 cursor-pointer"
                        >
                          <RefreshCw className={`h-3 w-3 ${isRefreshing ? 'animate-spin' : ''}`} />
                          Refresh
                        </button>
                      </>
                    ) : (
                      <span className="inline-flex items-center gap-1.5 text-[11px] font-medium text-emerald-700">
                        <span className="h-2 w-2 rounded-full bg-emerald-500" />
                        Session Active · Signed in
                      </span>
                    )}
                  </div>

                  {session.user.role === 'admin' && onToggleEvaluatorMode && (
                    <button
                      type="button"
                      onClick={() => {
                        onToggleEvaluatorMode()
                        setProfileOpen(false)
                      }}
                      className="w-full flex items-center justify-between rounded-xl border border-slate-200 bg-[#F8FAFC] px-3 py-2 text-xs font-medium text-slate-700 hover:bg-slate-100 cursor-pointer"
                    >
                      <span className="inline-flex items-center gap-1.5">
                        <Code2 className="h-3.5 w-3.5 text-[#0F2B5B]" />
                        Evaluator JSON Drawer
                      </span>
                      <span className="font-mono text-[10px] text-blue-700">
                        {evaluatorMode ? 'ON' : 'OFF'}
                      </span>
                    </button>
                  )}

                  <button
                    type="button"
                    onClick={() => logout()}
                    className="w-full flex items-center justify-center gap-1.5 rounded-xl bg-rose-50 border border-rose-200 py-2 font-semibold text-rose-700 hover:bg-rose-100 cursor-pointer"
                  >
                    <LogOut className="h-3.5 w-3.5" />
                    Sign Out
                  </button>
                </div>
              )}
            </div>
          </div>
        </header>

        {/* Page Body */}
        <main className="flex-1 px-4 sm:px-7 py-6 max-w-[1400px] w-full mx-auto">
          {children}
        </main>
      </div>
    </div>
  )
}
