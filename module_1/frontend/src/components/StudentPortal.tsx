import React, { useCallback, useEffect, useRef, useState } from 'react'
import {
  Home,
  MessageCircleQuestion,
  Bot,
  Camera,
  Ticket,
  BookOpen,
  LifeBuoy,
  Mic,
  Square,
  Upload,
  Droplets,
  Zap,
  Wifi,
  Sparkles,
  Utensils,
  ArrowRight,
  CheckCircle2,
  XCircle,
  AlertCircle,
  AlertTriangle,
  Clock,
  MapPin,
  FileText,
  Video,
  Send,
} from 'lucide-react'
import { ApiError, authApi, module1Api, module3Api } from '../api/client'
import { useAuth } from '../context/AuthContext'
import type {
  CircularItem,
  DashboardSummary,
  M3QueryResponse,
  PreviewRouteResponse,
  StaffDirectoryEntry,
  TicketRecord,
  VideoRulesResponse,
} from '../types/api'
import { AppShell, type NavItem } from './AppShell'
import { KLCampusBackdrop } from './KLUniversityHero'
import { OfflineAIAssistant } from './OfflineAIAssistant'
import { SeverityBadge, TicketStatusBadge } from './StatusPill'
import { TicketDrawer } from './TicketDrawer'

type StudentPage = 'overview' | 'ask' | 'offline' | 'report' | 'tickets' | 'rules' | 'support'
type ReportMode = 'text' | 'voice' | 'photo' | 'video'

function getGreeting(): string {
  const hr = new Date().getHours()
  if (hr < 12) return 'Good morning'
  if (hr < 17) return 'Good afternoon'
  return 'Good evening'
}

function detectLocalScopePreview(text: string): string | null {
  const low = text.toLowerCase()
  if (/\b(mess|dining|canteen|breakfast|lunch|dinner|stale food|dal|rice|poha|sambar)\b/.test(low)) {
    return 'Central-Mess (Prof. Meera Iyer — Central Mess Warden)'
  }
  if (/\bhostel[\s\-]*a\b|\bblock[\s\-]*a\b/.test(low)) return 'Hostel-A (Dr. Anitha Rao)'
  if (/\bhostel[\s\-]*b\b|\bblock[\s\-]*b\b/.test(low)) return 'Hostel-B (Dr. R. K. Sharma)'
  if (/\bhostel[\s\-]*c\b|\bblock[\s\-]*c\b/.test(low)) return 'Hostel-C (Dr. Karthik Nair)'
  if (/\b(academic|library|shuttle|bus|main gate|classroom|lab|auditorium)\b/.test(low)) {
    return 'Campus-Common (KL Campus Admin — Campus Desk)'
  }
  return null
}

