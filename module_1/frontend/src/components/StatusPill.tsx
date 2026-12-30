import type { SeverityLevel, TicketStatus } from '../types/api'

const SEVERITY_STYLES: Record<SeverityLevel, string> = {
  low: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  medium: 'bg-amber-50 text-amber-700 border-amber-200',
  high: 'bg-rose-50 text-rose-700 border-rose-200',
  critical: 'bg-red-600 text-white border-red-700',
}

const STATUS_STYLES: Record<TicketStatus, string> = {
  open: 'bg-amber-50 text-amber-700 border-amber-200',
  assigned: 'bg-orange-50 text-orange-700 border-orange-200',
  in_progress: 'bg-blue-50 text-blue-700 border-blue-200',
  escalated: 'bg-rose-50 text-rose-700 border-rose-200',
  reopened: 'bg-amber-100 text-amber-800 border-amber-300',
  resolved: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  closed: 'bg-slate-100 text-slate-600 border-slate-200',
  cancelled: 'bg-slate-100 text-slate-500 border-slate-200',
}

const STATUS_LABELS: Record<TicketStatus, string> = {
  open: 'Pending',
  assigned: 'Assigned',
  in_progress: 'In progress',
  escalated: 'Escalated',
  reopened: 'Reopened',
  resolved: 'Resolved',
  closed: 'Closed',
  cancelled: 'Cancelled',
}

export function SeverityBadge({ level }: { level: SeverityLevel }) {
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-semibold capitalize ${
        SEVERITY_STYLES[level] || SEVERITY_STYLES.medium
      }`}
    >
      {level}
    </span>
  )
}

export function TicketStatusBadge({ status }: { status: string }) {
  const key = (status as TicketStatus) in STATUS_STYLES ? (status as TicketStatus) : 'open'
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${STATUS_STYLES[key]}`}
    >
      {STATUS_LABELS[key] || status}
    </span>
  )
}
