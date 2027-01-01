import type {
  AdminDiagnostics,
  AllowlistEntry,
  ApiCallEnvelope,
  AudioComplaintResponse,
  CircularItem,
  DashboardSummary,
  ImageComplaintResponse,
  M2ClassifyResponse,
  M2DraftResponse,
  M2SummarizeResponse,
  M3EvalReport,
  M3QueryResponse,
  M4ChatMode,
  M4ChatResponse,
  M4EvalReport,
  M4ModelCardResponse,
  M4RouteResponse,
  M4SessionDetail,
  M4SessionSummary,
  M4StatusResponse,
  PreviewRouteResponse,
  SeverityLevel,
  StaffDirectoryEntry,
  TextAnswerResponse,
  TicketEventRecord,
  TicketListResponse,
  TicketRecord,
  TicketStatus,
  TokenResponse,
  UserPublic,
  VideoRulesResponse,
} from '../types/api'

// Relative paths work across both Vite dev proxy (:5173) and Docker Nginx gateway (:80)
export const AUTH_PREFIX = import.meta.env.VITE_AUTH_API_URL ?? '/api'
export const M1_PREFIX = import.meta.env.VITE_MODULE1_API_URL ?? ''
export const M2_PREFIX = import.meta.env.VITE_MODULE2_API_URL ?? ''
export const M3_PREFIX = import.meta.env.VITE_MODULE3_API_URL ?? ''
export const M4_PREFIX = import.meta.env.VITE_MODULE4_API_URL ?? ''

export interface StoredSession {
  accessToken: string
  refreshToken: string
  expiresAt: number
  user: UserPublic
}

const SESSION_KEY = 'kl_campus_helpdesk_session_v3'

export function loadSession(): StoredSession | null {
  try {
    const raw = localStorage.getItem(SESSION_KEY)
    if (!raw) return null
    return JSON.parse(raw) as StoredSession
  } catch {
    return null
  }
}

export function saveSession(session: StoredSession | null): void {
  if (!session) {
    localStorage.removeItem(SESSION_KEY)
    return
  }
  localStorage.setItem(SESSION_KEY, JSON.stringify(session))
}

export function tokenResponseToSession(res: TokenResponse): StoredSession {
  return {
    accessToken: res.access_token,
    refreshToken: res.refresh_token,
    expiresAt: Date.now() + res.expires_in * 1000,
    user: res.user,
  }
}

export class ApiError extends Error {
  status: number
  code: string
  details?: unknown

  constructor(message: string, status: number, code = 'API_ERROR', details?: unknown) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.details = details
  }
}

type SessionListener = (session: StoredSession | null) => void
let sessionListener: SessionListener | null = null
let refreshInFlight: Promise<StoredSession | null> | null = null

export function registerSessionListener(listener: SessionListener): void {
  sessionListener = listener
}

async function parseErrorResponse(res: Response): Promise<ApiError> {
  try {
    const body = await res.json()
    if (body?.error?.message) {
      return new ApiError(
        body.error.message,
        res.status,
        body.error.code || `HTTP_${res.status}`,
        body.error.details ?? body.error,
      )
    }
    if (body?.detail) {
      if (typeof body.detail === 'object') {
        const msg = body.detail.message || JSON.stringify(body.detail)
        const code = body.detail.code || `HTTP_${res.status}`
        return new ApiError(msg, res.status, code, body.detail)
      }
      return new ApiError(String(body.detail), res.status, `HTTP_${res.status}`)
    }
  } catch {
    // ignore non-json parse failure
  }
  return new ApiError(`Request failed with HTTP ${res.status}`, res.status)
}

export async function refreshAccessToken(): Promise<StoredSession | null> {
  if (refreshInFlight) return refreshInFlight

  refreshInFlight = (async () => {
    const current = loadSession()
    if (!current?.refreshToken) return null

    const res = await fetch(`${AUTH_PREFIX}/auth/refresh`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ refresh_token: current.refreshToken }),
    })

    if (!res.ok) {
      saveSession(null)
      sessionListener?.(null)
      return null
    }

    const tokenRes = (await res.json()) as TokenResponse
    const updated = tokenResponseToSession(tokenRes)
    saveSession(updated)
    sessionListener?.(updated)
    return updated
  })()

  try {
    return await refreshInFlight
  } finally {
    refreshInFlight = null
  }
}