export function StudentPortal() {
  const { session } = useAuth()
  const [page, setPage] = useState<StudentPage>('overview')
  const [searchQuery, setSearchQuery] = useState('')
  const [summary, setSummary] = useState<DashboardSummary | null>(null)
  const [tickets, setTickets] = useState<TicketRecord[]>([])
  const [circulars, setCirculars] = useState<CircularItem[]>([])
  const [staffDir, setStaffDir] = useState<StaffDirectoryEntry[]>([])
  const [selectedTicket, setSelectedTicket] = useState<TicketRecord | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [similarTickets, setSimilarTickets] = useState<TicketRecord[]>([])

  // Ask a Question (ChromaDB RAG)
  const [askInput, setAskInput] = useState('')
  const [askBusy, setAskBusy] = useState(false)
  const [askRes, setAskRes] = useState<M3QueryResponse | null>(null)
  const [askError, setAskError] = useState<string | null>(null)

  // Report a Problem (4 modes: text, voice, photo, video)
  const [reportMode, setReportMode] = useState<ReportMode>('text')
  const [locationScope, setLocationScope] = useState(session?.user.hostel_block || 'Hostel-B')
  const [roomNumber, setRoomNumber] = useState(session?.user.room_number || '')
  const [textComplaint, setTextComplaint] = useState('')
  const [voiceFile, setVoiceFile] = useState<File | null>(null)
  const [voiceHint, setVoiceHint] = useState('')
  const [recording, setRecording] = useState(false)
  const [recordSecs, setRecordSecs] = useState(0)
  const [photoFile, setPhotoFile] = useState<File | null>(null)
  const [photoPreview, setPhotoPreview] = useState<string | null>(null)
  const [photoNote, setPhotoNote] = useState('')
  const [videoFile, setVideoFile] = useState<File | null>(null)
  const [videoNote, setVideoNote] = useState('')
  const [submitBusy, setSubmitBusy] = useState(false)
  const [submitError, setSubmitError] = useState<string | null>(null)
  const [createdTicket, setCreatedTicket] = useState<TicketRecord | null>(null)
  const [routePreview, setRoutePreview] = useState<PreviewRouteResponse | null>(null)
  const [allowLocationOverride, setAllowLocationOverride] = useState(false)
  const [overrideReason, setOverrideReason] = useState('stt_misheard_or_background_noise')
  const [crossBlockConflict, setCrossBlockConflict] = useState<{
    detected_block: string
    allowed_block: string
    message: string
  } | null>(null)
  const noteInputRef = useRef<HTMLTextAreaElement | HTMLInputElement | null>(null)

  // Ticket Filters
  const [statusFilter, setStatusFilter] = useState('all')
  const [categoryFilter, setCategoryFilter] = useState('all')

  // Campus Rules Orientation Quiz (separated cleanly from complaint reporting!)
  const [rulesSearch, setRulesSearch] = useState('')
  const [quizVideo, setQuizVideo] = useState<File | null>(null)
  const [quizBusy, setQuizBusy] = useState(false)
  const [quizData, setQuizData] = useState<VideoRulesResponse | null>(null)
  const [quizAnswers, setQuizAnswers] = useState<Record<number, string>>({})

  const mediaRecorderRef = useRef<MediaRecorder | null>(null)
  const audioChunksRef = useRef<Blob[]>([])
  const timerRef = useRef<number | null>(null)
  const speechRef = useRef<{ stop: () => void } | null>(null)

  const refreshData = useCallback(async () => {
    setLoadError(null)
    const [sumR, tktR, circR] = await Promise.allSettled([
      module1Api.dashboardSummary(),
      module1Api.listTickets({
        status: statusFilter,
        category: categoryFilter,
        search: searchQuery,
      }),
      module1Api.listCirculars(),
    ])
    const failed: string[] = []
    if (sumR.status === 'fulfilled') setSummary(sumR.value.data)
    else failed.push('summary')
    if (tktR.status === 'fulfilled') setTickets(tktR.value.data.tickets)
    else failed.push('tickets')
    if (circR.status === 'fulfilled') setCirculars(circR.value.data)
    else failed.push('campus rules')
    if (failed.length > 0) {
      setLoadError(`Unable to load ${failed.join(', ')}. Please ensure the helpdesk backend (:8001) is running.`)
    }
  }, [statusFilter, categoryFilter, searchQuery])

  useEffect(() => {
    refreshData()
  }, [refreshData])

  useEffect(() => {
    authApi
      .staffDirectory()
      .then((env) => setStaffDir(env.data))
      .catch(() => {})
  }, [])

  useEffect(() => {
    if (!photoFile) {
      setPhotoPreview(null)
      return
    }
    const url = URL.createObjectURL(photoFile)
    setPhotoPreview(url)
    return () => URL.revokeObjectURL(url)
  }, [photoFile])

  useEffect(() => {
    return () => {
      if (timerRef.current) window.clearInterval(timerRef.current)
    }
  }, [])

  // Debounced similar open-ticket check to avoid duplicate reports
  useEffect(() => {
    if (reportMode !== 'text' || textComplaint.trim().length < 10) {
      setSimilarTickets([])
      return
    }
    const id = window.setTimeout(() => {
      module1Api
        .findSimilarTickets(textComplaint.trim(), locationScope)
        .then((env) => setSimilarTickets(env.data))
        .catch(() => setSimilarTickets([]))
    }, 550)
    return () => window.clearTimeout(id)
  }, [reportMode, textComplaint, locationScope])

  const navItems: NavItem[] = [
    { id: 'overview', label: 'Overview', icon: Home },
    { id: 'ask', label: 'Ask a Question', icon: MessageCircleQuestion, badge: 'M3 · RAG', badgeColor: 'cobalt' },
    { id: 'offline', label: 'Offline AI Bot', icon: Bot, badge: 'M4 · Local', badgeColor: 'emerald' },
    { id: 'report', label: 'Report a Problem', icon: Camera },
    { id: 'tickets', label: 'My Tickets', icon: Ticket },
    { id: 'rules', label: 'Campus Rules', icon: BookOpen },
  ]
  const footerItems: NavItem[] = [{ id: 'support', label: 'Help & Support', icon: LifeBuoy }]

  const firstName = (session?.user.full_name || 'Student').split(' ')[0]

  const openQuickHelp = (categoryPrompt: string) => {
    setPage('report')
    setReportMode('text')
    setCreatedTicket(null)
    setTextComplaint(categoryPrompt)
  }

  const handleAskSubmit = async (e: React.FormEvent, overrideQ?: string) => {
    e.preventDefault()
    const q = (overrideQ ?? askInput).trim()
    if (!q) return
    if (overrideQ) setAskInput(overrideQ)
    setAskBusy(true)
    setAskError(null)
    try {
      const env = await module3Api.query(q, 5)
      setAskRes(env.data)
    } catch {
      try {
        // Graceful fallback to Module 1 circular lookup if M3 (:8003) is offline
        const m1Env = await module1Api.askText(q)
        setAskRes({
          answer: m1Env.data.answer,
          citations: [m1Env.data.source],
          chunks: [],
          abstained: false,
          k: 1,
          provider: m1Env.providerMode,
          chroma_endpoint: 'circular_fallback',
        })
      } catch (err) {
        setAskError(err instanceof ApiError ? err.message : 'Unable to answer policy question right now.')
      }
    } finally {
      setAskBusy(false)
    }
  }

  const startRecording = async () => {
    setSubmitError(null)
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
      setSubmitError('Microphone recording unavailable in this browser. Upload an audio file instead.')
      return
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      const recorder = new MediaRecorder(stream)
      audioChunksRef.current = []
      recorder.ondataavailable = (ev) => {
        if (ev.data.size > 0) audioChunksRef.current.push(ev.data)
      }
      recorder.onstop = () => {
        const blob = new Blob(audioChunksRef.current, { type: recorder.mimeType || 'audio/webm' })
        setVoiceFile(new File([blob], 'voice_complaint.webm', { type: blob.type }))
        stream.getTracks().forEach((t) => t.stop())
      }
      recorder.start()
      mediaRecorderRef.current = recorder
      setRecording(true)
      setRecordSecs(0)
      timerRef.current = window.setInterval(() => setRecordSecs((s) => s + 1), 1000)

      // Optional browser Web Speech live transcription helper
      const SpeechRec =
        (window as unknown as Record<string, unknown>).SpeechRecognition ||
        (window as unknown as Record<string, unknown>).webkitSpeechRecognition
      if (typeof SpeechRec === 'function') {
        try {
          const rec = new (SpeechRec as new () => {
            continuous: boolean
            interimResults: boolean
            lang: string
            onresult: (e: { results: ArrayLike<{ 0: { transcript: string } }> }) => void
            start: () => void
            stop: () => void
          })()
          rec.continuous = true
          rec.interimResults = true
          rec.lang = 'en-IN'
          rec.onresult = (ev) => {
            const texts: string[] = []
            for (let i = 0; i < ev.results.length; i++) {
              texts.push(ev.results[i][0].transcript)
            }
            setVoiceHint(texts.join(' ').trim())
          }
          rec.start()
          speechRef.current = rec
        } catch {
          // ignore if Web Speech unsupported
        }
      }
    } catch {
      setSubmitError('Microphone permission denied. Please upload an audio file or type details.')
    }
  }

  const stopRecording = () => {
    mediaRecorderRef.current?.stop()
    try {
      speechRef.current?.stop()
    } catch {
      // ignore
    }
    setRecording(false)
    if (timerRef.current) {
      window.clearInterval(timerRef.current)
      timerRef.current = null
    }
  }

  const handleReportSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setSubmitError(null)
    setCreatedTicket(null)
    setSubmitBusy(true)

    try {
      const ovrFlag = allowLocationOverride
      const ovrReason = ovrFlag ? overrideReason : undefined
      if (reportMode === 'text') {
        const env = await module1Api.createTextTicket({
          complaint_text: textComplaint.trim(),
          hostel_block: locationScope,
          room_number: roomNumber.trim() || undefined,
          allow_location_override: ovrFlag,
          override_reason: ovrReason,
        })
        setCreatedTicket(env.data)
        setTextComplaint('')
      } else if (reportMode === 'voice') {
        if (!voiceFile) {
          setSubmitError('Please record or upload a voice complaint file first.')
          setSubmitBusy(false)
          return
        }
        const env = await module1Api.submitAudio(
          voiceFile,
          locationScope,
          voiceHint.trim() || undefined,
          ovrFlag,
          ovrReason,
        )
        const fullEnv = await module1Api.getTicket(env.data.ticket.ticket_id)
        setCreatedTicket(fullEnv.data)
        setVoiceFile(null)
        setVoiceHint('')
      } else if (reportMode === 'photo') {
        if (!photoFile) {
          setSubmitError('Please upload a complaint photo first.')
          setSubmitBusy(false)
          return
        }
        const env = await module1Api.createImageTicket(
          photoFile,
          locationScope,
          photoNote.trim() || undefined,
          ovrFlag,
          ovrReason,
        )
        setCreatedTicket(env.data)
        setPhotoFile(null)
        setPhotoNote('')
      } else {
        if (!videoFile) {
          setSubmitError('Please upload a short complaint video first.')
          setSubmitBusy(false)
          return
        }
        const env = await module1Api.createVideoTicket(
          videoFile,
          locationScope,
          videoNote.trim() || undefined,
          ovrFlag,
          ovrReason,
        )
        setCreatedTicket(env.data)
        setVideoFile(null)
        setVideoNote('')
      }
      setCrossBlockConflict(null)
      setAllowLocationOverride(false)
      await refreshData()
    } catch (err) {
      if (err instanceof ApiError) {
        const det = err.details as Record<string, unknown> | undefined
        if (err.code === 'cross_block_detected' && det?.can_override_to_allowed_block) {
          setCrossBlockConflict({
            detected_block: String(det.detected_block || 'another block'),
            allowed_block: String(det.allowed_block || locationScope),
            message: err.message,
          })
          setAllowLocationOverride(false)
          setSubmitError(null)
        } else {
          setSubmitError(err.message)
        }
      } else {
        setSubmitError('Unable to submit complaint.')
      }
    } finally {
      setSubmitBusy(false)
    }
  }

  const handleRunRulesQuiz = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!quizVideo) return
    setQuizBusy(true)
    setQuizAnswers({})
    try {
      const env = await module1Api.analyzeRulesVideo(quizVideo)
      setQuizData(env.data)
    } finally {
      setQuizBusy(false)
    }
  }

  const activeSignalText =
    reportMode === 'text'
      ? textComplaint
      : reportMode === 'voice'
        ? voiceHint
        : reportMode === 'photo'
          ? photoNote
          : videoNote
  const detectedScopeHint = routePreview
    ? `${routePreview.predicted_scope} (${routePreview.assigned_handler})`
    : detectLocalScopePreview(activeSignalText)

  // Live debounced backend preview-route check
  useEffect(() => {
    const t = activeSignalText.trim()
    if (page !== 'report' || t.length < 6) {
      setRoutePreview(null)
      setCrossBlockConflict(null)
      return
    }
    const id = window.setTimeout(() => {
      module1Api
        .previewRoute(t, locationScope)
        .then((env) => {
          setRoutePreview(env.data)
          if (env.data.cross_block_conflict && env.data.can_override_to_allowed_block) {
            setCrossBlockConflict({
              detected_block: env.data.detected_text_block || 'another block',
              allowed_block: env.data.selected_block,
              message: env.data.message,
            })
          } else {
            setCrossBlockConflict(null)
            setAllowLocationOverride(false)
          }
        })
        .catch(() => {})
    }, 380)
    return () => window.clearTimeout(id)
  }, [page, activeSignalText, locationScope])

  const kpis = summary?.kpis

  return (
    <AppShell
      brandTitle="CAMPUS COMMONS"
      brandSubtitle="KL University Helpdesk"
      navItems={navItems}
      footerItems={footerItems}
      activeNav={page}
      onSelectNav={(id) => setPage(id as StudentPage)}
      searchQuery={searchQuery}
      onSearchChange={setSearchQuery}
      scopeLabel={session?.user.hostel_block || 'Hostel-B'}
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
      {/* PAGE 1: OVERVIEW (Matches Reference Image A: Campus Commons!)     */}
      {/* ----------------------------------------------------------------- */}
      {page === 'overview' && (
        <div className="space-y-6">
          {/* Greeting + KL University Architectural Campus Backdrop */}
          <div className="relative overflow-hidden rounded-3xl bg-[#FAF7F2] border border-[#EAE2D3] px-6 py-5 flex flex-wrap items-end justify-between gap-4">
            <KLCampusBackdrop variant="cream" className="absolute inset-0" />
            <div className="relative z-10">
              <h1 className="font-display text-3xl sm:text-4xl font-bold text-[#14223B]">
                {getGreeting()}, <span className="text-[#1D4ED8]">{firstName}.</span>
              </h1>
              <p className="mt-1 text-sm text-slate-600">
                Your campus, running a little smoother.
              </p>
            </div>
            <div className="relative z-10 hidden md:flex items-center gap-2 rounded-2xl bg-white/90 border border-[#EAE2D3] px-4 py-2 text-xs text-slate-600 shadow-xs">
              <MapPin className="h-3.5 w-3.5 text-[#0F2B5B]" />
              <span>
                Home Hostel: <strong className="text-[#0F2B5B]">{session?.user.hostel_block}</strong>
                {session?.user.room_number ? ` · Room ${session.user.room_number}` : ''}
              </span>
            </div>
          </div>

          <div className="grid gap-6 lg:grid-cols-12">
            {/* Left Main Column */}
            <div className="lg:col-span-8 space-y-6">
              {/* Hero Navy Action Bar */}
              <div className="rounded-2xl bg-gradient-to-r from-[#0F2B5B] to-[#174082] text-white p-5 sm:p-6 card-shadow flex flex-wrap items-center justify-between gap-4">
                <div className="space-y-4">
                  <div className="flex items-center gap-2.5">
                    <span className="h-5 w-1 rounded-full bg-[#F59E0B]" />
                    <h2 className="text-lg font-bold tracking-tight">What needs attention?</h2>
                  </div>

                  <div className="flex flex-wrap items-center gap-3">
                    <button
                      type="button"
                      onClick={() => setPage('ask')}
                      className="inline-flex items-center gap-2 rounded-xl bg-white px-4 py-2.5 text-xs font-bold text-[#0F2B5B] hover:bg-blue-50 transition cursor-pointer"
                    >
                      <MessageCircleQuestion className="h-4 w-4" />
                      Ask campus rules
                      <ArrowRight className="h-3.5 w-3.5" />
                    </button>

                    <button
                      type="button"
                      onClick={() => {
                        setPage('report')
                        setReportMode('text')
                      }}
                      className="inline-flex items-center gap-2 rounded-xl bg-[#F05A3A] px-4 py-2.5 text-xs font-bold text-white hover:bg-[#DC4829] transition cursor-pointer"
                    >
                      <Camera className="h-4 w-4" />
                      Report a problem
                      <ArrowRight className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>

                <button
                  type="button"
                  onClick={() => {
                    setPage('report')
                    setReportMode('voice')
                  }}
                  className="flex flex-col items-center gap-1.5 rounded-2xl bg-white/10 hover:bg-white/15 border border-white/15 px-5 py-3.5 transition cursor-pointer"
                >
                  <span className="h-11 w-11 rounded-full bg-[#2563EB] flex items-center justify-center shadow-md">
                    <Mic className="h-5 w-5 text-white" />
                  </span>
                  <span className="text-[11px] font-medium text-blue-100 text-center">
                    Or speak your complaint
                  </span>
                </button>
              </div>

              {/* 3 Pastel KPI Cards */}
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 animate-fade-up">
                <div className="hover-lift rounded-2xl bg-[#FFF0EE] border border-[#FADBD6] p-4 flex items-center gap-3.5">
                  <div className="h-11 w-11 rounded-full bg-[#F05A3A] text-white flex items-center justify-center shrink-0">
                    <AlertCircle className="h-5 w-5" />
                  </div>
                  <div>
                    <div className="text-2xl font-bold text-[#14223B] tabular-nums">
                      {String(kpis?.open_requests ?? 0).padStart(2, '0')}
                    </div>
                    <div className="text-xs font-medium text-slate-600">Open requests</div>
                  </div>
                </div>

                <div className="hover-lift rounded-2xl bg-[#FFF7E6] border border-[#F7E5BF] p-4 flex items-center gap-3.5">
                  <div className="h-11 w-11 rounded-full bg-[#F59E0B] text-white flex items-center justify-center shrink-0">
                    <Clock className="h-5 w-5" />
                  </div>
                  <div>
                    <div className="text-2xl font-bold text-[#14223B] tabular-nums">
                      {String(kpis?.in_progress ?? 0).padStart(2, '0')}
                    </div>
                    <div className="text-xs font-medium text-slate-600">In progress</div>
                  </div>
                </div>

                <div className="hover-lift rounded-2xl bg-[#EAF9F0] border border-[#CBEED9] p-4 flex items-center gap-3.5">
                  <div className="h-11 w-11 rounded-full bg-[#16A34A] text-white flex items-center justify-center shrink-0">
                    <CheckCircle2 className="h-5 w-5" />
                  </div>
                  <div>
                    <div className="text-2xl font-bold text-[#14223B] tabular-nums">
                      {String(kpis?.resolved ?? 0).padStart(2, '0')}
                    </div>
                    <div className="text-xs font-medium text-slate-600">Resolved</div>
                  </div>
                </div>
              </div>

              {/* Your Recent Requests Table */}
              <div className="rounded-2xl bg-white border border-[#E5ECF6] card-shadow overflow-hidden">
                <div className="px-5 py-4 border-b border-[#EEF2F7] flex items-center justify-between">
                  <h3 className="text-sm font-bold text-[#0F2B5B] flex items-center gap-2">
                    <Ticket className="h-4 w-4 text-blue-600" />
                    Your recent requests
                  </h3>
                  <button
                    type="button"
                    onClick={() => setPage('tickets')}
                    className="text-xs font-semibold text-blue-700 hover:underline cursor-pointer"
                  >
                    View all →
                  </button>
                </div>

                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-[#F8FAFC] text-slate-500 border-b border-[#EEF2F7]">
                      <tr>
                        <th className="px-4 py-3 font-semibold">Ticket ID</th>
                        <th className="px-4 py-3 font-semibold">Issue</th>
                        <th className="px-4 py-3 font-semibold">Location</th>
                        <th className="px-4 py-3 font-semibold">Status</th>
                        <th className="px-4 py-3 font-semibold">Date</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#EEF2F7]">
                      {tickets.slice(0, 5).map((t) => (
                        <tr
                          key={t.ticket_id}
                          onClick={() => setSelectedTicket(t)}
                          className="hover:bg-[#F8FAFF] cursor-pointer transition"
                        >
                          <td className="px-4 py-3 font-mono font-semibold text-[#0F2B5B]">
                            #{t.ticket_id}
                          </td>
                          <td className="px-4 py-3 font-medium text-slate-800 max-w-[240px] truncate">
                            {t.title}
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
                        </tr>
                      ))}
                      {tickets.length === 0 && (
                        <tr>
                          <td colSpan={5} className="px-4 py-8 text-center text-slate-500">
                            No requests yet. Click &ldquo;Report a problem&rdquo; to submit one.
                          </td>
                        </tr>
                      )}
                    </tbody>
                  </table>
                </div>
              </div>
            </div>

            {/* Right Column: Campus Bulletin + Quick Help */}
            <div className="lg:col-span-4 space-y-6">
              <div className="rounded-2xl bg-white border border-[#E5ECF6] card-shadow overflow-hidden">
                <div className="bg-[#0F2B5B] text-white px-5 py-3.5 flex items-center gap-2">
                  <BookOpen className="h-4 w-4 text-amber-300" />
                  <h3 className="text-sm font-bold">Campus Bulletin</h3>
                </div>
                <div className="p-4 space-y-3">
                  {circulars.slice(0, 3).map((c) => (
                    <div key={c.id} className="border-b border-slate-100 pb-2.5 last:border-0 last:pb-0">
                      <div className="flex items-center gap-2">
                        <span className="h-2 w-2 rounded-full bg-[#F05A3A] shrink-0" />
                        <span className="text-xs font-bold text-slate-900">{c.title}</span>
                      </div>
                      <p className="mt-1 text-[11px] text-slate-500 line-clamp-2 pl-4">
                        {c.content}
                      </p>
                    </div>
                  ))}
                  <button
                    type="button"
                    onClick={() => setPage('rules')}
                    className="pt-1 text-xs font-semibold text-blue-700 hover:underline cursor-pointer"
                  >
                    Browse hostel rules →
                  </button>
                </div>
              </div>

              <div className="rounded-2xl bg-white border border-[#E5ECF6] card-shadow overflow-hidden">
                <div className="bg-[#0F2B5B] text-white px-5 py-3.5 flex items-center gap-2">
                  <Zap className="h-4 w-4 text-amber-300" />
                  <h3 className="text-sm font-bold">Quick Help</h3>
                </div>
                <div className="p-4 grid grid-cols-2 gap-3">
                  <button
                    type="button"
                    onClick={() =>
                      openQuickHelp(
                        `Water purifier or water supply issue in ${session?.user.hostel_block || 'Hostel-B'} `,
                      )
                    }
                    className="hover-lift flex flex-col items-center justify-center gap-2 rounded-2xl border border-[#E8EDF5] bg-[#F8FBFF] py-4 hover:border-blue-300 hover:bg-blue-50/70 transition cursor-pointer"
                  >
                    <Droplets className="h-6 w-6 text-blue-600" />
                    <span className="text-xs font-semibold text-slate-800">Water</span>
                  </button>

                  <button
                    type="button"
                    onClick={() =>
                      openQuickHelp(
                        `Electrical light or fan issue in ${session?.user.hostel_block || 'Hostel-B'} `,
                      )
                    }
                    className="flex flex-col items-center justify-center gap-2 rounded-2xl border border-[#E8EDF5] bg-[#FFFDF5] py-4 hover:border-amber-300 hover:bg-amber-50/70 transition cursor-pointer"
                  >
                    <Zap className="h-6 w-6 text-amber-500" />
                    <span className="text-xs font-semibold text-slate-800">Electricity</span>
                  </button>

                  <button
                    type="button"
                    onClick={() =>
                      openQuickHelp(
                        `Wi-Fi connection drops in ${session?.user.hostel_block || 'Hostel-B'} `,
                      )
                    }
                    className="flex flex-col items-center justify-center gap-2 rounded-2xl border border-[#E8EDF5] bg-[#F6FAFF] py-4 hover:border-sky-300 hover:bg-sky-50/70 transition cursor-pointer"
                  >
                    <Wifi className="h-6 w-6 text-sky-600" />
                    <span className="text-xs font-semibold text-slate-800">Wi-Fi</span>
                  </button>

                  <button
                    type="button"
                    onClick={() =>
                      openQuickHelp(
                        `Corridor or washroom cleaning needed in ${session?.user.hostel_block || 'Hostel-B'} `,
                      )
                    }
                    className="flex flex-col items-center justify-center gap-2 rounded-2xl border border-[#E8EDF5] bg-[#FFFAF3] py-4 hover:border-orange-300 hover:bg-orange-50/70 transition cursor-pointer"
                  >
                    <Sparkles className="h-6 w-6 text-orange-500" />
                    <span className="text-xs font-semibold text-slate-800">Cleaning</span>
                  </button>

                  <button
                    type="button"
                    onClick={() =>
                      openQuickHelp('Central Mess food quality / dining hygiene issue: ')
                    }
                    className="col-span-2 flex items-center justify-center gap-2 rounded-xl border border-[#E8EDF5] bg-[#FAFBFD] py-2.5 hover:border-emerald-300 hover:bg-emerald-50/50 transition cursor-pointer"
                  >
                    <Utensils className="h-4 w-4 text-emerald-600" />
                    <span className="text-xs font-semibold text-slate-800">
                      Central Mess / Food Hygiene
                    </span>
                  </button>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* ----------------------------------------------------------------- */}
      {/* PAGE 2: ASK A QUESTION (Friendly Policy Assistant via RAG)        */}
      {/* ----------------------------------------------------------------- */}
      {page === 'ask' && (
        <div className="max-w-4xl mx-auto space-y-5">
          <div className="rounded-2xl bg-white border border-[#E5ECF6] card-shadow p-6 space-y-4">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <div className="inline-flex items-center gap-1.5 rounded-full bg-sky-50 border border-sky-200 px-2.5 py-0.5 text-[10px] font-bold uppercase tracking-wider text-sky-800 mb-2">
                  M3 · ChromaDB Policy RAG
                </div>
                <h1 className="font-display text-2xl font-bold text-[#0F2B5B]">
                  Ask Campus Rules &amp; Policies
                </h1>
                <p className="mt-1 text-xs text-slate-600">
                  Document-grounded answers with top-5 retrieved chunks and official circular
                  citations (curfews, mess timings, SLAs, library hours, transport).
                </p>
              </div>
              <button
                type="button"
                onClick={() => setPage('offline')}
                className="rounded-xl border border-emerald-200 bg-emerald-50 px-3 py-1.5 text-[11px] font-semibold text-emerald-800 hover:bg-emerald-100 cursor-pointer"
              >
                Want offline coaching? → M4 Local Bot
              </button>
            </div>

            <div className="flex flex-wrap gap-2">
              {[
                'What is the weekday hostel biometric curfew?',
                'When does Central Mess serve dinner and what is the sick-tray cutoff?',
                'What is the SLA for live electrical sparks or burst pipes?',
                'How late does the Night Safety Van run from Central Library?',
              ].map((sample) => (
                <button
                  key={sample}
                  type="button"
                  onClick={(e) => handleAskSubmit(e, sample)}
                  className="rounded-full border border-[#DCE4F0] bg-[#F8FAFC] px-3 py-1.5 text-xs text-slate-700 hover:border-[#0F2B5B] hover:text-[#0F2B5B] cursor-pointer"
                >
                  {sample}
                </button>
              ))}
            </div>

            <form onSubmit={(e) => handleAskSubmit(e)} className="space-y-3">
              <textarea
                rows={3}
                value={askInput}
                onChange={(e) => setAskInput(e.target.value)}
                placeholder="Ask any question about KL University hostel or campus rules..."
                className="w-full rounded-2xl border border-[#DCE4F0] bg-[#FAFBFD] p-4 text-sm text-slate-900 focus:border-[#0F2B5B] focus:bg-white focus:outline-none"
              />
              {askError && (
                <div className="rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
                  {askError}
                </div>
              )}
              <div className="flex justify-end">
                <button
                  type="submit"
                  disabled={askBusy}
                  className="inline-flex items-center gap-2 rounded-xl bg-[#0F2B5B] px-5 py-2.5 text-xs font-semibold text-white hover:bg-[#173E7E] cursor-pointer disabled:opacity-50"
                >
                  <Send className="h-3.5 w-3.5" />
                  {askBusy ? 'Searching Campus Manuals...' : 'Ask Policy Assistant'}
                </button>
              </div>
            </form>
          </div>

          {askRes && (
            <div className="rounded-2xl bg-white border border-[#E5ECF6] card-shadow p-6 space-y-4">
              <div className="flex items-center justify-between flex-wrap gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-xs font-bold uppercase tracking-wider text-sky-800">
                    {askRes.abstained ? 'Outside Official Policy Scope' : 'Official Policy Answer'}
                  </span>
                  <span className="rounded-full bg-sky-50 border border-sky-200 px-2 py-0.5 text-[10px] font-semibold text-sky-800">
                    {String(askRes.provider_used || askRes.provider || '').toLowerCase().includes('ollama')
                      ? 'RAG · Ollama Fallback'
                      : 'RAG · Gemini'}
                  </span>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {askRes.citations.map((c) => (
                    <span
                      key={c}
                      className="rounded-full bg-blue-50 border border-blue-200 px-2.5 py-0.5 text-[11px] font-medium text-[#0F2B5B]"
                    >
                      {c}
                    </span>
                  ))}
                </div>
              </div>

              <p className="text-sm leading-relaxed text-slate-800">{askRes.answer}</p>

              {askRes.abstained && (
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={() => setPage('report')}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-[#F05A3A] px-4 py-2 text-xs font-semibold text-white cursor-pointer"
                  >
                    Need to report an issue instead? → Report a problem
                  </button>
                  <button
                    type="button"
                    onClick={() => setPage('offline')}
                    className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-700 px-4 py-2 text-xs font-semibold text-white cursor-pointer"
                  >
                    Chat Offline (M4 Local Ollama)
                  </button>
                </div>
              )}

              {askRes.chunks.length > 0 && (
                <details open className="rounded-xl border border-[#DCE4F0] bg-[#FAFBFD] p-3.5 text-xs">
                  <summary className="cursor-pointer font-semibold text-[#0F2B5B]">
                    Sources &amp; Retrieved Passages ({askRes.chunks.length} chunks)
                  </summary>
                  <div className="mt-3 space-y-2">
                    {askRes.chunks.map((ch) => (
                      <div key={ch.chunk_id} className="rounded-lg bg-white border border-slate-200 p-2.5">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="font-semibold text-[#0F2B5B] text-[11px]">
                            {ch.citation}
                          </span>
                          <span className="font-mono text-[10px] text-slate-500">
                            {ch.source_file} · score {ch.score.toFixed(3)}
                          </span>
                        </div>
                        <p className="mt-1 text-slate-600 leading-relaxed">{ch.text}</p>
                      </div>
                    ))}
                  </div>
                </details>
              )}
            </div>
          )}
        </div>
      )}

      {/* ----------------------------------------------------------------- */}
      {/* PAGE 2B: OFFLINE AI BOT (M4 — 100% Local Ollama qwen2.5:1.5b)     */}
      {/* ----------------------------------------------------------------- */}
      {page === 'offline' && (
        <OfflineAIAssistant
          onOpenAskRag={() => setPage('ask')}
          onUseInReport={({ text, blockHint }) => {
            setPage('report')
            setReportMode('text')
            setTextComplaint(text)
            if (
              blockHint &&
              (blockHint === 'Central-Mess' ||
                blockHint === 'Campus-Common' ||
                blockHint === session?.user.hostel_block)
            ) {
              setLocationScope(blockHint)
            }
          }}
        />
      )}

      {/* ----------------------------------------------------------------- */}
      {/* PAGE 3: REPORT A PROBLEM (Text, Voice, Photo, Video — ZERO MCQs!)  */}
      {/* ----------------------------------------------------------------- */}
      {page === 'report' && (
        <div className="max-w-4xl mx-auto space-y-6">
          <div className="rounded-2xl bg-white border border-[#E5ECF6] card-shadow p-6 space-y-5">
            <div>
              <h1 className="font-display text-2xl font-bold text-[#0F2B5B]">
                Report a Campus or Hostel Problem
              </h1>
              <p className="mt-1 text-xs text-slate-600">
                Submit via text, voice recording, photo, or short video clip. Complaints are routed
                automatically to the right Hostel Warden, Central Mess Warden, or Admin Campus Desk.
              </p>
            </div>

            {/* 4-Pill Mode Selector */}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 bg-[#F5F7FB] p-1.5 rounded-2xl border border-[#E5ECF6]">
              {[
                { id: 'text', label: 'Write Complaint', icon: FileText },
                { id: 'voice', label: 'Voice Complaint', icon: Mic },
                { id: 'photo', label: 'Upload Photo', icon: Camera },
                { id: 'video', label: 'Upload Video', icon: Video },
              ].map((m) => {
                const Icon = m.icon
                const active = reportMode === m.id
                return (
                  <button
                    key={m.id}
                    type="button"
                    onClick={() => {
                      setReportMode(m.id as ReportMode)
                      setSubmitError(null)
                    }}
                    className={`flex items-center justify-center gap-2 rounded-xl py-2.5 px-3 text-xs font-semibold transition cursor-pointer ${
                      active
                        ? 'bg-[#0F2B5B] text-white shadow-sm'
                        : 'text-slate-600 hover:text-[#0F2B5B] hover:bg-white'
                    }`}
                  >
                    <Icon className="h-3.5 w-3.5" />
                    <span>{m.label}</span>
                  </button>
                )
              })}
            </div>

            <form onSubmit={handleReportSubmit} className="space-y-4">
              {/* Location Scope & Room */}
              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Issue Location / Block
                  </label>
                  <select
                    value={locationScope}
                    onChange={(e) => {
                      setLocationScope(e.target.value)
                      setAllowLocationOverride(false)
                    }}
                    className="w-full min-h-[42px] rounded-xl border border-[#DCE4F0] bg-[#FAFBFD] px-3.5 py-2 text-xs font-medium text-slate-900"
                  >
                    <option value={session?.user.hostel_block || 'Hostel-A'}>
                      {session?.user.hostel_block || 'Hostel-A'} (My Block)
                    </option>
                    <option value="Central-Mess">Central Mess (Dining / Food)</option>
                    <option value="Campus-Common">Campus Common (Campus-Wide)</option>
                  </select>
                  <p className="mt-1 text-[11px] text-slate-500">
                    Academic, Library &amp; Transport go to <strong>Campus Common</strong>. Hostel
                    room tickets stay locked to <strong>{session?.user.hostel_block || 'Hostel-A'}</strong>.
                  </p>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Room / Floor / Area (optional)
                  </label>
                  <input
                    type="text"
                    value={roomNumber}
                    onChange={(e) => setRoomNumber(e.target.value)}
                    placeholder="e.g., Floor 1, Room 214, Wing 2 Pantry"
                    className="w-full rounded-xl border border-[#DCE4F0] bg-[#FAFBFD] px-3.5 py-2 text-xs text-slate-900"
                  />
                </div>
              </div>

              {detectedScopeHint && (
                <div className="flex items-center gap-2 rounded-xl border border-blue-200 bg-blue-50 px-3.5 py-2 text-xs text-[#0F2B5B]">
                  <MapPin className="h-3.5 w-3.5 shrink-0 text-blue-600" />
                  <span>
                    Smart routing detected: <strong>{detectedScopeHint}</strong>
                  </span>
                </div>
              )}

              {similarTickets.length > 0 && (
                <div className="rounded-xl border border-amber-200 bg-amber-50 px-3.5 py-2.5 text-xs text-amber-900 space-y-1">
                  <div className="font-bold">Similar active request already open:</div>
                  {similarTickets.map((st) => (
                    <div key={st.ticket_id} className="flex items-center justify-between">
                      <span>
                        #{st.ticket_id} · {st.title} ({st.status})
                      </span>
                      <button
                        type="button"
                        onClick={() => setSelectedTicket(st)}
                        className="font-semibold text-[#0F2B5B] underline cursor-pointer"
                      >
                        Inspect
                      </button>
                    </div>
                  ))}
                </div>
              )}

              {/* Mode Inputs */}
              {reportMode === 'text' && (
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Describe the issue
                  </label>
                  <textarea
                    ref={(el) => {
                      noteInputRef.current = el
                    }}
                    rows={4}
                    required
                    value={textComplaint}
                    onChange={(e) => setTextComplaint(e.target.value)}
                    placeholder="e.g., Water purifier not working in Hostel-A Floor 1 pantry..."
                    className="w-full rounded-2xl border border-[#DCE4F0] bg-[#FAFBFD] p-3.5 text-sm text-slate-900 focus:border-[#0F2B5B] focus:bg-white focus:outline-none"
                  />
                </div>
              )}

              {reportMode === 'voice' && (
                <div className="space-y-3">
                  <div className="rounded-2xl border-2 border-dashed border-[#DCE4F0] bg-[#FAFBFD] p-5 text-center space-y-3">
                    <div className="flex flex-wrap items-center justify-center gap-3">
                      {!recording ? (
                        <button
                          type="button"
                          onClick={startRecording}
                          className="inline-flex items-center gap-2 rounded-xl bg-[#0F2B5B] px-4 py-2.5 text-xs font-semibold text-white hover:bg-[#173E7E] cursor-pointer"
                        >
                          <Mic className="h-4 w-4" />
                          Record Live Mic
                        </button>
                      ) : (
                        <button
                          type="button"
                          onClick={stopRecording}
                          className="inline-flex items-center gap-2 rounded-xl bg-rose-600 px-4 py-2.5 text-xs font-semibold text-white cursor-pointer"
                        >
                          <Square className="h-3.5 w-3.5 fill-current" />
                          Stop Recording ({recordSecs}s)
                        </button>
                      )}

                      <label className="inline-flex items-center gap-2 rounded-xl border border-[#DCE4F0] bg-white px-4 py-2.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 cursor-pointer">
                        <Upload className="h-4 w-4" />
                        Upload Audio File
                        <input
                          type="file"
                          accept="audio/*,.wav,.mp3,.webm,.m4a,.ogg"
                          className="hidden"
                          onChange={(e) => setVoiceFile(e.target.files?.[0] || null)}
                        />
                      </label>
                    </div>
                    <p className="text-xs text-slate-500 font-mono">
                      {voiceFile
                        ? `Ready: ${voiceFile.name} (${(voiceFile.size / 1024).toFixed(1)} KB)`
                        : 'Record directly or upload .wav, .mp3, .webm, or .m4a'}
                    </p>
                  </div>

                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1">
                      Transcript / Spoken Summary (auto-filled when browser speech is active, or edit manually)
                    </label>
                    <input
                      ref={(el) => {
                        noteInputRef.current = el
                      }}
                      type="text"
                      value={voiceHint}
                      onChange={(e) => setVoiceHint(e.target.value)}
                      placeholder="Optional spoken note (e.g., Stale rice served in Central Mess dinner)"
                      className="w-full rounded-xl border border-[#DCE4F0] bg-[#FAFBFD] px-3.5 py-2 text-xs"
                    />
                  </div>
                </div>
              )}

              {reportMode === 'photo' && (
                <div className="space-y-3">
                  <div className="rounded-2xl border-2 border-dashed border-[#DCE4F0] bg-[#FAFBFD] p-5 text-center space-y-3">
                    {photoPreview && (
                      <img
                        src={photoPreview}
                        alt="Issue preview"
                        className="mx-auto max-h-48 rounded-xl border border-slate-200 object-contain"
                      />
                    )}
                    <label className="inline-flex items-center gap-2 rounded-xl bg-[#0F2B5B] px-4 py-2.5 text-xs font-semibold text-white hover:bg-[#173E7E] cursor-pointer">
                      <Upload className="h-4 w-4" />
                      Choose Issue Photo (.jpg / .png / .webp)
                      <input
                        type="file"
                        accept="image/*,.jpg,.jpeg,.png,.webp"
                        className="hidden"
                        onChange={(e) => setPhotoFile(e.target.files?.[0] || null)}
                      />
                    </label>
                    <p className="text-xs text-slate-500 font-mono">
                      {photoFile
                        ? `Selected: ${photoFile.name} (${(photoFile.size / 1024).toFixed(1)} KB)`
                        : 'Upload a clear photo of the broken fixture, leak, spark, or mess hygiene issue'}
                    </p>
                  </div>

                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1">
                      Short Description / Location Detail (recommended)
                    </label>
                    <input
                      type="text"
                      value={photoNote}
                      onChange={(e) => setPhotoNote(e.target.value)}
                      placeholder="e.g., Ceiling fan sparking in Hostel-B Room 214"
                      className="w-full rounded-xl border border-[#DCE4F0] bg-[#FAFBFD] px-3.5 py-2 text-xs"
                    />
                  </div>
                </div>
              )}

              {reportMode === 'video' && (
                <div className="space-y-3">
                  <div className="rounded-2xl border-2 border-dashed border-[#DCE4F0] bg-[#FAFBFD] p-5 text-center space-y-3">
                    <label className="inline-flex items-center gap-2 rounded-xl bg-[#0F2B5B] px-4 py-2.5 text-xs font-semibold text-white hover:bg-[#173E7E] cursor-pointer">
                      <Upload className="h-4 w-4" />
                      Choose Issue Video (.mp4 / .mov / .webm)
                      <input
                        type="file"
                        accept="video/*,.mp4,.mov,.webm"
                        className="hidden"
                        onChange={(e) => setVideoFile(e.target.files?.[0] || null)}
                      />
                    </label>
                    <p className="text-xs text-slate-500 font-mono">
                      {videoFile
                        ? `Selected: ${videoFile.name} (${(videoFile.size / 1024).toFixed(1)} KB)`
                        : 'Upload a short video showing the leak, noise, or equipment issue'}
                    </p>
                  </div>

                  <div>
                    <label className="block text-xs font-semibold text-slate-700 mb-1">
                      Description / Complaint Context (optional)
                    </label>
                    <textarea
                      rows={2}
                      value={videoNote}
                      onChange={(e) => setVideoNote(e.target.value)}
                      placeholder="Describe what is happening in the video (e.g., Pipe leaking behind washroom in Hostel-A)..."
                      className="w-full rounded-xl border border-[#DCE4F0] bg-[#FAFBFD] p-2.5 text-xs"
                    />
                  </div>
                </div>
              )}

              {submitError && (
                <div className="rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs text-rose-700">
                  {submitError}
                </div>
              )}

              {crossBlockConflict && (
                <div className="rounded-2xl border border-amber-300 bg-amber-50 p-4 space-y-3 text-xs text-amber-950">
                  <div className="flex items-start gap-2.5">
                    <AlertTriangle className="h-5 w-5 text-amber-600 shrink-0 mt-0.5" />
                    <div className="space-y-1">
                      <div className="font-bold text-sm">
                        Possible location mismatch — heard {crossBlockConflict.detected_block}
                      </div>
                      <p className="text-amber-900 leading-relaxed">
                        {crossBlockConflict.message} Your ticket will{' '}
                        <strong>never</strong> be routed to {crossBlockConflict.detected_block}.
                      </p>
                    </div>
                  </div>
                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      onClick={() => noteInputRef.current?.focus()}
                      className="rounded-xl border border-amber-400 bg-white px-3 py-1.5 font-semibold text-amber-900 hover:bg-amber-100 cursor-pointer"
                    >
                      Edit Transcript &amp; Re-check
                    </button>
                  </div>
                  <label className="flex items-start gap-2.5 rounded-xl bg-white/80 border border-amber-200 px-3 py-2.5 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={allowLocationOverride}
                      onChange={(e) => setAllowLocationOverride(e.target.checked)}
                      className="mt-0.5 h-4 w-4 accent-amber-600 shrink-0"
                    />
                    <span className="leading-snug">
                      Allow this time — mic/AI misheard background noise. Submit strictly to{' '}
                      <strong>{crossBlockConflict.allowed_block}</strong> (logged for Warden audit).
                    </span>
                  </label>
                  {allowLocationOverride && (
                    <select
                      value={overrideReason}
                      onChange={(e) => setOverrideReason(e.target.value)}
                      className="w-full sm:w-auto rounded-lg border border-amber-300 bg-white px-2.5 py-1.5 text-[11px]"
                    >
                      <option value="stt_misheard_or_background_noise">
                        Reason: Mic / STT misheard background noise
                      </option>
                      <option value="typing_typo_in_block_name">
                        Reason: Typo while describing my block
                      </option>
                      <option value="photo_note_misdetected">
                        Reason: Photo description false-matched
                      </option>
                    </select>
                  )}
                </div>
              )}

              <div className="flex justify-end">
                <button
                  type="submit"
                  disabled={
                    submitBusy ||
                    recording ||
                    (Boolean(crossBlockConflict) && !allowLocationOverride)
                  }
                  className="min-h-[44px] inline-flex items-center gap-2 rounded-xl bg-[#F05A3A] px-5 py-2.5 text-xs font-bold text-white hover:bg-[#DC4829] disabled:opacity-50 cursor-pointer"
                >
                  <Send className="h-3.5 w-3.5" />
                  {submitBusy ? 'Routing Ticket...' : 'Submit Routed Ticket'}
                </button>
              </div>
            </form>
          </div>

          {/* Clean Confirmation Card */}
          {createdTicket && (
            <div className="rounded-2xl bg-[#EAF9F0] border border-[#BEE8CD] p-5 space-y-3 card-shadow">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2 text-emerald-800 font-bold text-sm">
                  <CheckCircle2 className="h-5 w-5 text-emerald-600" />
                  Ticket #{createdTicket.ticket_id} Routed Successfully
                </div>
                <div className="flex items-center gap-2">
                  <SeverityBadge level={createdTicket.urgency} />
                  <TicketStatusBadge status={createdTicket.status} />
                </div>
              </div>
              <div className="text-sm font-semibold text-slate-900">{createdTicket.title}</div>
              <p className="text-xs text-slate-700">
                Assigned to <strong>{createdTicket.assigned_handler}</strong> · Target SLA:{' '}
                <strong>{createdTicket.sla_hours} hours</strong>.
              </p>
              {createdTicket.location_override_reason && (
                <p className="text-xs text-amber-800 bg-amber-50 border border-amber-200 rounded-lg px-3 py-1.5">
                  {createdTicket.location_override_reason}
                </p>
              )}
              <div className="flex gap-3 pt-1">
                <button
                  type="button"
                  onClick={() => setSelectedTicket(createdTicket)}
                  className="rounded-xl bg-[#0F2B5B] px-4 py-2 text-xs font-semibold text-white cursor-pointer"
                >
                  View Ticket Details →
                </button>
                <button
                  type="button"
                  onClick={() => setPage('tickets')}
                  className="rounded-xl bg-white border border-slate-200 px-4 py-2 text-xs font-semibold text-slate-700 cursor-pointer"
                >
                  Go to My Tickets
                </button>
              </div>
            </div>
          )}
        </div>
      )}

      {/* ----------------------------------------------------------------- */}
      {/* PAGE 4: MY TICKETS                                                */}
      {/* ----------------------------------------------------------------- */}
      {page === 'tickets' && (
        <div className="space-y-4">
          <div className="rounded-2xl bg-white border border-[#E5ECF6] card-shadow p-4 flex flex-wrap items-center justify-between gap-3">
            <h1 className="font-display text-xl font-bold text-[#0F2B5B]">
              My Requests ({tickets.length})
            </h1>
            <div className="flex flex-wrap gap-2">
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
                <option value="escalated">Escalated</option>
              </select>
              <select
                value={categoryFilter}
                onChange={(e) => setCategoryFilter(e.target.value)}
                className="rounded-xl border border-[#DCE4F0] bg-[#FAFBFD] px-3 py-1.5 text-xs"
              >
                <option value="all">All Categories</option>
                <option value="water_supply">Water / RO</option>
                <option value="plumbing">Plumbing</option>
                <option value="electrical">Electrical</option>
                <option value="mess_food">Mess / Food</option>
                <option value="network">Wi-Fi / Network</option>
                <option value="sanitation">Cleaning</option>
                <option value="carpentry">Carpentry</option>
                <option value="security">Security</option>
              </select>
            </div>
          </div>

          <div className="rounded-2xl bg-white border border-[#E5ECF6] card-shadow overflow-hidden">
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-[#F8FAFC] text-slate-500 border-b border-[#EEF2F7]">
                  <tr>
                    <th className="px-4 py-3 font-semibold">Ticket ID</th>
                    <th className="px-4 py-3 font-semibold">Issue</th>
                    <th className="px-4 py-3 font-semibold">Location</th>
                    <th className="px-4 py-3 font-semibold">Handler</th>
                    <th className="px-4 py-3 font-semibold">Priority</th>
                    <th className="px-4 py-3 font-semibold">Status</th>
                    <th className="px-4 py-3 font-semibold">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#EEF2F7]">
                  {tickets.map((t) => (
                    <tr key={t.ticket_id} className="hover:bg-[#F8FAFF]">
                      <td className="px-4 py-3 font-mono font-bold text-[#0F2B5B]">
                        #{t.ticket_id}
                      </td>
                      <td className="px-4 py-3 font-medium text-slate-900">{t.title}</td>
                      <td className="px-4 py-3 text-slate-600">
                        {t.location_detail || t.assigned_scope}
                      </td>
                      <td className="px-4 py-3 text-slate-600">{t.assigned_handler}</td>
                      <td className="px-4 py-3">
                        <SeverityBadge level={t.urgency} />
                      </td>
                      <td className="px-4 py-3">
                        <TicketStatusBadge status={t.status} />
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
                      <td colSpan={7} className="px-4 py-10 text-center text-slate-500">
                        No requests match your filters.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* ----------------------------------------------------------------- */}
      {/* PAGE 5: CAMPUS RULES + ORIENTATION BRIEFING QUIZ                  */}
      {/* ----------------------------------------------------------------- */}
      {page === 'rules' && (
        <div className="space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h1 className="font-display text-2xl font-bold text-[#0F2B5B]">
                Campus Circulars &amp; Hostel Rules
              </h1>
              <p className="text-xs text-slate-600">
                Official KL University circulars and block notices.
              </p>
            </div>
            <input
              type="text"
              value={rulesSearch}
              onChange={(e) => setRulesSearch(e.target.value)}
              placeholder="Filter rules (curfew, mess, SLA, Wi-Fi)..."
              className="rounded-xl border border-[#DCE4F0] bg-white px-3.5 py-2 text-xs w-64"
            />
          </div>

          <div className="grid gap-4 md:grid-cols-2">
            {circulars
              .filter((c) => {
                const q = rulesSearch.trim().toLowerCase()
                if (!q) return true
                return (
                  c.title.toLowerCase().includes(q) ||
                  c.content.toLowerCase().includes(q) ||
                  c.id.toLowerCase().includes(q)
                )
              })
              .map((c) => (
                <div
                  key={c.id}
                  className="rounded-2xl bg-white border border-[#E5ECF6] card-shadow p-5 space-y-2"
                >
                  <div className="flex items-center justify-between">
                    <span className="rounded-full bg-blue-50 border border-blue-200 px-2.5 py-0.5 font-mono text-[11px] font-semibold text-[#0F2B5B]">
                      {c.id}
                    </span>
                    <span className="text-[11px] text-slate-500 capitalize">{c.category}</span>
                  </div>
                  <h3 className="text-sm font-bold text-slate-900">{c.title}</h3>
                  <p className="text-xs leading-relaxed text-slate-600">{c.content}</p>
                  <div className="text-[11px] text-slate-400 pt-1">{c.source}</div>
                </div>
              ))}
          </div>

          {/* Orientation Video Briefing & Quiz (Separated from Report a Problem!) */}
          <details className="rounded-2xl bg-white border border-[#E5ECF6] card-shadow p-5">
            <summary className="cursor-pointer text-sm font-bold text-[#0F2B5B]">
              Orientation Video Briefing &amp; Policy Awareness Check (Optional Fresher Guide)
            </summary>
            <div className="mt-4 space-y-4">
              <form onSubmit={handleRunRulesQuiz} className="flex flex-wrap items-center gap-3">
                <input
                  type="file"
                  accept="video/*,.mp4,.mov,.webm"
                  onChange={(e) => setQuizVideo(e.target.files?.[0] || null)}
                  className="text-xs"
                />
                <button
                  type="submit"
                  disabled={!quizVideo || quizBusy}
                  className="rounded-xl bg-[#0F2B5B] px-4 py-2 text-xs font-semibold text-white disabled:opacity-40 cursor-pointer"
                >
                  {quizBusy ? 'Generating Briefing...' : 'Generate Rules Summary & Quiz'}
                </button>
              </form>

              {quizData && (
                <div className="space-y-3 pt-2 border-t border-slate-100">
                  <p className="text-xs text-slate-700 leading-relaxed">{quizData.summary}</p>
                  {quizData.mcqs.map((m, idx) => {
                    const picked = quizAnswers[idx]
                    return (
                      <div key={m.question} className="rounded-xl bg-[#FAFBFD] border border-slate-200 p-3 space-y-2">
                        <div className="text-xs font-semibold text-slate-900">
                          {idx + 1}. {m.question}
                        </div>
                        <div className="grid sm:grid-cols-2 gap-2">
                          {m.options.map((opt) => {
                            const ok = opt === m.answer
                            const sel = picked === opt
                            let cls = 'border-slate-200 bg-white text-slate-700'
                            if (picked) {
                              if (ok) cls = 'border-emerald-400 bg-emerald-50 text-emerald-800'
                              else if (sel) cls = 'border-rose-400 bg-rose-50 text-rose-800'
                            }
                            return (
                              <button
                                key={opt}
                                type="button"
                                onClick={() => setQuizAnswers((p) => ({ ...p, [idx]: opt }))}
                                className={`flex items-center justify-between rounded-lg border px-3 py-1.5 text-left text-xs cursor-pointer ${cls}`}
                              >
                                <span>{opt}</span>
                                {picked && ok && <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600" />}
                                {picked && sel && !ok && <XCircle className="h-3.5 w-3.5 text-rose-600" />}
                              </button>
                            )
                          })}
                        </div>
                      </div>
                    )
                  })}
                </div>
              )}
            </div>
          </details>
        </div>
      )}

      {/* ----------------------------------------------------------------- */}
      {/* PAGE 6: HELP & SUPPORT                                            */}
      {/* ----------------------------------------------------------------- */}
      {page === 'support' && (
        <div className="space-y-6">
          <div className="rounded-2xl bg-white border border-[#E5ECF6] card-shadow p-6 space-y-4">
            <h1 className="font-display text-2xl font-bold text-[#0F2B5B]">
              KL University Helpdesk Directory &amp; Emergency Contacts
            </h1>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {staffDir.map((s) => (
                <div
                  key={s.user_id}
                  className="rounded-xl border border-[#E8EDF5] bg-[#FAFBFD] p-4 space-y-1"
                >
                  <div className="text-[11px] font-bold uppercase text-blue-700">
                    {s.assigned_scope} · {s.role}
                  </div>
                  <div className="text-sm font-bold text-slate-900">{s.full_name}</div>
                  <div className="font-mono text-xs text-slate-600">{s.email}</div>
                </div>
              ))}
            </div>
          </div>

          <div className="rounded-2xl bg-white border border-[#E5ECF6] card-shadow p-6 grid sm:grid-cols-3 gap-4 text-xs">
            <div className="rounded-xl bg-rose-50 border border-rose-200 p-4">
              <div className="font-bold text-rose-800">24x7 Health &amp; Ambulance</div>
              <div className="mt-1 text-slate-700">Gate-2 Health Centre · Ext. 1111</div>
            </div>
            <div className="rounded-xl bg-amber-50 border border-amber-200 p-4">
              <div className="font-bold text-amber-800">Chief Warden Control Room</div>
              <div className="mt-1 text-slate-700">24x7 Anti-Ragging &amp; Safety · Ext. 2222</div>
            </div>
            <div className="rounded-xl bg-blue-50 border border-blue-200 p-4">
              <div className="font-bold text-blue-800">Night Safety Van</div>
              <div className="mt-1 text-slate-700">10:30 PM – 1:30 AM · Ext. 4400</div>
            </div>
          </div>
        </div>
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
