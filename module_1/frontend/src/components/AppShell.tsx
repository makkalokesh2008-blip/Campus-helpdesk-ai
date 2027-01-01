import React, { useEffect, useRef, useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import {
  Bell,
  ChevronDown,
  LogOut,
  Menu,
  Search,
  X,
} from 'lucide-react'
import { module1Api } from '../api/client'
import { useAuth } from '../context/AuthContext'
import { SPRING_SNAPPY } from '../lib/motion'
import type { TicketEventRecord } from '../types/api'
import { KLCrestMark } from './KLUniversityHero'

export interface NavItem {
  id: string
  label: string
  icon: React.ComponentType<{ className?: string }>
  badge?: string
  badgeColor?: 'cobalt' | 'emerald' | 'amber' | 'count'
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
  children: React.ReactNode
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
  searchPlaceholder = 'Search requests or campus rules...',
  scopeLabel,
  children,
}: AppShellProps) {
  const { session, logout } = useAuth()
  const [mobileOpen, setMobileOpen] = useState(false)
  const [notifOpen, setNotifOpen] = useState(false)
  const [profileOpen, setProfileOpen] = useState(false)
  const [notifications, setNotifications] = useState<TicketEventRecord[]>([])
  const searchRef = useRef<HTMLInputElement | null>(null)

  useEffect(() => {
    let active = true
    module1Api
      .notifications(10)
      .then((env) => {
        if (active && Array.isArray(env.data)) setNotifications(env.data)
      })
      .catch(() => {})
    return () => {
      active = false
    }
  }, [activeNav])

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault()
        searchRef.current?.focus()
      }
      if (e.key === 'Escape') {
        setNotifOpen(false)
        setProfileOpen(false)
        setMobileOpen(false)
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  if (!session) return null

  const initials = (session.user.full_name || 'KL')
    .split(' ')
    .filter(Boolean)
    .map((p) => p[0])
    .join('')
    .slice(0, 2)
    .toUpperCase()

  const sidebarContent = (
    <div className="flex h-full flex-col justify-between bg-gradient-to-b from-[#071529] via-[#0B1F3A] to-[#081933] text-white">
      <div>
        {/* Brand */}
        <div className="flex items-center justify-between px-4 py-5 border-b border-white/10">
          <div className="flex items-center gap-2.5 min-w-0">
            <KLCrestMark className="h-9 w-9 shrink-0" />
            <div className="min-w-0">
              <div className="text-sm font-bold tracking-tight text-white truncate">
                {brandTitle}
              </div>
              <div className="text-[11px] text-[#FBF3E0]/75 truncate">{brandSubtitle}</div>
            </div>
          </div>
          <button
            type="button"
            onClick={() => setMobileOpen(false)}
            className="lg:hidden rounded-lg p-1.5 text-blue-200 hover:bg-white/10"
            aria-label="Close navigation"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Navigation Items with shared layoutId indicator */}
        <nav className="px-3 py-4 space-y-1">
          {navItems.map((item) => {
            const Icon = item.icon
            const isActive = activeNav === item.id
            const badgeClass =
              item.badgeColor === 'emerald'
                ? 'bg-emerald-500/20 text-emerald-200 border-emerald-400/35'
                : item.badgeColor === 'amber'
                  ? 'bg-amber-400/20 text-amber-100 border-amber-300/35'
                  : item.badgeColor === 'count'
                    ? 'bg-white/15 text-white border-white/25 tabular-nums'
                    : 'bg-sky-500/20 text-sky-200 border-sky-400/35'
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => {
                  onSelectNav(item.id)
                  setMobileOpen(false)
                }}
                className={`relative w-full min-h-[44px] flex items-center justify-between gap-2 rounded-xl px-3.5 py-2.5 text-[13px] font-medium transition-colors cursor-pointer ${
                  isActive ? 'text-white' : 'text-blue-100/80 hover:text-white hover:bg-white/[0.06]'
                }`}
              >
                {isActive && (
                  <motion.span
                    layoutId="sidebarActiveNav"
                    transition={SPRING_SNAPPY}
                    className="absolute inset-0 rounded-xl bg-[#1D4ED8] shadow-sm"
                  />
                )}
                <span className="relative z-10 flex items-center gap-3 min-w-0">
                  <Icon className="h-4 w-4 shrink-0" />
                  <span className="truncate">{item.label}</span>
                </span>
                {item.badge && (
                  <span
                    className={`relative z-10 shrink-0 rounded-full border px-2 py-0.5 text-[9px] font-bold tracking-wide ${badgeClass}`}
                  >
                    {item.badge}
                  </span>
                )}
              </button>
            )
          })}
        </nav>
      </div>

      {/* Subtle Campus Architecture Motif + Footer */}
      <div className="px-3 pb-4 space-y-1">
        <div className="px-2 pb-2 opacity-15 pointer-events-none" aria-hidden="true">
          <svg viewBox="0 0 220 44" className="w-full h-10 text-white" fill="currentColor">
            <rect x="8" y="18" width="26" height="26" rx="2" />
            <rect x="42" y="10" width="38" height="34" rx="2" />
            <rect x="88" y="16" width="44" height="28" rx="2" />
            <polygon points="110,4 86,16 134,16" />
            <rect x="138" y="12" width="34" height="32" rx="2" />
            <rect x="178" y="20" width="32" height="24" rx="2" />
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
              className={`w-full min-h-[42px] flex items-center gap-3 rounded-xl px-3.5 py-2 text-[13px] font-medium transition cursor-pointer ${
                isActive
                  ? 'bg-[#1D4ED8] text-white'
                  : 'text-blue-100/80 hover:bg-white/[0.06] hover:text-white'
              }`}
            >
              <Icon className="h-4 w-4 shrink-0" />
              <span className="truncate">{item.label}</span>
            </button>
          )
        })}

        <button
          type="button"
          onClick={() => logout()}
          className="w-full min-h-[42px] flex items-center gap-3 rounded-xl px-3.5 py-2 text-[13px] font-medium text-blue-100/75 hover:bg-rose-500/20 hover:text-white transition cursor-pointer"
        >
          <LogOut className="h-4 w-4 shrink-0" />
          <span>Sign Out</span>
        </button>
      </div>
    </div>
  )

  return (
    <div className="min-h-screen flex bg-[#F6F7FA]">
      {/* Desktop Sidebar */}
      <aside className="hidden lg:block w-64 shrink-0 sticky top-0 h-screen">
        {sidebarContent}
      </aside>

      {/* Mobile Drawer */}
      <AnimatePresence>
        {mobileOpen && (
          <div className="fixed inset-0 z-50 lg:hidden flex">
            <motion.div
              initial={{ x: -272 }}
              animate={{ x: 0 }}
              exit={{ x: -272 }}
              transition={SPRING_SNAPPY}
              className="w-68 max-w-[82vw] h-full shadow-2xl"
            >
              {sidebarContent}
            </motion.div>
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="flex-1 bg-[#071529]/50 backdrop-blur-xs"
              onClick={() => setMobileOpen(false)}
            />
          </div>
        )}
      </AnimatePresence>

      {/* Main Column */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Sticky Frosted Topbar */}
        <header className="sticky top-0 z-20 h-16 bg-white/90 backdrop-blur-md border-b border-[#E6EAF0] px-4 sm:px-7 flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5 flex-1 min-w-0 max-w-md">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              className="lg:hidden h-11 w-11 inline-flex items-center justify-center rounded-xl text-[#0B1F3A] hover:bg-slate-100 shrink-0 cursor-pointer"
              aria-label="Open menu"
            >
              <Menu className="h-5 w-5" />
            </button>

            <div className="relative flex-1 min-w-0">
              <Search className="h-4 w-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                ref={searchRef}
                type="text"
                value={searchQuery}
                onChange={(e) => onSearchChange(e.target.value)}
                placeholder={searchPlaceholder}
                className="w-full rounded-xl border border-[#E6EAF0] bg-[#F6F7FA] pl-9 pr-12 py-2 text-xs text-[#0B1F3A] placeholder:text-slate-400 focus:border-[#0B1F3A] focus:bg-white"
              />
              <kbd className="hidden sm:inline-block absolute right-2.5 top-1/2 -translate-y-1/2 rounded border border-slate-200 bg-white px-1.5 py-0.5 text-[10px] font-mono text-slate-400">
                Ctrl+K
              </kbd>
            </div>
          </div>

          <div className="flex items-center gap-2 sm:gap-2.5 shrink-0">
            <span className="hidden md:inline-flex items-center rounded-full border border-[#E6EAF0] bg-[#FBF3E0] px-3 py-1 text-[11px] font-semibold text-[#8A5F12]">
              KL University
            </span>

            <span className="inline-flex items-center rounded-full border border-blue-200 bg-blue-50 px-2.5 sm:px-3 py-1 text-[11px] font-semibold text-[#0B1F3A] whitespace-nowrap">
              {scopeLabel}
            </span>

            {/* Notification Bell */}
            <div className="relative">
              <button
                type="button"
                onClick={() => {
                  setNotifOpen((p) => !p)
                  setProfileOpen(false)
                }}
                className="relative h-10 w-10 rounded-full border border-[#E6EAF0] bg-white inline-flex items-center justify-center text-slate-600 hover:bg-slate-50 cursor-pointer"
                aria-label="Notifications"
              >
                <Bell className="h-4 w-4" />
                {notifications.length > 0 && (
                  <span className="absolute -top-0.5 -right-0.5 h-4 min-w-[16px] px-1 rounded-full bg-[#D9532F] text-white text-[10px] font-bold flex items-center justify-center tabular-nums">
                    {Math.min(notifications.length, 9)}
                  </span>
                )}
              </button>

              {notifOpen && (
                <div className="absolute right-0 mt-2 w-80 max-w-[90vw] rounded-2xl border border-[#E6EAF0] bg-white card-shadow p-3 z-40">
                  <div className="flex items-center justify-between pb-2 border-b border-slate-100">
                    <span className="text-xs font-bold text-[#0B1F3A]">Recent Updates</span>
                    <button
                      type="button"
                      onClick={() => setNotifOpen(false)}
                      className="text-slate-400 hover:text-slate-600 cursor-pointer"
                      aria-label="Close notifications"
                    >
                      <X className="h-3.5 w-3.5" />
                    </button>
                  </div>
                  <div className="mt-2 max-h-64 overflow-y-auto space-y-2">
                    {notifications.length === 0 ? (
                      <p className="text-xs text-slate-500 py-5 text-center">You&apos;re all caught up.</p>
                    ) : (
                      notifications.map((ev) => (
                        <div
                          key={ev.event_id}
                          className="rounded-xl bg-[#F6F7FA] border border-slate-100 p-2.5 text-xs"
                        >
                          <div className="flex items-center justify-between font-semibold text-[#0B1F3A]">
                            <span className="font-mono">#{ev.ticket_id}</span>
                            <span className="text-[10px] text-slate-500 capitalize">
                              {String(ev.event_type || '').replace(/_/g, ' ')}
                            </span>
                          </div>
                          <div className="mt-0.5 text-[11px] text-slate-500">
                            {new Date(ev.timestamp).toLocaleString('en-IN', {
                              timeZone: 'Asia/Kolkata',
                              dateStyle: 'medium',
                              timeStyle: 'short',
                            })}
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
                className="flex items-center gap-2 rounded-full border border-[#E6EAF0] bg-white pl-1.5 pr-2.5 sm:pr-3 py-1 hover:bg-slate-50 cursor-pointer"
                aria-label="Account menu"
              >
                <span className="h-8 w-8 rounded-full bg-[#0B1F3A] text-white text-xs font-bold flex items-center justify-center">
                  {initials}
                </span>
                <div className="hidden sm:block text-left leading-tight">
                  <div className="text-xs font-semibold text-[#0B1F3A] max-w-[130px] truncate">
                    {session.user.full_name}
                  </div>
                  <div className="text-[10px] uppercase tracking-wider text-slate-500">
                    {session.user.role}
                  </div>
                </div>
                <ChevronDown className="h-3.5 w-3.5 text-slate-400" />
              </button>

              {profileOpen && (
                <div className="absolute right-0 mt-2 w-64 rounded-2xl border border-[#E6EAF0] bg-white card-shadow p-3.5 z-40 space-y-2.5 text-xs">
                  <div className="pb-2.5 border-b border-slate-100 space-y-0.5">
                    <div className="font-bold text-[#0B1F3A]">{session.user.full_name}</div>
                    <div className="text-slate-500 font-mono text-[11px] truncate">{session.user.email}</div>
                    {session.user.roll_number && (
                      <div className="inline-flex mt-1 rounded-md bg-slate-100 px-2 py-0.5 font-mono text-[10px] text-slate-700">
                        ID: {session.user.roll_number}
                      </div>
                    )}
                  </div>
                  <div className="flex items-center gap-1.5 text-[11px] font-medium text-emerald-700">
                    <span className="h-2 w-2 rounded-full bg-emerald-500" />
                    Signed in · {scopeLabel}
                  </div>
                  <button
                    type="button"
                    onClick={() => logout()}
                    className="w-full min-h-[38px] flex items-center justify-center gap-1.5 rounded-xl bg-rose-50 border border-rose-200 font-semibold text-rose-700 hover:bg-rose-100 cursor-pointer"
                  >
                    <LogOut className="h-3.5 w-3.5" />
                    Sign Out
                  </button>
                </div>
              )}
            </div>
          </div>
        </header>

        {/* Main Workspace Body */}
        <main className="flex-1 px-4 sm:px-7 py-6 max-w-[1400px] w-full mx-auto min-w-0">
          {children}
        </main>
      </div>
    </div>
  )
}