async function requestWithAuth<T>(
  baseUrl: string,
  path: string,
  init: RequestInit = {},
  retryOn401 = true,
): Promise<ApiCallEnvelope<T>> {
  const session = loadSession()
  const headers = new Headers(init.headers)
  if (session?.accessToken) {
    headers.set('Authorization', `Bearer ${session.accessToken}`)
  }

  const started = performance.now()
  let res: Response
  try {
    res = await fetch(`${baseUrl}${path}`, {
      ...init,
      headers,
    })
  } catch {
    throw new ApiError(
      'Unable to connect to the backend service. Ensure services are running.',
      503,
      'SERVICE_UNREACHABLE',
    )
  }

  if (res.status === 401 && retryOn401 && session?.refreshToken) {
    const refreshed = await refreshAccessToken()
    if (refreshed?.accessToken) {
      return requestWithAuth<T>(baseUrl, path, init, false)
    }
  }

  if (!res.ok) {
    throw await parseErrorResponse(res)
  }

  const data = (await res.json()) as T
  return {
    data,
    status: res.status,
    providerMode: res.headers.get('X-Provider-Mode') || 'direct',
    storageBackend: res.headers.get('X-Storage-Backend') || 'unknown',
    latencyMs: Math.round(performance.now() - started),
    endpoint: path,
  }
}

