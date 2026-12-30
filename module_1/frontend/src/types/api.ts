export type UserRole = 'student' | 'warden' | 'admin'
export type RoleType = UserRole
export type SeverityLevel = 'low' | 'medium' | 'high' | 'critical'
export type TicketStatus =
  | 'open'
  | 'assigned'
  | 'in_progress'
  | 'resolved'
  | 'escalated'
  | 'reopened'
  | 'closed'
  | 'cancelled'

export interface UserPublic {
  user_id: string
  email: string
  full_name: string
  role: UserRole
  hostel_block: string | null
  assigned_scope?: string | null
  roll_number?: string | null
  room_number?: string | null
  is_active: boolean
  created_at: string
}

export interface StaffDirectoryEntry {
  user_id: string
  full_name: string
  email: string
  role: 'warden' | 'admin'
  assigned_scope: string
  is_active: boolean
}

export interface TokenResponse {
  access_token: string
  refresh_token: string
  token_type: 'bearer'
  expires_in: number
  refresh_expires_in: number
  user: UserPublic
}

export interface TextAnswerResponse {
  answer: string
  source: string
}

export interface AudioTicketPayload {
  ticket_id: string
  title: string
  department: string
  status: string
  owner_id: string
  summary: string
}

export interface AudioComplaintResponse {
  transcript: string
  category: string
  urgency: SeverityLevel
  ticket: AudioTicketPayload
}

export interface VideoMCQItem {
  question: string
  options: string[]
  answer: string
}

export interface VideoRulesResponse {
  summary: string
  mcqs: VideoMCQItem[]
}

export interface ImageComplaintResponse {
  issue_type: string
  location_hint: string
  severity: SeverityLevel
}

export interface TicketRecord {
  ticket_id: string
  title: string
  department: string
  category: string
  urgency: SeverityLevel
  status: TicketStatus
  owner_id: string
  owner_name: string
  owner_hostel?: string | null
  hostel_block: string | null
  assigned_scope: string
  location_detail?: string | null
  location_override_reason?: string | null
  assigned_warden: string | null
  assigned_handler: string | null
  assigned_technician?: string | null
  summary: string
  transcript: string | null
  source_modality: 'audio' | 'image' | 'video' | 'text' | 'seed'
  provider_used?: string
  provider_error?: string | null
  confidence: 'high' | 'medium' | 'low'
  needs_review: boolean
  sla_hours?: number
  sla_due_at?: string | null
  is_overdue?: boolean
  rating?: number | null
  feedback?: string | null
  attachment_relpath?: string | null
  attachment_mime?: string | null
  media_preview_b64?: string | null
  media_metadata: Record<string, unknown>
  created_at: string
  updated_at: string
}

export interface TicketListResponse {
  tickets: TicketRecord[]
  total: number
}

export interface TicketEventRecord {
  event_id: string
  ticket_id: string
  actor_id: string
  actor_role: string
  event_type: string
  details: Record<string, unknown>
  timestamp: string
}

export interface DashboardSummary {
  role: UserRole
  assigned_scope: string | null
  kpis: {
    total_complaints: number
    open_requests: number
    in_progress: number
    resolved: number
    overdue: number
    resolution_rate_pct: number
    satisfaction_rate_pct?: number
    avg_rating?: number | null
    rated_count?: number
    total_students: number
    total_wardens: number
    total_operators: number
    scope_students: number
  }
  weekly_trend: Array<{ day: string; date: string; complaints: number }>
  status_breakdown: Array<{ name: string; value: number; color: string }>
  category_counts: Record<string, number>
  block_health: Array<{
    scope: string
    total: number
    open: number
    resolved: number
    sla_compliance_pct?: number
  }>
  recent_activity: TicketEventRecord[]
}

export interface AllowlistEntry {
  email: string
  full_name: string
  hostel_block: string | null
  roll_number: string | null
  active: boolean
  added_at: string
}

export interface CircularItem {
  id: string
  title: string
  source: string
  category: string
  target_scope?: string
  keywords: string[]
  content: string
  updated_at?: string | null
}

export interface M2ClassifyResponse {
  category: string
  urgency: SeverityLevel
  confidence: number
  probabilities: Record<string, number>
  device: string
}

export interface M2DraftResponse {
  draft: string
  temperature: number
  top_k: number
  top_p: number
}

export interface M2SummarizeResponse {
  summary: string
  input_tokens: number
  output_tokens: number
}

export interface M3Chunk {
  chunk_id: string
  text: string
  source: string
  source_file: string
  citation: string
  category: string
  distance: number
  score: number
}

export interface M3QueryResponse {
  answer: string
  citations: string[]
  chunks: M3Chunk[]
  abstained?: boolean
  k: number
  provider: string
  provider_used?: string
  chroma_endpoint: string
}

export interface M3EvalReport {
  total_questions: number
  answerable_questions?: number
  unanswerable_questions?: number
  k: number
  recall_at_1?: number
  recall_at_3?: number
  recall_at_5?: number
  retrieval_hit_rate: number
  mrr?: number
  answer_faithfulness: number
  abstention_accuracy?: number
  results?: Array<{
    question_id: string
    question: string
    answerable?: boolean
    first_hit_rank?: number | null
    abstained?: boolean
    hit_at_k: boolean
    faithful: boolean
    top_citation: string | null
  }>
}

export interface M4RouteResponse {
  category: string
  department: string
  urgency: SeverityLevel
  recommended_scope?: string
  confidence: number
  latency_ms: number
  model_used?: string
  model_id: string
  rationale: string
}

export interface M4EvalReport {
  model_selected: string
  licence: string
  eval_mode?: string
  heldout_count: number
  base_model: {
    name: string
    routing_accuracy: number
    macro_f1: number
    avg_latency_ms: number
  }
  finetuned_model: {
    name: string
    routing_accuracy: number
    macro_f1: number
    avg_latency_ms: number
  }
  accuracy_gain: number
  comparisons: Array<{
    id: string
    input: string
    expected_category: string
    base_category: string
    base_correct: boolean
    finetuned_category: string
    finetuned_urgency: string
    finetuned_correct: boolean
  }>
}

export interface AdminDiagnostics {
  storage_backend: string
  mongodb_collections: Record<string, number>
  gemini: {
    configured: boolean
    model: string
    last_error: string | null
  }
  ollama: {
    online: boolean
    models: string[]
    configured_model: string
    vision_model: string
  }
  services: Record<string, { online: boolean; data: Record<string, unknown> | null }>
}

export interface ApiCallEnvelope<T> {
  data: T
  status: number
  providerMode: string
  storageBackend: string
  latencyMs: number
  endpoint: string
}
