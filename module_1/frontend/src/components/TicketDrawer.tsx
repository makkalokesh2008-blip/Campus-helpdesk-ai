import React, { useCallback, useEffect, useState } from 'react'
import {
  X,
  Clock,
  Sparkles,
  Send,
  AlertTriangle,
  ArrowRightLeft,
  RotateCcw,
  UserCheck,
  MapPin,
  Star,
  CheckCircle2,
  Trash2,
} from 'lucide-react'
import { ApiError, module1Api, module2Api } from '../api/client'
import { useAuth } from '../context/AuthContext'
import type { SeverityLevel, TicketEventRecord, TicketRecord, TicketStatus } from '../types/api'
import { SeverityBadge, TicketStatusBadge } from './StatusPill'

interface TicketDrawerProps {
  ticket: TicketRecord | null
  onClose: () => void
  onUpdated: (updated: TicketRecord) => void
  evaluatorMode?: boolean
}

const TONE_PRESETS = {
  Professional: { temperature: 0.35, top_k: 10, top_p: 0.75 },
  Empathetic: { temperature: 0.75, top_k: 20, top_p: 0.9 },
  Urgent: { temperature: 0.25, top_k: 8, top_p: 0.65 },
} as const

export function TicketDrawer({
  ticket,
  onClose,
  onUpdated,
  evaluatorMode = false,
}: TicketDrawerProps) {
  const { session } = useAuth()
  const [events, setEvents] = useState<TicketEventRecord[]>([])
  const [comment, setComment] = useState('')
  const [reopenReason, setReopenReason] = useState('')
  const [showReopen, setShowReopen] = useState(false)
  const [rating, setRating] = useState<number>(5)
  const [feedback, setFeedback] = useState('')
  const [attachment, setAttachment] = useState<{ url: string; mime: string } | null>(null)
  const [status, setStatus] = useState<TicketStatus>('open')
  const [urgency, setUrgency] = useState<SeverityLevel>('medium')
  const [technician, setTechnician] = useState('')
  const [resolutionNote, setResolutionNote] = useState('')
  const [tone, setTone] = useState<keyof typeof TONE_PRESETS>('Professional')
  const [transferScope, setTransferScope] = useState<
    'Hostel-A' | 'Hostel-B' | 'Hostel-C' | 'Central-Mess' | 'Campus-Common'
  >('Hostel-A')
  const [transferReason, setTransferReason] = useState('')
  const [showTransfer, setShowTransfer] = useState(false)
  const [busy, setBusy] = useState(false)
  const [aiBusy, setAiBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const isStaff =
    session?.user.role === 'warden' ||
    session?.user.role === 'admin'

  const loadEvents = useCallback(async (ticketId: string) => {
    try {
      const env = await module1Api.getTicketEvents(ticketId)
      setEvents(env.data)
    } catch {
      setEvents([])
    }
  }, [])

  useEffect(() => {
    if (!ticket) return
    setStatus(ticket.status)
    setUrgency(ticket.urgency)
    setTechnician(ticket.assigned_technician || '')
    setResolutionNote('')
    setError(null)
    setShowTransfer(false)
    setShowReopen(false)
    setRating(ticket.rating || 5)
    setFeedback(ticket.feedback || '')
    loadEvents(ticket.ticket_id)

    let activeUrl: string | null = null
    if (ticket.attachment_relpath) {
      module1Api
        .fetchAttachmentObjectUrl(ticket.ticket_id)
        .then((res) => {
          if (res) {
            activeUrl = res.url
            setAttachment(res)
          }
        })
        .catch(() => {})
    } else {
      setAttachment(null)
    }
    return () => {
      if (activeUrl) URL.revokeObjectURL(activeUrl)
    }
  }, [ticket, loadEvents])

  if (!ticket) return null

  const handleStaffUpdate = async (e: React.FormEvent) => {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const env = await module1Api.updateTicketStatus(ticket.ticket_id, {
        status,
        urgency,
        assigned_technician: technician.trim() || undefined,
        resolution_note: resolutionNote.trim() || undefined,
      })
      setResolutionNote('')
      onUpdated(env.data)
      await loadEvents(ticket.ticket_id)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to update ticket')
    } finally {
      setBusy(false)
    }
  }

  const handleDraftReply = async () => {
    setAiBusy(true)
    setError(null)
    const preset = TONE_PRESETS[tone]
    try {
      const env = await module2Api.draft({
        prompt: `${ticket.category} :`,
        temperature: preset.temperature,
        top_k: preset.top_k,
        top_p: preset.top_p,
        max_new_tokens: 28,
      })
      setResolutionNote(
        `[${tone} Draft] ${env.data.draft} — Assigned scope: ${ticket.assigned_scope}.`,
      )
    } catch {
      setResolutionNote(
        `Dear ${ticket.owner_name}, our ${ticket.department} team is actively handling your ${ticket.assigned_scope} request (#${ticket.ticket_id}).`,
      )
    } finally {
      setAiBusy(false)
    }
  }

  const handleAddComment = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!comment.trim()) return
    setBusy(true)
    setError(null)
    try {
      await module1Api.addTicketComment(ticket.ticket_id, comment.trim())
      setComment('')
      await loadEvents(ticket.ticket_id)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Failed to post comment')
    } finally {
      setBusy(false)
    }
  }

  const handleTransfer = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!transferReason.trim()) return
    setBusy(true)
    setError(null)
    try {
      const env = await module1Api.transferTicket(
        ticket.ticket_id,
        transferScope,
        transferReason.trim(),
      )
      setShowTransfer(false)
      setTransferReason('')
      onUpdated(env.data)
      await loadEvents(ticket.ticket_id)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Transfer failed')
    } finally {
      setBusy(false)
    }
  }

  const handleReopen = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!reopenReason.trim()) return
    setBusy(true)
    setError(null)
    try {
      const env = await module1Api.reopenTicket(ticket.ticket_id, reopenReason.trim())
      setShowReopen(false)
      setReopenReason('')
      onUpdated(env.data)
      await loadEvents(ticket.ticket_id)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to reopen ticket')
    } finally {
      setBusy(false)
    }
  }

  const handleConfirmClose = async (e: React.FormEvent) => {
    e.preventDefault()
    setBusy(true)
    setError(null)
    try {
      const env = await module1Api.confirmCloseTicket(ticket.ticket_id, rating, feedback.trim())
      onUpdated(env.data)
      await loadEvents(ticket.ticket_id)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to confirm ticket closure')
    } finally {
      setBusy(false)
    }
  }

  const handleCancelOpen = async () => {
    setBusy(true)
    setError(null)
    try {
      const env = await module1Api.cancelTicket(ticket.ticket_id)
      onUpdated(env.data)
      await loadEvents(ticket.ticket_id)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to withdraw ticket')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-slate-900/40 backdrop-blur-xs">
      <div className="animate-drawer-in w-full max-w-xl bg-white h-full overflow-y-auto shadow-2xl border-l border-[#E2E8F0] flex flex-col">
        {/* Header */}
        <div className="sticky top-0 z-10 bg-white/95 backdrop-blur-sm border-b border-[#E8EDF5] px-6 py-4 flex items-start justify-between gap-4">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-mono text-xs font-bold text-[#0F2B5B]">
                #{ticket.ticket_id}
              </span>
              <TicketStatusBadge status={ticket.status} />
              <SeverityBadge level={ticket.urgency} />
              {ticket.is_overdue && (
                <span className="inline-flex items-center gap-1 rounded-full bg-rose-100 border border-rose-300 px-2 py-0.5 text-[10px] font-bold text-rose-700">
                  <AlertTriangle className="h-3 w-3" />
                  SLA OVERDUE
                </span>
              )}
              {ticket.needs_review && (
                <span className="inline-flex items-center gap-1 rounded-full bg-amber-100 border border-amber-300 px-2 py-0.5 text-[10px] font-semibold text-amber-800">
                  Needs Review
                </span>
              )}
            </div>
            <h2 className="mt-1.5 text-base font-bold text-slate-900">{ticket.title}</h2>
          </div>

          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700 cursor-pointer"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Body */}
        <div className="p-6 space-y-5 flex-1">
          {error && (
            <div className="rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs text-rose-700">
              {error}
            </div>
          )}

          {ticket.location_override_used && isStaff && (
            <div className="flex items-start gap-2 rounded-xl border border-amber-300 bg-amber-50 px-3.5 py-2.5 text-xs text-amber-900">
              <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5 text-amber-600" />
              <div>
                <div className="font-bold">
                  Override: mic/AI misheard {ticket.detected_text_block || 'another block'}
                </div>
                <div className="mt-0.5 text-amber-800">
                  Locked and routed strictly to{' '}
                  <strong>{ticket.final_routed_block || ticket.assigned_scope}</strong>.{' '}
                  {ticket.location_override_reason}
                </div>
              </div>
            </div>
          )}

          {!ticket.location_override_used && ticket.location_override_reason && (
            <div className="flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-2.5 text-xs text-amber-800">
              <MapPin className="h-4 w-4 shrink-0 mt-0.5 text-amber-600" />
              <span>{ticket.location_override_reason}</span>
            </div>
          )}

          {/* Metadata grid */}
          <div className="grid grid-cols-2 gap-3 text-xs">
            <div className="rounded-xl bg-[#F8FAFC] border border-[#E8EDF5] p-3">
              <div className="text-slate-500 text-[11px]">Reported By</div>
              <div className="mt-0.5 font-semibold text-slate-900">
                {ticket.owner_name} ({ticket.owner_hostel || 'Student'})
              </div>
            </div>
            <div className="rounded-xl bg-[#F8FAFC] border border-[#E8EDF5] p-3">
              <div className="text-slate-500 text-[11px]">Assigned Handler</div>
              <div className="mt-0.5 font-semibold text-[#0F2B5B]">
                {ticket.assigned_handler || ticket.assigned_scope}
              </div>
            </div>
            <div className="rounded-xl bg-[#F8FAFC] border border-[#E8EDF5] p-3">
              <div className="text-slate-500 text-[11px]">Location Scope</div>
              <div className="mt-0.5 font-semibold text-slate-900">
                {ticket.location_detail || ticket.assigned_scope}
              </div>
            </div>
            <div className="rounded-xl bg-[#F8FAFC] border border-[#E8EDF5] p-3">
              <div className="text-slate-500 text-[11px]">Department &amp; SLA</div>
              <div className="mt-0.5 font-semibold text-slate-900">
                {ticket.department} · {ticket.sla_hours || 24}h target
              </div>
            </div>
          </div>

          {/* Summary & Media */}
          <div className="rounded-xl border border-[#E8EDF5] bg-[#FAFBFD] p-4 space-y-2.5">
            <div className="text-xs font-semibold text-slate-700">Complaint Summary</div>
            <p className="text-sm text-slate-800 leading-relaxed">{ticket.summary}</p>
            {ticket.transcript && ticket.transcript !== ticket.summary && (
              <div className="pt-2 border-t border-slate-200/70">
                <div className="text-[11px] font-semibold text-slate-500">Original Note / Transcript</div>
                <p className="mt-0.5 text-xs text-slate-700">{ticket.transcript}</p>
              </div>
            )}
            {attachment?.mime.startsWith('video/') ? (
              <video
                src={attachment.url}
                controls
                className="mt-2 max-h-60 w-full rounded-xl border border-slate-200 bg-black"
              />
            ) : attachment?.mime.startsWith('audio/') ? (
              <audio src={attachment.url} controls className="mt-2 w-full" />
            ) : (attachment?.url || ticket.media_preview_b64) && (
              <img
                src={attachment?.url || ticket.media_preview_b64 || ''}
                alt="Attached complaint"
                className="mt-2 max-h-56 rounded-xl border border-slate-200 object-contain"
              />
            )}
            {ticket.rating && (
              <div className="mt-2 flex items-center gap-2 rounded-xl bg-emerald-50 border border-emerald-200 px-3 py-2 text-xs text-emerald-900">
                <Star className="h-4 w-4 fill-amber-400 text-amber-500" />
                <span>
                  Student Rated <strong>{ticket.rating}/5</strong>
                  {ticket.feedback ? ` — "${ticket.feedback}"` : ''}
                </span>
              </div>
            )}
            {ticket.provider_error && (
              <p className="text-[11px] text-amber-700 bg-amber-50 border border-amber-200 rounded-lg px-2.5 py-1.5">
                AI Note: {ticket.provider_error}
              </p>
            )}
          </div>

          {/* Student Withdraw Open Ticket */}
          {session?.user.role === 'student' && ticket.status === 'open' && (
            <div className="flex items-center justify-between rounded-xl border border-slate-200 bg-slate-50 px-4 py-3 text-xs">
              <span className="text-slate-600">Submitted by mistake or already fixed?</span>
              <button
                type="button"
                onClick={handleCancelOpen}
                disabled={busy}
                className="inline-flex items-center gap-1 rounded-lg border border-rose-200 bg-white px-3 py-1.5 font-semibold text-rose-700 hover:bg-rose-50 cursor-pointer"
              >
                <Trash2 className="h-3.5 w-3.5" />
                Withdraw Request
              </button>
            </div>
          )}

          {/* Student Confirm Resolution + 1-5 Star Rating */}
          {session?.user.role === 'student' && ticket.status === 'resolved' && (
            <form
              onSubmit={handleConfirmClose}
              className="rounded-2xl border border-emerald-200 bg-emerald-50/70 p-4 space-y-3"
            >
              <div className="flex items-center gap-2 text-xs font-bold text-emerald-900">
                <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                Confirm Resolution &amp; Rate Support Quality
              </div>
              <div className="flex items-center gap-1.5">
                {[1, 2, 3, 4, 5].map((n) => (
                  <button
                    key={n}
                    type="button"
                    onClick={() => setRating(n)}
                    className="p-1 cursor-pointer"
                    aria-label={`Rate ${n} stars`}
                  >
                    <Star
                      className={`h-5 w-5 ${
                        n <= rating ? 'fill-amber-400 text-amber-500' : 'text-slate-300'
                      }`}
                    />
                  </button>
                ))}
                <span className="ml-2 text-xs font-semibold text-slate-700">{rating} / 5</span>
              </div>
              <input
                type="text"
                value={feedback}
                onChange={(e) => setFeedback(e.target.value)}
                placeholder="Optional feedback on repair speed & quality..."
                className="w-full rounded-xl border border-emerald-200 bg-white px-3 py-2 text-xs"
              />
              <button
                type="submit"
                disabled={busy}
                className="rounded-xl bg-emerald-600 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-700 cursor-pointer"
              >
                Confirm Resolved &amp; Close Ticket
              </button>
            </form>
          )}

          {/* Student Reopen Option */}
          {session?.user.role === 'student' &&
            (ticket.status === 'resolved' || ticket.status === 'closed') && (
              <div className="rounded-xl border border-[#E8EDF5] p-4 bg-[#FAFBFD]">
                {!showReopen ? (
                  <button
                    type="button"
                    onClick={() => setShowReopen(true)}
                    className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#0F2B5B] hover:underline cursor-pointer"
                  >
                    <RotateCcw className="h-3.5 w-3.5" />
                    Issue still unresolved? Reopen this ticket
                  </button>
                ) : (
                  <form onSubmit={handleReopen} className="space-y-2.5">
                    <input
                      type="text"
                      required
                      value={reopenReason}
                      onChange={(e) => setReopenReason(e.target.value)}
                      placeholder="Explain why the issue needs further attention..."
                      className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs"
                    />
                    <div className="flex gap-2">
                      <button
                        type="submit"
                        disabled={busy}
                        className="rounded-lg bg-[#0F2B5B] px-3 py-1.5 text-xs font-semibold text-white cursor-pointer"
                      >
                        Confirm Reopen
                      </button>
                      <button
                        type="button"
                        onClick={() => setShowReopen(false)}
                        className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs text-slate-600 cursor-pointer"
                      >
                        Cancel
                      </button>
                    </div>
                  </form>
                )}
              </div>
            )}

          {/* Staff Controls (Warden / Admin) */}
          {isStaff && (
            <form
              onSubmit={handleStaffUpdate}
              className="rounded-2xl border border-blue-200 bg-[#F4F8FF] p-4 space-y-3"
            >
              <div className="flex items-center justify-between">
                <span className="text-xs font-bold text-[#0F2B5B] flex items-center gap-1.5">
                  <UserCheck className="h-4 w-4" />
                  Manage &amp; Resolve Ticket
                </span>
                <button
                  type="button"
                  onClick={() => setShowTransfer((p) => !p)}
                  className="inline-flex items-center gap-1 text-[11px] font-semibold text-blue-700 hover:underline cursor-pointer"
                >
                  <ArrowRightLeft className="h-3 w-3" />
                  Transfer Scope
                </button>
              </div>

              <div className="grid grid-cols-2 gap-2.5">
                <div>
                  <label className="block text-[11px] font-semibold text-slate-600 mb-1">
                    Status
                  </label>
                  <select
                    value={status}
                    onChange={(e) => setStatus(e.target.value as TicketStatus)}
                    className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-medium"
                  >
                    <option value="open">Pending (Open)</option>
                    <option value="assigned">Assigned</option>
                    <option value="in_progress">In Progress</option>
                    <option value="escalated">Escalated</option>
                    <option value="resolved">Resolved</option>
                    <option value="closed">Closed</option>
                  </select>
                </div>

                <div>
                  <label className="block text-[11px] font-semibold text-slate-600 mb-1">
                    Priority
                  </label>
                  <select
                    value={urgency}
                    onChange={(e) => setUrgency(e.target.value as SeverityLevel)}
                    className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-medium"
                  >
                    <option value="low">Low</option>
                    <option value="medium">Medium</option>
                    <option value="high">High</option>
                    <option value="critical">Critical</option>
                  </select>
                </div>
              </div>

              <div>
                <label className="block text-[11px] font-semibold text-slate-600 mb-1">
                  Assign Maintenance Technician / Staff
                </label>
                <input
                  type="text"
                  list="kl-tech-presets"
                  value={technician}
                  onChange={(e) => setTechnician(e.target.value)}
                  placeholder="e.g., Electrician Team-B, RO Technician, Plumber Ramesh"
                  className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs"
                />
                <datalist id="kl-tech-presets">
                  <option value="RO Technician Team" />
                  <option value="Electrician Team" />
                  <option value="Plumber Ramesh" />
                  <option value="Housekeeping Crew" />
                  <option value="Pest Control Team" />
                  <option value="CNSC Wi-Fi Engineer" />
                  <option value="Carpentry Unit" />
                  <option value="Mess Inspection Officer" />
                </datalist>
              </div>

              <div>
                <div className="flex items-center justify-between mb-1">
                  <label className="text-[11px] font-semibold text-slate-600">
                    Resolution / Progress Note
                  </label>
                  <div className="flex items-center gap-1.5">
                    <select
                      value={tone}
                      onChange={(e) => setTone(e.target.value as keyof typeof TONE_PRESETS)}
                      className="rounded-lg border border-blue-200 bg-white px-2 py-0.5 text-[10px] font-semibold text-[#0F2B5B]"
                    >
                      <option value="Professional">Professional</option>
                      <option value="Empathetic">Empathetic</option>
                      <option value="Urgent">Urgent</option>
                    </select>
                    <button
                      type="button"
                      onClick={handleDraftReply}
                      disabled={aiBusy}
                      className="inline-flex items-center gap-1 rounded-lg bg-white border border-blue-200 px-2.5 py-0.5 text-[11px] font-semibold text-blue-700 hover:bg-blue-50 cursor-pointer"
                    >
                      <Sparkles className="h-3 w-3" />
                      {aiBusy ? 'Drafting...' : 'Draft Reply with AI'}
                    </button>
                  </div>
                </div>
                <textarea
                  rows={2}
                  value={resolutionNote}
                  onChange={(e) => setResolutionNote(e.target.value)}
                  placeholder="Add resolution summary or dispatch update..."
                  className="w-full rounded-xl border border-slate-200 bg-white p-2.5 text-xs"
                />
              </div>

              <button
                type="submit"
                disabled={busy}
                className="w-full rounded-xl bg-[#0F2B5B] py-2 text-xs font-semibold text-white hover:bg-[#173E7E] cursor-pointer disabled:opacity-50"
              >
                {busy ? 'Saving Changes...' : 'Save Ticket Update'}
              </button>
            </form>
          )}

          {isStaff && showTransfer && (
            <form
              onSubmit={handleTransfer}
              className="rounded-2xl border border-amber-200 bg-amber-50 p-4 space-y-2.5"
            >
              <div className="text-xs font-bold text-amber-900">
                Escalate / Transfer to Another Scope
              </div>
              <select
                value={transferScope}
                onChange={(e) =>
                  setTransferScope(
                    e.target.value as
                      | 'Hostel-A'
                      | 'Hostel-B'
                      | 'Hostel-C'
                      | 'Central-Mess'
                      | 'Campus-Common',
                  )
                }
                className="w-full rounded-xl border border-amber-200 bg-white px-3 py-2 text-xs"
              >
                <option value="Hostel-A">Hostel-A Warden</option>
                <option value="Hostel-B">Hostel-B Warden</option>
                <option value="Hostel-C">Hostel-C Warden</option>
                <option value="Central-Mess">Central Mess Warden</option>
                <option value="Campus-Common">Admin Campus Desk (Campus-Common)</option>
              </select>
              <input
                type="text"
                required
                value={transferReason}
                onChange={(e) => setTransferReason(e.target.value)}
                placeholder="Mandatory transfer reason (logged to audit trail)..."
                className="w-full rounded-xl border border-amber-200 bg-white px-3 py-2 text-xs"
              />
              <button
                type="submit"
                disabled={busy}
                className="rounded-xl bg-amber-600 px-4 py-1.5 text-xs font-semibold text-white cursor-pointer"
              >
                Confirm Transfer
              </button>
            </form>
          )}

          {/* Activity Timeline + Comments */}
          <div className="space-y-3">
            <div className="text-xs font-bold text-[#0F2B5B] flex items-center gap-1.5">
              <Clock className="h-3.5 w-3.5" />
              Activity Timeline ({events.length})
            </div>

            <div className="space-y-2">
              {events.map((ev) => (
                <div
                  key={ev.event_id}
                  className="rounded-xl border border-[#E8EDF5] bg-[#FAFBFD] p-3 text-xs"
                >
                  <div className="flex items-center justify-between font-semibold text-[#0F2B5B]">
                    <span className="capitalize">{ev.event_type.replace('_', ' ')}</span>
                    <span className="text-[10px] font-normal text-slate-500 uppercase">
                      {ev.actor_role}
                    </span>
                  </div>
                  <div className="mt-1 text-slate-700">
                    {typeof ev.details.comment === 'string'
                      ? ev.details.comment
                      : typeof ev.details.resolution_note === 'string' && ev.details.resolution_note
                        ? ev.details.resolution_note
                        : ev.event_type === 'status_updated'
                          ? `Status changed: ${String(ev.details.previous_status)} → ${String(ev.details.new_status)}`
                          : ev.event_type === 'scope_transferred'
                            ? `Transferred ${String(ev.details.from_scope)} → ${String(ev.details.to_scope)} (${String(ev.details.reason)})`
                            : `Ticket routed to ${String(ev.details.assigned_scope || ticket.assigned_scope)}`}
                  </div>
                  <div className="mt-1 text-[10px] text-slate-400">
                    {new Date(ev.timestamp).toLocaleString()}
                  </div>
                </div>
              ))}
            </div>

            <form onSubmit={handleAddComment} className="flex gap-2">
              <input
                type="text"
                value={comment}
                onChange={(e) => setComment(e.target.value)}
                placeholder="Write a follow-up comment..."
                className="flex-1 rounded-xl border border-[#DCE4F0] bg-[#FAFBFD] px-3 py-2 text-xs focus:border-[#0F2B5B] focus:bg-white focus:outline-none"
              />
              <button
                type="submit"
                disabled={busy || !comment.trim()}
                className="inline-flex items-center gap-1 rounded-xl bg-[#0F2B5B] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#173E7E] disabled:opacity-40 cursor-pointer"
              >
                <Send className="h-3.5 w-3.5" />
                Send
              </button>
            </form>
          </div>

          {evaluatorMode && (
            <details className="rounded-xl border border-slate-200 bg-slate-950 text-slate-200 p-3 text-[11px]">
              <summary className="cursor-pointer font-mono text-amber-300">
                Evaluator Raw Ticket JSON
              </summary>
              <pre className="mt-2 overflow-auto font-mono text-[10px]">
                {JSON.stringify(ticket, null, 2)}
              </pre>
            </details>
          )}
        </div>
      </div>
    </div>
  )
}