export const authApi = {
  async login(email: string, password: string): Promise<StoredSession> {
    const res = await fetch(`${AUTH_PREFIX}/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password }),
    })
    if (!res.ok) throw await parseErrorResponse(res)
    const data = (await res.json()) as TokenResponse
    const session = tokenResponseToSession(data)
    saveSession(session)
    sessionListener?.(session)
    return session
  },

  async registerStudent(payload: {
    email: string
    password: string
    first_name: string
    last_name: string
    full_name?: string
    hostel_block: 'Hostel-A' | 'Hostel-B' | 'Hostel-C'
    roll_number: string
    room_number?: string
  }): Promise<StoredSession> {
    const res = await fetch(`${AUTH_PREFIX}/auth/register`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        ...payload,
        full_name: payload.full_name || `${payload.first_name} ${payload.last_name}`.trim(),
        role: 'student',
      }),
    })
    if (!res.ok) throw await parseErrorResponse(res)
    const data = (await res.json()) as TokenResponse
    const session = tokenResponseToSession(data)
    saveSession(session)
    sessionListener?.(session)
    return session
  },

  async logout(refreshToken: string | undefined): Promise<void> {
    if (refreshToken) {
      try {
        await fetch(`${AUTH_PREFIX}/auth/logout`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ refresh_token: refreshToken }),
        })
      } catch {
        // best-effort revocation
      }
    }
    saveSession(null)
    sessionListener?.(null)
  },

  changePassword(current_password: string, new_password: string) {
    return requestWithAuth<{ status: string }>(AUTH_PREFIX, '/auth/change-password', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ current_password, new_password }),
    })
  },

  staffDirectory() {
    return requestWithAuth<StaffDirectoryEntry[]>(AUTH_PREFIX, '/auth/staff-directory')
  },
}

export const module1Api = {
  askText(question: string) {
    return requestWithAuth<TextAnswerResponse>(M1_PREFIX, '/api/v1/m1/text', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question }),
    })
  },

  previewRoute(text: string, selected_block?: string) {
    return requestWithAuth<PreviewRouteResponse>(M1_PREFIX, '/api/v1/m1/tickets/preview-route', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text, selected_block }),
    })
  },

  submitAudio(
    file: File,
    hostelBlock?: string,
    transcriptHint?: string,
    allowLocationOverride?: boolean,
    overrideReason?: string,
  ) {
    const form = new FormData()
    form.append('file', file)
    if (hostelBlock) form.append('hostel_block', hostelBlock)
    if (transcriptHint) form.append('transcript_hint', transcriptHint)
    if (allowLocationOverride) form.append('allow_location_override', 'true')
    if (overrideReason) form.append('override_reason', overrideReason)
    return requestWithAuth<AudioComplaintResponse>(M1_PREFIX, '/api/v1/m1/audio', {
      method: 'POST',
      body: form,
    })
  },

  analyzeRulesVideo(file: File, contextNote?: string) {
    const form = new FormData()
    form.append('file', file)
    if (contextNote) form.append('context_note', contextNote)
    return requestWithAuth<VideoRulesResponse>(M1_PREFIX, '/api/v1/m1/video', {
      method: 'POST',
      body: form,
    })
  },

  analyzeImage(
    file: File,
    hostelBlock?: string,
    descriptionHint?: string,
    allowLocationOverride?: boolean,
    overrideReason?: string,
  ) {
    const form = new FormData()
    form.append('file', file)
    if (hostelBlock) form.append('hostel_block', hostelBlock)
    if (descriptionHint) form.append('description_hint', descriptionHint)
    if (allowLocationOverride) form.append('allow_location_override', 'true')
    if (overrideReason) form.append('override_reason', overrideReason)
    return requestWithAuth<ImageComplaintResponse>(M1_PREFIX, '/api/v1/m1/image', {
      method: 'POST',
      body: form,
    })
  },

  createTextTicket(payload: {
    complaint_text: string
    hostel_block?: string
    room_number?: string
    allow_location_override?: boolean
    override_reason?: string
  }) {
    return requestWithAuth<TicketRecord>(M1_PREFIX, '/api/v1/tickets/text', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    })
  },

  createImageTicket(
    file: File,
    hostelBlock?: string,
    descriptionHint?: string,
    allowLocationOverride?: boolean,
    overrideReason?: string,
  ) {
    const form = new FormData()
    form.append('file', file)
    if (hostelBlock) form.append('hostel_block', hostelBlock)
    if (descriptionHint) form.append('description_hint', descriptionHint)
    if (allowLocationOverride) form.append('allow_location_override', 'true')
    if (overrideReason) form.append('override_reason', overrideReason)
    return requestWithAuth<TicketRecord>(M1_PREFIX, '/api/v1/tickets/image', {
      method: 'POST',
      body: form,
    })
  },

  createVideoTicket(
    file: File,
    hostelBlock?: string,
    contextNote?: string,
    allowLocationOverride?: boolean,
    overrideReason?: string,
  ) {
    const form = new FormData()
    form.append('file', file)
    if (hostelBlock) form.append('hostel_block', hostelBlock)
    if (contextNote) form.append('context_note', contextNote)
    if (allowLocationOverride) form.append('allow_location_override', 'true')
    if (overrideReason) form.append('override_reason', overrideReason)
    return requestWithAuth<TicketRecord>(M1_PREFIX, '/api/v1/tickets/video', {
      method: 'POST',
      body: form,
    })
  },

  listTickets(filters?: {
    category?: string
    urgency?: string
    status?: string
    scope?: string
    needs_review?: boolean
    search?: string
  }) {
    const params = new URLSearchParams()
    if (filters?.category && filters.category !== 'all') params.set('category', filters.category)
    if (filters?.urgency && filters.urgency !== 'all') params.set('urgency', filters.urgency)
    if (filters?.status && filters.status !== 'all') params.set('status', filters.status)
    if (filters?.scope && filters.scope !== 'all') params.set('scope', filters.scope)
    if (filters?.needs_review) params.set('needs_review', 'true')
    if (filters?.search?.trim()) params.set('search', filters.search.trim())
    const qs = params.toString()
    return requestWithAuth<TicketListResponse>(
      M1_PREFIX,
      `/api/v1/tickets${qs ? `?${qs}` : ''}`,
    )
  },

  getTicket(ticketId: string) {
    return requestWithAuth<TicketRecord>(
      M1_PREFIX,
      `/api/v1/tickets/${encodeURIComponent(ticketId)}`,
    )
  },

  getTicketEvents(ticketId: string) {
    return requestWithAuth<TicketEventRecord[]>(
      M1_PREFIX,
      `/api/v1/tickets/${encodeURIComponent(ticketId)}/events`,
    )
  },

  addTicketComment(ticketId: string, comment: string) {
    return requestWithAuth<TicketEventRecord>(
      M1_PREFIX,
      `/api/v1/tickets/${encodeURIComponent(ticketId)}/comments`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ comment }),
      },
    )
  },

  reopenTicket(ticketId: string, reason: string) {
    return requestWithAuth<TicketRecord>(
      M1_PREFIX,
      `/api/v1/tickets/${encodeURIComponent(ticketId)}/reopen`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ reason }),
      },
    )
  },

  confirmCloseTicket(ticketId: string, rating: number, feedback?: string) {
    return requestWithAuth<TicketRecord>(
      M1_PREFIX,
      `/api/v1/tickets/${encodeURIComponent(ticketId)}/confirm-close`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ rating, feedback: feedback || undefined }),
      },
    )
  },

  cancelTicket(ticketId: string) {
    return requestWithAuth<TicketRecord>(
      M1_PREFIX,
      `/api/v1/tickets/${encodeURIComponent(ticketId)}/cancel`,
      { method: 'PATCH' },
    )
  },

  findSimilarTickets(text: string, hostelBlock?: string) {
    const params = new URLSearchParams({ text })
    if (hostelBlock) params.set('hostel_block', hostelBlock)
    return requestWithAuth<TicketRecord[]>(M1_PREFIX, `/api/v1/tickets/similar?${params.toString()}`)
  },

  async fetchAttachmentObjectUrl(ticketId: string): Promise<{ url: string; mime: string } | null> {
    const session = loadSession()
    const res = await fetch(
      `${M1_PREFIX}/api/v1/tickets/${encodeURIComponent(ticketId)}/attachment`,
      {
        headers: session?.accessToken ? { Authorization: `Bearer ${session.accessToken}` } : {},
      },
    )
    if (!res.ok) return null
    const blob = await res.blob()
    return { url: URL.createObjectURL(blob), mime: blob.type || 'application/octet-stream' }
  },

  updateTicketStatus(
    ticketId: string,
    payload: {
      status?: TicketStatus
      urgency?: SeverityLevel
      assigned_department?: string
      assigned_handler?: string
      assigned_technician?: string
      resolution_note?: string
    },
  ) {
    return requestWithAuth<TicketRecord>(
      M1_PREFIX,
      `/api/v1/tickets/${encodeURIComponent(ticketId)}`,
      {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      },
    )
  },

  transferTicket(
    ticketId: string,
    target_scope: 'Hostel-A' | 'Hostel-B' | 'Hostel-C' | 'Central-Mess' | 'Campus-Common',
    reason: string,
  ) {
    return requestWithAuth<TicketRecord>(
      M1_PREFIX,
      `/api/v1/tickets/${encodeURIComponent(ticketId)}/transfer`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ target_scope, reason }),
      },
    )
  },

  async downloadCsv() {
    const session = loadSession()
    const res = await fetch(`${M1_PREFIX}/api/v1/tickets/export/csv`, {
      headers: session?.accessToken ? { Authorization: `Bearer ${session.accessToken}` } : {},
    })
    if (!res.ok) throw await parseErrorResponse(res)
    const blob = await res.blob()
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = 'campus_tickets.csv'
    a.click()
    URL.revokeObjectURL(url)
  },

  dashboardSummary() {
    return requestWithAuth<DashboardSummary>(M1_PREFIX, '/api/v1/dashboard/summary')
  },

  notifications(limit = 15) {
    return requestWithAuth<TicketEventRecord[]>(M1_PREFIX, `/api/v1/notifications?limit=${limit}`)
  },

  listCirculars() {
    return requestWithAuth<CircularItem[]>(M1_PREFIX, '/api/v1/circulars')
  },

  postBulletin(payload: CircularItem) {
    return requestWithAuth<CircularItem>(M1_PREFIX, '/api/v1/block-notices', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    })
  },
}

export const adminApi = {
  diagnostics() {
    return requestWithAuth<AdminDiagnostics>(M1_PREFIX, '/api/v1/admin/diagnostics')
  },
  listAuditEvents(limit = 100) {
    return requestWithAuth<TicketEventRecord[]>(
      M1_PREFIX,
      `/api/v1/admin/audit-events?limit=${limit}`,
    )
  },
  listUsers() {
    return requestWithAuth<UserPublic[]>(M1_PREFIX, '/api/v1/admin/users')
  },
  provisionWarden(payload: {
    email: string
    password: string
    full_name: string
    hostel_block: 'Hostel-A' | 'Hostel-B' | 'Hostel-C' | 'Central-Mess'
  }) {
    return requestWithAuth<UserPublic>(M1_PREFIX, '/api/v1/admin/wardens', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    })
  },
  transferStudentHostel(
    userId: string,
    payload: { hostel_block: 'Hostel-A' | 'Hostel-B' | 'Hostel-C'; reason: string },
  ) {
    return requestWithAuth<UserPublic>(
      M1_PREFIX,
      `/api/v1/admin/users/${encodeURIComponent(userId)}/hostel`,
      {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      },
    )
  },
  setUserActive(userId: string, isActive: boolean) {
    return requestWithAuth<UserPublic>(
      M1_PREFIX,
      `/api/v1/admin/users/${encodeURIComponent(userId)}/active`,
      {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ is_active: isActive }),
      },
    )
  },
  listAllowlist() {
    return requestWithAuth<AllowlistEntry[]>(M1_PREFIX, '/api/v1/admin/allowlist')
  },
  upsertAllowlist(payload: {
    email: string
    full_name: string
    hostel_block: string
    roll_number?: string
    active: boolean
  }) {
    return requestWithAuth<AllowlistEntry>(M1_PREFIX, '/api/v1/admin/allowlist', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    })
  },
  deleteAllowlist(email: string) {
    return requestWithAuth<{ deleted: boolean }>(
      M1_PREFIX,
      `/api/v1/admin/allowlist/${encodeURIComponent(email)}`,
      { method: 'DELETE' },
    )
  },
  listCirculars() {
    return requestWithAuth<CircularItem[]>(M1_PREFIX, '/api/v1/admin/circulars')
  },
  upsertCircular(payload: CircularItem) {
    return requestWithAuth<CircularItem>(M1_PREFIX, '/api/v1/admin/circulars', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    })
  },
  deleteCircular(circularId: string) {
    return requestWithAuth<{ deleted: boolean }>(
      M1_PREFIX,
      `/api/v1/admin/circulars/${encodeURIComponent(circularId)}`,
      { method: 'DELETE' },
    )
  },
}

export const module2Api = {
  classify(text: string) {
    return requestWithAuth<M2ClassifyResponse>(M2_PREFIX, '/api/v1/m2/classify', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text }),
    })
  },
  draft(payload: {
    prompt: string
    temperature: number
    top_k: number
    top_p: number
    max_new_tokens?: number
  }) {
    return requestWithAuth<M2DraftResponse>(M2_PREFIX, '/api/v1/m2/draft', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    })
  },
  summarize(complaint_text: string) {
    return requestWithAuth<M2SummarizeResponse>(M2_PREFIX, '/api/v1/m2/summarize', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ complaint_text }),
    })
  },
  metrics() {
    return requestWithAuth<Record<string, unknown>>(M2_PREFIX, '/api/v1/m2/metrics')
  },
}

export const module3Api = {
  ingest(chunk_size = 400, chunk_overlap = 60) {
    return requestWithAuth<Record<string, unknown>>(M3_PREFIX, '/api/v1/m3/ingest', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ chunk_size, chunk_overlap }),
    })
  },
  query(question: string, k = 5) {
    return requestWithAuth<M3QueryResponse>(M3_PREFIX, '/api/v1/m3/query', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question, k }),
    })
  },
  evalReport() {
    return requestWithAuth<M3EvalReport>(M3_PREFIX, '/api/v1/m3/eval')
  },
}

export const module4Api = {
  status() {
    return requestWithAuth<M4StatusResponse>(M4_PREFIX, '/api/v1/m4/status')
  },
  chat(payload: {
    message: string
    mode: M4ChatMode
    session_id?: string
    history?: Array<{ role: 'user' | 'assistant'; content: string }>
  }) {
    return requestWithAuth<M4ChatResponse>(M4_PREFIX, '/api/v1/m4/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    })
  },
  async listSessions(): Promise<ApiCallEnvelope<M4SessionSummary[]>> {
    const env = await requestWithAuth<M4SessionSummary[] | { sessions?: M4SessionSummary[] }>(
      M4_PREFIX,
      '/api/v1/m4/sessions',
    )
    const raw = Array.isArray(env.data)
      ? env.data
      : Array.isArray(env.data?.sessions)
        ? env.data.sessions
        : []
    const normalized: M4SessionSummary[] = raw.map((s) => {
      const rec = s as unknown as Record<string, unknown>
      return {
        session_id: String(rec.session_id || ''),
        title: String(rec.title || 'Saved conversation'),
        mode: ((rec.mode || rec.last_mode || 'chat') as M4ChatMode),
        message_count: Number(rec.message_count || 0),
        created_at: String(rec.created_at || ''),
        updated_at: String(rec.updated_at || ''),
      }
    })
    return { ...env, data: normalized }
  },
  async getSession(sessionId: string): Promise<ApiCallEnvelope<M4SessionDetail>> {
    const env = await requestWithAuth<Record<string, unknown>>(
      M4_PREFIX,
      `/api/v1/m4/sessions/${encodeURIComponent(sessionId)}`,
    )
    const body = env.data || {}
    const sess = (body.session as Record<string, unknown>) || body
    const rawMsgs = Array.isArray(body.messages) ? body.messages : []
    const messages = rawMsgs.map((m) => {
      const item = m as Record<string, unknown>
      const meta = (item.meta as Record<string, unknown>) || {}
      return {
        role: (item.role === 'user' ? 'user' : 'assistant') as 'user' | 'assistant',
        content: String(item.content || ''),
        mode: ((item.mode || 'chat') as M4ChatMode),
        timestamp: item.timestamp ? String(item.timestamp) : item.created_at ? String(item.created_at) : undefined,
        latency_ms: typeof item.latency_ms === 'number' ? item.latency_ms : null,
        suggested_category: (item.suggested_category ?? meta.suggested_category ?? null) as string | null,
        suggested_block_hint: (item.suggested_block_hint ?? meta.suggested_block_hint ?? null) as string | null,
        rule_awareness: (item.rule_awareness ?? meta.rule_awareness ?? null) as M4ChatResponse['rule_awareness'],
        complaint_hint: (item.complaint_hint ?? meta.complaint_hint ?? null) as M4ChatResponse['complaint_hint'],
      }
    })
    return {
      ...env,
      data: {
        session_id: String(body.session_id || sess.session_id || sessionId),
        title: String(body.title || sess.title || 'Saved conversation'),
        mode: ((body.mode || sess.last_mode || sess.mode || 'chat') as M4ChatMode),
        message_count: Number(body.message_count || sess.message_count || messages.length),
        created_at: String(body.created_at || sess.created_at || ''),
        updated_at: String(body.updated_at || sess.updated_at || ''),
        messages,
      },
    }
  },
  deleteSession(sessionId: string) {
    return requestWithAuth<{ deleted: boolean }>(
      M4_PREFIX,
      `/api/v1/m4/sessions/${encodeURIComponent(sessionId)}`,
      { method: 'DELETE' },
    )
  },
  route(text: string, use_ollama = true) {
    return requestWithAuth<M4RouteResponse>(M4_PREFIX, '/api/v1/m4/route', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ text, use_ollama }),
    })
  },
  evalComparison() {
    return requestWithAuth<M4EvalReport>(M4_PREFIX, '/api/v1/m4/eval')
  },
  compareDataset() {
    return requestWithAuth<M4EvalReport>(M4_PREFIX, '/api/v1/m4/compare')
  },
  modelCard() {
    return requestWithAuth<M4ModelCardResponse>(M4_PREFIX, '/api/v1/m4/model-card')
  },
  async fetchArtifactBlobUrl(name: string): Promise<string | null> {
    const session = loadSession()
    const res = await fetch(`${M4_PREFIX}/api/v1/m4/artifacts/${encodeURIComponent(name)}`, {
      headers: session?.accessToken ? { Authorization: `Bearer ${session.accessToken}` } : {},
    })
    if (!res.ok) return null
    const blob = await res.blob()
    return URL.createObjectURL(blob)
  },
}
