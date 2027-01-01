import React, { useEffect, useState } from 'react'
import {
  KeyRound,
  ShieldCheck,
  UserCheck,
  Building2,
  AlertCircle,
  ChevronDown,
  Eye,
  EyeOff,
  CheckCircle2,
  Cpu,
  Database,
  Mic,
  Bot,
  Lock,
} from 'lucide-react'
import { ApiError } from '../api/client'
import { useAuth } from '../context/AuthContext'
import { KLCampusBackdrop } from './KLUniversityHero'

const SHOW_DEMO_HINTS = import.meta.env.VITE_SHOW_DEMO_HINTS === 'true'
const CAMPUS_NAME = import.meta.env.VITE_CAMPUS_NAME || 'KL University'

const DEMO_PERSONAS = [
  { role: 'Admin', scope: 'Campus-Common + All', email: 'admin@campus.edu' },
  { role: 'Warden A', scope: 'Hostel-A', email: 'warden.a@campus.edu' },
  { role: 'Warden B', scope: 'Hostel-B', email: 'warden.b@campus.edu' },
  { role: 'Warden C', scope: 'Hostel-C', email: 'warden.c@campus.edu' },
  { role: 'Mess Warden', scope: 'Central-Mess', email: 'warden.mess@campus.edu' },
  { role: 'Student', scope: 'Hostel-A', email: 'lokesh@campus.edu' },
]

const ARCHITECTURE_CARDS = [
  { code: 'M1', title: 'Multimodal Intake', desc: 'Voice, photo, video & text', icon: Mic, tone: 'bg-sky-500/15 border-sky-300/25 text-sky-200' },
  { code: 'M2', title: 'Transformers', desc: 'Custom PyTorch routing', icon: Cpu, tone: 'bg-violet-500/15 border-violet-300/25 text-violet-200' },
  { code: 'M3', title: 'Policy RAG', desc: 'ChromaDB + citations', icon: Database, tone: 'bg-blue-500/15 border-blue-300/25 text-blue-200' },
  { code: 'M4', title: 'Local Ollama', desc: '100% offline assistant', icon: Bot, tone: 'bg-emerald-500/15 border-emerald-300/25 text-emerald-200' },
  { code: 'JWT', title: 'Strict RBAC', desc: '3 roles · Argon2id', icon: Lock, tone: 'bg-amber-500/15 border-amber-300/25 text-amber-200' },
]

function computePasswordStrength(pw: string): { score: number; label: string; color: string } {
  let score = 0
  if (pw.length >= 8) score += 1
  if (/[A-Z]/.test(pw)) score += 1
  if (/[0-9]/.test(pw)) score += 1
  if (/[^A-Za-z0-9]/.test(pw)) score += 1
  if (score <= 1) return { score, label: 'Weak', color: 'bg-rose-500' }
  if (score === 2) return { score, label: 'Fair', color: 'bg-amber-500' }
  if (score === 3) return { score, label: 'Good', color: 'bg-sky-500' }
  return { score, label: 'Strong', color: 'bg-emerald-500' }
}

