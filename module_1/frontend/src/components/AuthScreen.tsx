import React, { useState } from 'react'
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
} from 'lucide-react'
import { ApiError } from '../api/client'
import { useAuth } from '../context/AuthContext'
import { KLCampusBackdrop } from './KLUniversityHero'

const SHOW_DEMO_HINTS = import.meta.env.VITE_SHOW_DEMO_HINTS === 'true'
const CAMPUS_NAME = import.meta.env.VITE_CAMPUS_NAME || 'KL University'

const DEMO_PERSONAS = [
  { role: 'Admin', scope: 'Campus-Common + All', email: 'admin@campus.edu', hintEnv: 'ADMIN_SEED_PASSWORD' },
  { role: 'Warden A', scope: 'Hostel-A', email: 'warden.a@campus.edu', hintEnv: 'WARDEN_SEED_PASSWORD' },
  { role: 'Warden B', scope: 'Hostel-B', email: 'warden.b@campus.edu', hintEnv: 'WARDEN_SEED_PASSWORD' },
  { role: 'Warden C', scope: 'Hostel-C', email: 'warden.c@campus.edu', hintEnv: 'WARDEN_SEED_PASSWORD' },
  { role: 'Mess Warden', scope: 'Central-Mess', email: 'warden.mess@campus.edu', hintEnv: 'WARDEN_SEED_PASSWORD' },
  { role: 'Student', scope: 'Hostel-A', email: 'lokesh@campus.edu', hintEnv: 'DEMO_USER_PASSWORD' },
]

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
          : 'Unable to reach Authentication Service. Run start_all_local.ps1 first.',
      )
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-[#F5F7FB] flex items-center justify-center p-4 sm:p-6">
      <div className="w-full max-w-4xl rounded-3xl bg-white border border-[#E5ECF6] card-shadow overflow-hidden grid md:grid-cols-12">
        {/* Left Navy Brand Panel */}
        <div className="md:col-span-5 bg-gradient-to-br from-[#0F2B5B] via-[#133671] to-[#0B2046] text-white p-7 sm:p-8 flex flex-col justify-between relative overflow-hidden">
          <KLCampusBackdrop variant="navy" className="absolute inset-0" />
          <div className="relative z-10 space-y-5">
            <div className="flex items-center gap-3">
              <div className="h-10 w-10 rounded-xl bg-white/15 border border-white/25 flex items-center justify-center">
                <Building2 className="h-5 w-5 text-amber-300" />
              </div>
              <div>
                <div className="text-base font-bold tracking-tight">Campus Helpdesk</div>
                <div className="text-xs text-blue-200">{CAMPUS_NAME} · Campus Commons</div>
              </div>
            </div>

            <div className="pt-2 animate-fade-up">
              <div className="inline-flex flex-wrap gap-1.5 mb-3">
                <span className="rounded-full bg-white/12 border border-white/20 px-2.5 py-0.5 text-[10px] font-semibold text-amber-200">
                  4 Scoped Wardens
                </span>
                <span className="rounded-full bg-white/12 border border-white/20 px-2.5 py-0.5 text-[10px] font-semibold text-blue-100">
                  ChromaDB Policy RAG
                </span>
                <span className="rounded-full bg-white/12 border border-white/20 px-2.5 py-0.5 text-[10px] font-semibold text-emerald-200">
                  2h Critical SLA
                </span>
              </div>
              <h2 className="font-display text-2xl font-bold leading-snug">
                Your campus, running a little smoother.
              </h2>
              <p className="mt-2.5 text-xs text-blue-100/85 leading-relaxed">
                Report hostel, mess, electrical, water, or Wi-Fi issues via text, voice, photo, or
                video—automatically routed to the right Hostel Warden, Central Mess Warden, or Admin Campus Desk.
              </p>
            </div>

            <ul className="space-y-2.5 pt-2 text-xs text-blue-100">
              <li className="flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 text-emerald-300 shrink-0" />
                <span>Smart location detection across Hostel A, B, C &amp; Central Mess</span>
              </li>
              <li className="flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 text-emerald-300 shrink-0" />
                <span>Instant campus circular &amp; rules answers with citations</span>
              </li>
              <li className="flex items-center gap-2">
                <CheckCircle2 className="h-4 w-4 text-emerald-300 shrink-0" />
                <span>Role-isolated dashboards for Students, Wardens &amp; Admin</span>
              </li>
            </ul>
          </div>

          <div className="relative z-10 mt-8 pt-4 border-t border-white/15 flex items-center gap-2 text-[11px] text-blue-200">
            <ShieldCheck className="h-4 w-4 text-emerald-300 shrink-0" />
            <span>Argon2id security · Rotating JWT sessions</span>
          </div>
        </div>

        {/* Right Sign In / Register Card */}
        <div className="md:col-span-7 p-7 sm:p-8 flex flex-col justify-between bg-white">
          <div>
            <div className="inline-flex w-full rounded-xl border border-[#E5ECF6] bg-[#F5F7FB] p-1">
              <button
                type="button"
                onClick={() => {
                  setMode('login')
                  setError(null)
                }}
                className={`flex-1 rounded-lg py-2 text-xs font-semibold transition cursor-pointer ${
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
                className={`flex-1 rounded-lg py-2 text-xs font-semibold transition cursor-pointer ${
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
                        className="w-full rounded-xl border border-[#DCE4F0] bg-[#FAFBFD] px-3.5 py-2 text-sm text-slate-900 focus:border-[#0F2B5B] focus:bg-white focus:outline-none"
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
                        className="w-full rounded-xl border border-[#DCE4F0] bg-[#FAFBFD] px-3.5 py-2 text-sm text-slate-900 focus:border-[#0F2B5B] focus:bg-white focus:outline-none"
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
                        Roll / ID Number (optional)
                      </label>
                      <input
                        type="text"
                        value={rollNumber}
                        onChange={(e) => setRollNumber(e.target.value)}
                        placeholder="2500030720"
                        className="w-full rounded-xl border border-[#DCE4F0] bg-[#FAFBFD] px-3.5 py-2 text-sm text-slate-900 focus:border-[#0F2B5B] focus:bg-white focus:outline-none"
                      />
                    </div>
                    <div>
                      <label className="block text-xs font-semibold text-slate-700 mb-1">
                        Room Number (optional)
                      </label>
                      <input
                        type="text"
                        value={roomNumber}
                        onChange={(e) => setRoomNumber(e.target.value)}
                        placeholder="214"
                        className="w-full rounded-xl border border-[#DCE4F0] bg-[#FAFBFD] px-3.5 py-2 text-sm text-slate-900 focus:border-[#0F2B5B] focus:bg-white focus:outline-none"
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
                  className="w-full rounded-xl border border-[#DCE4F0] bg-[#FAFBFD] px-3.5 py-2 text-sm text-slate-900 focus:border-[#0F2B5B] focus:bg-white focus:outline-none"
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
                    className="w-full rounded-xl border border-[#DCE4F0] bg-[#FAFBFD] px-3.5 py-2 pr-10 text-sm text-slate-900 focus:border-[#0F2B5B] focus:bg-white focus:outline-none"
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
                      className="w-full rounded-xl border border-[#DCE4F0] bg-[#FAFBFD] px-3.5 py-2 pr-10 text-sm text-slate-900 focus:border-[#0F2B5B] focus:bg-white focus:outline-none"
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
                className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-[#0F2B5B] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#173E7E] transition disabled:opacity-50 cursor-pointer"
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
                  Creates a Student account only. Warden &amp; Admin accounts are never self-registered.
                </p>
              )}
            </form>
          </div>

          {SHOW_DEMO_HINTS && (
            <details className="mt-5 rounded-xl border border-[#E5ECF6] bg-[#F8FAFD] px-3.5 py-2.5 text-xs text-slate-600">
              <summary className="flex items-center justify-between cursor-pointer font-semibold text-[#0F2B5B] select-none">
                <span>Show Local Demo Accounts (Click email to autofill)</span>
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
                Local dev passwords are set via <code>.env</code> (see <code>docs/DEMO_CREDENTIALS.md</code>).
              </p>
            </details>
          )}
        </div>
      </div>
    </div>
  )
}
