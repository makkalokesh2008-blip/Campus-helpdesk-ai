import { useMemo, useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import {
  ArrowRight,
  BookOpen,
  Bus,
  Check,
  Clock,
  Copy,
  Moon,
  Search,
  ShieldAlert,
  Utensils,
  X,
} from 'lucide-react'
import { EASE_EDITORIAL, SPRING_SNAPPY } from '../lib/motion'
import type { CircularItem } from '../types/api'

interface CampusHandbookProps {
  circulars: CircularItem[]
  onAskAboutCircular?: (question: string) => void
}

const CATEGORY_MAP: Record<string, { label: string; bar: string; chip: string }> = {
  all: { label: 'All Circulars', bar: 'bg-[#0B1F3A]', chip: 'bg-slate-100 text-slate-700' },
  security: { label: 'Curfew & Safety', bar: 'bg-[#0B1F3A]', chip: 'bg-blue-50 text-[#0B1F3A] border-blue-200' },
  mess_food: { label: 'Central Mess', bar: 'bg-[#059669]', chip: 'bg-emerald-50 text-emerald-800 border-emerald-200' },
  maintenance_sla: { label: 'Maintenance & SLAs', bar: 'bg-[#D9532F]', chip: 'bg-orange-50 text-orange-800 border-orange-200' },
  network: { label: 'Wi-Fi & IT', bar: 'bg-[#1D4ED8]', chip: 'bg-sky-50 text-sky-800 border-sky-200' },
  general_inquiry: { label: 'Library & Transport', bar: 'bg-[#C8922A]', chip: 'bg-amber-50 text-amber-800 border-amber-200' },
  sanitation: { label: 'Housekeeping', bar: 'bg-teal-600', chip: 'bg-teal-50 text-teal-800 border-teal-200' },
}

const SLA_ROWS = [
  { level: 'Critical', target: '2 Hours', examples: 'Live electrical sparks, short circuit, ceiling leaks, pipeline burst, safety threats', badge: 'bg-red-600 text-white' },
  { level: 'High', target: '6 Hours', examples: 'Drinking water purifier fault, room power loss, clogged washroom drain, broken door lock, stale mess food', badge: 'bg-rose-50 text-rose-700 border border-rose-200' },
  { level: 'Medium', target: '24 Hours', examples: 'Flickering lights, cooling issues, carpentry repairs, corridor sanitation follow-ups', badge: 'bg-amber-50 text-amber-700 border border-amber-200' },
  { level: 'Low', target: '48 Hours', examples: 'Minor cosmetic adjustments, signage, general maintenance inquiries', badge: 'bg-emerald-50 text-emerald-700 border border-emerald-200' },
]

function extractBullets(content: string): string[] {
  return content
    .split(/(?<=[.!?])\s+/)
    .map((s) => s.trim())
    .filter((s) => s.length > 15)
    .slice(0, 3)
}

export function CampusHandbook({ circulars, onAskAboutCircular }: CampusHandbookProps) {
  const [category, setCategory] = useState('all')
  const [query, setQuery] = useState('')
  const [active, setActive] = useState<CircularItem | null>(null)
  const [copiedId, setCopiedId] = useState<string | null>(null)

  const categories = useMemo(() => {
    const present = Array.from(new Set(circulars.map((c) => c.category)))
    return ['all', ...present]
  }, [circulars])

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase()
    return circulars.filter((c) => {
      const catOk = category === 'all' || c.category === category
      if (!catOk) return false
      if (!q) return true
      const hay = `${c.id} ${c.title} ${c.source} ${c.content} ${(c.keywords || []).join(' ')}`.toLowerCase()
      return hay.includes(q)
    })
  }, [circulars, category, query])

  const copyText = (id: string, text: string) => {
    navigator.clipboard?.writeText(text).catch(() => {})
    setCopiedId(id)
    window.setTimeout(() => setCopiedId((prev) => (prev === id ? null : prev)), 1800)
  }

  return (
    <div className="space-y-6">
      {/* Editorial Navy-Tinted Header */}
      <div className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-[#071529] via-[#0B1F3A] to-[#113163] text-white p-6 sm:p-8 card-shadow">
        <div className="relative z-10 flex flex-col lg:flex-row lg:items-end justify-between gap-5">
          <div className="space-y-2 max-w-2xl">
            <div className="inline-flex items-center gap-1.5 rounded-full bg-white/10 border border-[#C8922A]/40 px-3 py-0.5 text-[11px] font-semibold text-[#FDE68A]">
              <BookOpen className="h-3.5 w-3.5" />
              Official Campus Handbook
            </div>
            <h1 className="font-display text-3xl sm:text-4xl font-normal tracking-tight">
              Hostel rules, timings &amp; published circulars
            </h1>
            <p className="text-xs sm:text-sm text-blue-100/80 leading-relaxed">
              Every guideline in one place — verified from official KL University Vaddeswaram circulars.
            </p>
          </div>
          <div className="relative w-full lg:w-80">
            <Search className="h-4 w-4 text-blue-200 absolute left-3.5 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search curfew, mess, shuttle..."
              className="w-full rounded-xl border border-white/20 bg-white/10 pl-10 pr-4 py-2.5 text-xs text-white placeholder:text-blue-200/70 focus:bg-white/15 focus:outline-none"
            />
          </div>
        </div>
      </div>

      {/* At-a-Glance Quick Reference Strip (sourced directly from official circulars) */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        {[
          { label: 'Weekday Curfew', value: '10:30 PM', sub: 'Fri/Sat: 11:30 PM', icon: Moon, tone: 'text-[#0B1F3A] bg-blue-50' },
          { label: 'Mess Dinner', value: '7:30–9:45 PM', sub: 'Sick-tray by 5:30 PM', icon: Utensils, tone: 'text-emerald-700 bg-emerald-50' },
          { label: 'Emergency SLA', value: '2 Hours', sub: 'High urgency: 6 hrs', icon: ShieldAlert, tone: 'text-[#D9532F] bg-orange-50' },
          { label: 'Night Safety Van', value: '10:30 PM–1:30 AM', sub: 'Ext. 4400 · Library loop', icon: Bus, tone: 'text-[#8A5F12] bg-[#FBF3E0]' },
        ].map((tile) => {
          const Icon = tile.icon
          return (
            <div key={tile.label} className="rounded-2xl bg-white border border-[#E6EAF0] p-4 card-shadow flex items-start gap-3">
              <div className={`h-9 w-9 rounded-xl flex items-center justify-center shrink-0 ${tile.tone}`}>
                <Icon className="h-4 w-4" />
              </div>
              <div className="min-w-0">
                <div className="text-[11px] font-medium text-slate-500">{tile.label}</div>
                <div className="text-sm font-bold text-[#0B1F3A] tabular-nums leading-tight mt-0.5">{tile.value}</div>
                <div className="text-[10px] text-slate-500 mt-0.5">{tile.sub}</div>
              </div>
            </div>
          )
        })}
      </div>

      {/* Category Filter Pills (layoutId) */}
      <div className="flex flex-wrap items-center gap-2">
        {categories.map((cat) => {
          const meta = CATEGORY_MAP[cat] || { label: cat.replace(/_/g, ' '), bar: 'bg-[#0B1F3A]', chip: '' }
          const selected = category === cat
          return (
            <button
              key={cat}
              type="button"
              onClick={() => setCategory(cat)}
              className={`relative rounded-full px-3.5 py-2 text-xs font-semibold transition-colors cursor-pointer ${
                selected ? 'text-white' : 'bg-white border border-[#E6EAF0] text-slate-600 hover:text-[#0B1F3A]'
              }`}
            >
              {selected && (
                <motion.span
                  layoutId="handbookCatPill"
                  transition={SPRING_SNAPPY}
                  className="absolute inset-0 rounded-full bg-[#0B1F3A]"
                />
              )}
              <span className="relative z-10 capitalize">{meta.label}</span>
            </button>
          )
        })}
      </div>

      {/* 2-Column Editorial Circular Cards */}
      {filtered.length === 0 ? (
        <div className="rounded-2xl bg-white border border-[#E6EAF0] p-10 text-center text-xs text-slate-500">
          No circulars match &ldquo;{query}&rdquo;. Try another keyword or switch category.
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {filtered.map((c, idx) => {
            const meta = CATEGORY_MAP[c.category] || CATEGORY_MAP.general_inquiry
            const bullets = extractBullets(c.content)
            return (
              <motion.article
                key={c.id}
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.3, delay: Math.min(idx * 0.04, 0.25), ease: EASE_EDITORIAL }}
                className="group rounded-2xl bg-white border border-[#E6EAF0] overflow-hidden card-shadow hover-lift flex flex-col"
              >
                <div className={`h-1.5 w-full ${meta.bar}`} />
                <div className="p-5 flex-1 flex flex-col justify-between gap-4">
                  <div className="space-y-2.5">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="font-mono text-[11px] font-semibold text-[#0B1F3A] bg-[#F6F7FA] border border-[#E6EAF0] rounded-lg px-2 py-0.5">
                        {c.id}
                      </span>
                      <span className={`rounded-full border px-2.5 py-0.5 text-[10px] font-semibold ${meta.chip}`}>
                        {meta.label}
                      </span>
                    </div>
                    <h2 className="text-[15px] font-bold text-[#0B1F3A] leading-snug">{c.title}</h2>
                    <div className="text-[11px] text-slate-500">{c.source}</div>
                    <ul className="space-y-1.5 pt-1 text-xs text-slate-700 leading-relaxed">
                      {bullets.map((b, i) => (
                        <li key={i} className="flex items-start gap-2">
                          <span className="mt-1.5 h-1.5 w-1.5 rounded-full bg-[#C8922A] shrink-0" />
                          <span>{b}</span>
                        </li>
                      ))}
                    </ul>
                  </div>

                  <div className="pt-3 border-t border-slate-100 flex flex-wrap items-center justify-between gap-2">
                    <button
                      type="button"
                      onClick={() => copyText(c.id, `${c.title} (${c.id}): ${c.content}`)}
                      className="inline-flex items-center gap-1.5 text-[11px] font-semibold text-slate-600 hover:text-[#0B1F3A] cursor-pointer"
                    >
                      {copiedId === c.id ? (
                        <>
                          <Check className="h-3.5 w-3.5 text-emerald-600" /> Copied
                        </>
                      ) : (
                        <>
                          <Copy className="h-3.5 w-3.5" /> Copy Summary
                        </>
                      )}
                    </button>
                    <button
                      type="button"
                      onClick={() => setActive(c)}
                      className="inline-flex items-center gap-1.5 rounded-xl bg-[#F6F7FA] hover:bg-[#0B1F3A] hover:text-white px-3 py-1.5 text-[11px] font-semibold text-[#0B1F3A] transition cursor-pointer"
                    >
                      Read Full Circular
                      <ArrowRight className="h-3 w-3" />
                    </button>
                  </div>
                </div>
              </motion.article>
            )
          })}
        </div>
      )}

      {/* Response-Time SLA Matrix */}
      <div className="rounded-2xl bg-white border border-[#E6EAF0] card-shadow overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-100 flex items-center gap-2">
          <Clock className="h-4 w-4 text-[#0B1F3A]" />
          <h3 className="text-sm font-bold text-[#0B1F3A]">Official Response-Time Commitments</h3>
        </div>
        <div className="hidden sm:block overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-[#F6F7FA] text-slate-500 border-b border-slate-100">
              <tr>
                <th className="px-5 py-3 font-semibold">Priority</th>
                <th className="px-5 py-3 font-semibold">Target Window</th>
                <th className="px-5 py-3 font-semibold">Covered Issues</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {SLA_ROWS.map((row) => (
                <tr key={row.level}>
                  <td className="px-5 py-3">
                    <span className={`inline-flex rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${row.badge}`}>
                      {row.level}
                    </span>
                  </td>
                  <td className="px-5 py-3 font-mono font-bold text-[#0B1F3A] whitespace-nowrap">{row.target}</td>
                  <td className="px-5 py-3 text-slate-600">{row.examples}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="sm:hidden p-4 space-y-2.5">
          {SLA_ROWS.map((row) => (
            <div key={row.level} className="rounded-xl bg-[#F6F7FA] p-3 space-y-1 text-xs">
              <div className="flex items-center justify-between">
                <span className={`inline-flex rounded-full px-2 py-0.5 text-[10px] font-semibold ${row.badge}`}>
                  {row.level}
                </span>
                <span className="font-mono font-bold text-[#0B1F3A]">{row.target}</span>
              </div>
              <p className="text-slate-600 text-[11px] leading-relaxed">{row.examples}</p>
            </div>
          ))}
        </div>
      </div>

      {/* Right Slide-Over Full Circular Reader Drawer */}
      <AnimatePresence>
        {active && (
          <div className="fixed inset-0 z-50 flex justify-end">
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="absolute inset-0 bg-[#071529]/45 backdrop-blur-xs"
              onClick={() => setActive(null)}
            />
            <motion.div
              initial={{ x: '100%' }}
              animate={{ x: 0 }}
              exit={{ x: '100%' }}
              transition={SPRING_SNAPPY}
              className="relative z-10 w-full max-w-lg bg-white h-full overflow-y-auto shadow-2xl border-l border-[#E6EAF0] flex flex-col justify-between"
            >
              <div>
                <div className="sticky top-0 bg-white/95 backdrop-blur-sm border-b border-slate-100 px-6 py-4 flex items-start justify-between gap-4">
                  <div className="space-y-1">
                    <span className="font-mono text-[11px] font-semibold text-[#1D4ED8] bg-blue-50 border border-blue-200 rounded-md px-2 py-0.5">
                      {active.id}
                    </span>
                    <h2 className="text-lg font-bold text-[#0B1F3A] leading-snug pt-1">
                      {active.title}
                    </h2>
                  </div>
                  <button
                    type="button"
                    onClick={() => setActive(null)}
                    className="rounded-xl p-2 text-slate-400 hover:bg-slate-100 hover:text-[#0B1F3A] cursor-pointer"
                    aria-label="Close circular"
                  >
                    <X className="h-5 w-5" />
                  </button>
                </div>

                <div className="p-6 space-y-5">
                  <div className="rounded-xl bg-[#FBF3E0] border border-[#C8922A]/30 px-4 py-3 text-xs text-[#6B480C]">
                    <div className="font-bold">Issuing Authority</div>
                    <div className="mt-0.5">{active.source}</div>
                    <div className="mt-1 text-[11px]">Applies to: <strong>{active.target_scope || 'All Campus Blocks'}</strong></div>
                  </div>

                  <div className="space-y-3 text-sm text-slate-800 leading-relaxed">
                    {active.content.split(/(?<=[.!?])\s+/).map((sent, i) => (
                      <p key={i}>{sent}</p>
                    ))}
                  </div>
                </div>
              </div>

              <div className="sticky bottom-0 bg-white border-t border-slate-100 p-5 flex flex-wrap items-center justify-between gap-2">
                <button
                  type="button"
                  onClick={() => copyText(active.id, `${active.title} (${active.id}): ${active.content}`)}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-[#E6EAF0] px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50 cursor-pointer"
                >
                  {copiedId === active.id ? <Check className="h-3.5 w-3.5 text-emerald-600" /> : <Copy className="h-3.5 w-3.5" />}
                  {copiedId === active.id ? 'Copied' : 'Copy Rule'}
                </button>
                {onAskAboutCircular && (
                  <button
                    type="button"
                    onClick={() => {
                      const q = `Summarize the key rules in ${active.title} (${active.id}).`
                      setActive(null)
                      onAskAboutCircular(q)
                    }}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-[#1D4ED8] hover:bg-blue-800 px-4 py-2 text-xs font-semibold text-white cursor-pointer"
                  >
                    Ask Policy Q&amp;A About This
                    <ArrowRight className="h-3.5 w-3.5" />
                  </button>
                )}
              </div>
            </motion.div>
          </div>
        )}
      </AnimatePresence>
    </div>
  )
}