export function AuthScreen() {
  const { login, registerStudent } = useAuth()
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [showConfirm, setShowConfirm] = useState(false)
  const [fullName, setFullName] = useState('')
  const [rollNumber, setRollNumber] = useState('')
  const [roomNumber, setRoomNumber] = useState('')
  const [hostelBlock, setHostelBlock] = useState<'Hostel-A' | 'Hostel-B' | 'Hostel-C'>('Hostel-B')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [gatewayOk, setGatewayOk] = useState<boolean | null>(null)
  const [ollamaOk, setOllamaOk] = useState<boolean | null>(null)

  useEffect(() => {
    let active = true
    const controller = new AbortController()
    fetch('/health', { signal: controller.signal })
      .then((r) => {
        if (active) setGatewayOk(r.ok)
      })
      .catch(() => {
        if (active) setGatewayOk(false)
      })
    fetch('/api/v1/m4/health', { signal: controller.signal })
      .then(async (r) => {
        if (!active) return
        if (!r.ok) {
          setOllamaOk(false)
          return
        }
        const data = await r.json().catch(() => null)
        setOllamaOk(Boolean(data?.ollama_reachable ?? r.ok))
      })
      .catch(() => {
        if (active) setOllamaOk(false)
      })
    return () => {
      active = false
      controller.abort()
    }
  }, [])

  const strength = computePasswordStrength(password)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    if (mode === 'register' && password !== confirmPassword) {
      setError('Passwords do not match. Please verify both password fields.')
      return
    }
    setLoading(true)
    try {
      if (mode === 'login') {
        await login(email.trim(), password)
      } else {
        await registerStudent({
          email: email.trim(),
          password,
          full_name: fullName.trim(),
          hostel_block: hostelBlock,
          roll_number: rollNumber.trim() || undefined,
          room_number: roomNumber.trim() || undefined,
        })
      }
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : 'Unable to reach Authentication Service. Please verify gateway is online.',
      )
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-[#F2F5FA] flex items-center justify-center p-4 sm:p-6">
      <div className="w-full max-w-5xl rounded-3xl bg-white border border-[#E2E9F4] card-shadow overflow-hidden grid lg:grid-cols-12">
        {/* Left Navy Hero + 5-Component Architecture Grid */}
        <div className="lg:col-span-6 bg-gradient-to-br from-[#0B2046] via-[#0F2B5B] to-[#133A76] text-white p-7 sm:p-9 flex flex-col justify-between relative overflow-hidden">
          <KLCampusBackdrop variant="navy" className="absolute inset-0" />
          <div className="relative z-10 space-y-6">
            <div className="flex items-center gap-3">
              <div className="h-11 w-11 rounded-2xl bg-white/12 border border-white/25 flex items-center justify-center shadow-sm">
                <Building2 className="h-5 w-5 text-amber-300" />
              </div>
              <div>
                <div className="text-lg font-bold tracking-tight leading-none">Campus Commons</div>
                <div className="text-xs text-blue-200 mt-1">{CAMPUS_NAME} · Smart Helpdesk AI</div>
              </div>
            </div>

            <div className="animate-fade-up space-y-3">
              <h1 className="font-display text-3xl sm:text-[34px] font-bold leading-tight">
                Voice, photo &amp; policy helpdesk — routed with zero guesswork.
              </h1>
              <p className="text-xs sm:text-[13px] text-blue-100/85 leading-relaxed max-w-md">
                Submit hostel, mess, electrical, water, or Wi-Fi issues via text, voice, photo, or
                video. Strict block-lock RBAC routes every request to the exact authorized warden or
                Admin Campus Desk.
              </p>
            </div>

            {/* 5-Component Architecture Grid */}
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-2 pt-1">
              {ARCHITECTURE_CARDS.map((card) => {
                const Icon = card.icon
                return (
                  <div
                    key={card.code}
                    className={`rounded-2xl border p-2.5 backdrop-blur-xs ${card.tone}`}
                  >
                    <div className="flex items-center gap-1.5">
                      <Icon className="h-3.5 w-3.5 shrink-0" />
                      <span className="text-[10px] font-bold tracking-wider uppercase">
                        {card.code}
                      </span>
                    </div>
                    <div className="text-xs font-semibold text-white mt-1 leading-tight">
                      {card.title}
                    </div>
                    <div className="text-[10px] text-blue-100/75 mt-0.5 leading-snug">
                      {card.desc}
                    </div>
                  </div>
                )
              })}
            </div>

            <ul className="space-y-1.5 text-xs text-blue-100/90">
              <li className="flex items-center gap-2">
                <CheckCircle2 className="h-3.5 w-3.5 text-emerald-300 shrink-0" />
                <span>Separate M3 Policy RAG &amp; M4 100% Local Ollama Assistant</span>
              </li>
              <li className="flex items-center gap-2">
                <CheckCircle2 className="h-3.5 w-3.5 text-emerald-300 shrink-0" />
                <span>4 Scoped Wardens (Hostel-A/B/C &amp; Central-Mess) + 1 Admin</span>
              </li>
            </ul>
          </div>

          {/* Non-blocking Live Platform Status Strip */}
          <div className="relative z-10 mt-7 pt-4 border-t border-white/15 flex flex-wrap items-center justify-between gap-2 text-[11px] text-blue-100">
            <div className="flex items-center gap-3">
              <span className="inline-flex items-center gap-1.5">
                <span
                  className={`h-2 w-2 rounded-full ${
                    gatewayOk === null
                      ? 'bg-slate-400'
                      : gatewayOk
                        ? 'bg-emerald-400'
                        : 'bg-rose-400'
                  }`}
                />
                Gateway {gatewayOk === null ? 'checking' : gatewayOk ? 'online' : 'offline'}
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span
                  className={`h-2 w-2 rounded-full ${
                    ollamaOk === null
                      ? 'bg-slate-400'
                      : ollamaOk
                        ? 'bg-emerald-400'
                        : 'bg-amber-400'
                  }`}
                />
                Ollama {ollamaOk === null ? 'checking' : ollamaOk ? 'local ready' : 'standby'}
              </span>
            </div>
            <span className="inline-flex items-center gap-1 text-blue-200">
              <ShieldCheck className="h-3.5 w-3.5 text-emerald-300" />
              Argon2id + JWT
            </span>
          </div>
        </div>

        {/* Right Sign In / Student Register Card */}
        <div className="lg:col-span-6 p-7 sm:p-9 flex flex-col justify-between bg-white">
          <div>
            <div className="mb-5">
              <h2 className="text-xl font-bold text-[#0F2B5B]">
                {mode === 'login' ? 'Sign in to Campus Helpdesk' : 'Create Student Account'}
              </h2>
              <p className="text-xs text-slate-500 mt-1">
                {mode === 'login'
                  ? 'Use your university credentials to open your role-scoped portal.'
                  : 'Register with your assigned hostel block (A, B, or C).'}
              </p>
            </div>

            <div className="inline-flex w-full rounded-xl border border-[#E5ECF6] bg-[#F5F7FB] p-1">
              <button
                type="button"
                onClick={() => {
                  setMode('login')
                  setError(null)
                }}
                className={`flex-1 min-h-[40px] rounded-lg py-2 text-xs font-semibold transition cursor-pointer ${
                  mode === 'login'
                    ? 'bg-white text-[#0F2B5B] shadow-sm'
                    : 'text-slate-500 hover:text-slate-800'
                }`}
              >
                Sign In
              </button>
              <button
                type="button"
                onClick={() => {
                  setMode('register')
                  setError(null)
                }}
                className={`flex-1 min-h-[40px] rounded-lg py-2 text-xs font-semibold transition cursor-pointer ${
                  mode === 'register'
                    ? 'bg-white text-[#0F2B5B] shadow-sm'
                    : 'text-slate-500 hover:text-slate-800'
                }`}
              >
                Student Register
              </button>
            </div>

            <form onSubmit={handleSubmit} className="mt-5 space-y-3.5">
              {mode === 'register' && (
                <>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <div>
                      <label className="block text-xs font-semibold text-slate-700 mb-1">
                        Full Name
                      </label>
                      <input
                        type="text"
                        required
                        value={fullName}
                        onChange={(e) => setFullName(e.target.value)}
                        placeholder="Lokesh Makka"
                        className="w-full min-h-[42px] rounded-xl border border-[#DCE4F0] bg-[#FAFBFD] px-3.5 py-2 text-sm text-slate-900 focus:border-[#0F2B5B] focus:bg-white focus:outline-none"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-semibold text-slate-700 mb-1">
                        Hostel Block
                      </label>
                      <select
                        value={hostelBlock}
                        onChange={(e) =>
                          setHostelBlock(e.target.value as 'Hostel-A' | 'Hostel-B' | 'Hostel-C')
                        }
                        className="w-full min-h-[42px] rounded-xl border border-[#DCE4F0] bg-[#FAFBFD] px-3.5 py-2 text-sm text-slate-900 focus:border-[#0F2B5B] focus:bg-white focus:outline-none"
                      >
                        <option value="Hostel-A">Hostel-A</option>
                        <option value="Hostel-B">Hostel-B</option>
                        <option value="Hostel-C">Hostel-C</option>
                      </select>
                    </div>
                  </div>
                  <div className="grid grid-cols-2 gap-3">
                    <div>
                      <label className="block text-xs font-semibold text-slate-700 mb-1">
                        Roll / ID (optional)
                      </label>
                      <input
                        type="text"
                        value={rollNumber}
                        onChange={(e) => setRollNumber(e.target.value)}
                        placeholder="2500030720"
                        className="w-full min-h-[42px] rounded-xl border border-[#DCE4F0] bg-[#FAFBFD] px-3.5 py-2 text-sm text-slate-900 focus:border-[#0F2B5B] focus:bg-white focus:outline-none"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-semibold text-slate-700 mb-1">
                        Room No (optional)
                      </label>
                      <input
                        type="text"
                        value={roomNumber}
                        onChange={(e) => setRoomNumber(e.target.value)}
                        placeholder="214"
                        className="w-full min-h-[42px] rounded-xl border border-[#DCE4F0] bg-[#FAFBFD] px-3.5 py-2 text-sm text-slate-900 focus:border-[#0F2B5B] focus:bg-white focus:outline-none"
                      />
                    </div>
                  </div>
                </>
              )}

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  University Email
                </label>
                <input
                  type="email"
                  required
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="name@campus.edu"
                  className="w-full min-h-[42px] rounded-xl border border-[#DCE4F0] bg-[#FAFBFD] px-3.5 py-2 text-sm text-slate-900 focus:border-[#0F2B5B] focus:bg-white focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Password
                </label>
                <div className="relative">
                  <input
                    type={showPassword ? 'text' : 'password'}
                    required
                    autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
                    minLength={mode === 'register' ? 8 : 1}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder={mode === 'register' ? 'Minimum 8 characters' : 'Enter password'}
                    className="w-full min-h-[42px] rounded-xl border border-[#DCE4F0] bg-[#FAFBFD] px-3.5 py-2 pr-10 text-sm text-slate-900 focus:border-[#0F2B5B] focus:bg-white focus:outline-none"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((p) => !p)}
                    aria-label={showPassword ? 'Hide password' : 'Show password'}
                    className="absolute inset-y-0 right-0 flex items-center px-3 text-slate-400 hover:text-slate-700 cursor-pointer"
                  >
                    {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
                {mode === 'register' && password.length > 0 && (
                  <div className="mt-1.5 flex items-center gap-2">
                    <div className="flex-1 flex gap-1">
                      {[1, 2, 3, 4].map((lvl) => (
                        <span
                          key={lvl}
                          className={`h-1 flex-1 rounded-full ${
                            strength.score >= lvl ? strength.color : 'bg-slate-200'
                          }`}
                        />
                      ))}
                    </div>
                    <span className="text-[10px] font-semibold text-slate-600">
                      {strength.label}
                    </span>
                  </div>
                )}
              </div>

              {mode === 'register' && (
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">
                    Confirm Password
                  </label>
                  <div className="relative">
                    <input
                      type={showConfirm ? 'text' : 'password'}
                      required
                      autoComplete="new-password"
                      minLength={8}
                      value={confirmPassword}
                      onChange={(e) => setConfirmPassword(e.target.value)}
                      placeholder="Re-enter password"
                      className="w-full min-h-[42px] rounded-xl border border-[#DCE4F0] bg-[#FAFBFD] px-3.5 py-2 pr-10 text-sm text-slate-900 focus:border-[#0F2B5B] focus:bg-white focus:outline-none"
                    />
                    <button
                      type="button"
                      onClick={() => setShowConfirm((p) => !p)}
                      aria-label={showConfirm ? 'Hide confirm password' : 'Show confirm password'}
                      className="absolute inset-y-0 right-0 flex items-center px-3 text-slate-400 hover:text-slate-700 cursor-pointer"
                    >
                      {showConfirm ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                    </button>
                  </div>
                </div>
              )}

              {error && (
                <div className="flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs text-rose-700">
                  <AlertCircle className="h-4 w-4 shrink-0 mt-0.5 text-rose-600" />
                  <span>{error}</span>
                </div>
              )}

              <button
                type="submit"
                disabled={loading}
                className="w-full min-h-[44px] inline-flex items-center justify-center gap-2 rounded-xl bg-[#0F2B5B] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#173E7E] transition disabled:opacity-50 cursor-pointer"
              >
                {mode === 'login' ? (
                  <>
                    <KeyRound className="h-4 w-4" />
                    {loading ? 'Signing In...' : 'Sign In'}
                  </>
                ) : (
                  <>
                    <UserCheck className="h-4 w-4" />
                    {loading ? 'Creating Student Account...' : 'Register Student Account'}
                  </>
                )}
              </button>

              {mode === 'register' && (
                <p className="text-[11px] text-slate-500 text-center">
                  Student self-registration only. Warden &amp; Admin accounts are pre-provisioned.
                </p>
              )}
            </form>
          </div>

          {SHOW_DEMO_HINTS && (
            <details className="mt-5 rounded-xl border border-[#E5ECF6] bg-[#F8FAFD] px-3.5 py-2.5 text-xs text-slate-600">
              <summary className="flex items-center justify-between cursor-pointer font-semibold text-[#0F2B5B] select-none">
                <span>Demo Accounts (Click email to autofill)</span>
                <ChevronDown className="h-3.5 w-3.5" />
              </summary>
              <div className="mt-2.5 grid grid-cols-1 sm:grid-cols-2 gap-1.5 border-t border-[#E5ECF6] pt-2.5">
                {DEMO_PERSONAS.map((p) => (
                  <button
                    key={p.email}
                    type="button"
                    onClick={() => {
                      setMode('login')
                      setEmail(p.email)
                    }}
                    className="flex items-center justify-between rounded-lg border border-[#E5ECF6] bg-white px-2.5 py-1.5 text-left hover:border-[#0F2B5B]/40 cursor-pointer"
                  >
                    <div>
                      <div className="text-[11px] font-semibold text-[#0F2B5B]">
                        {p.role} · <span className="text-slate-500 font-normal">{p.scope}</span>
                      </div>
                      <div className="font-mono text-[10px] text-slate-600">{p.email}</div>
                    </div>
                  </button>
                ))}
              </div>
              <p className="mt-2 text-[10px] text-slate-500">
                Passwords are stored in gitignored env configuration (see <code>docs/DEMO_CREDENTIALS.md</code>).
              </p>
            </details>
          )}
        </div>
      </div>
    </div>
  )
}
