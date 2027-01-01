import React, { useEffect, useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import {
  AlertCircle,
  BookOpen,
  Building2,
  CheckCircle2,
  Eye,
  EyeOff,
  KeyRound,
  MessageSquare,
  Mic,
  ShieldCheck,
  UserCheck,
} from 'lucide-react'
import { ApiError } from '../api/client'
import { useAuth } from '../context/AuthContext'
import { EASE_EDITORIAL, SPRING_SNAPPY } from '../lib/motion'
import { KLCampusBackdrop, KLCrestMark } from './KLUniversityHero'

const KL_EMAIL_RE = /^[a-z0-9._%+-]+@kluniversity\.in$/
const ROLL_RE = /^[A-Z0-9]{6,15}$/

const PILLARS = [
  {
    num: '01',
    title: 'Voice, Photo & Text Requests',
    desc: 'Report room, electrical, water, mess, or campus issues in seconds.',
    icon: Mic,
  },
  {
    num: '02',
    title: 'Cited Official Policy Answers',
    desc: 'Instant answers grounded in published hostel circulars and rules.',
    icon: BookOpen,
  },
  {
    num: '03',
    title: 'Private Offline Campus Assistant',
    desc: 'Coach complaints and check hostel rules privately on campus.',
    icon: MessageSquare,
  },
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

const HOSTEL_OPTIONS: Array<{ id: 'Hostel-A' | 'Hostel-B' | 'Hostel-C'; sub: string }> = [
  { id: 'Hostel-A', sub: 'North Wing' },
  { id: 'Hostel-B', sub: 'Central Wing' },
  { id: 'Hostel-C', sub: 'East Wing' },
]

export function AuthScreen() {
  const { login, registerStudent } = useAuth()
  const [mode, setMode] = useState<'login' | 'register'>('login')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [showConfirm, setShowConfirm] = useState(false)
  const [firstName, setFirstName] = useState('')
  const [lastName, setLastName] = useState('')
  const [rollNumber, setRollNumber] = useState('')
  const [hostelBlock, setHostelBlock] = useState<'Hostel-A' | 'Hostel-B' | 'Hostel-C'>('Hostel-B')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [portalOnline, setPortalOnline] = useState<boolean | null>(null)
  const [assistantReady, setAssistantReady] = useState<boolean | null>(null)

  useEffect(() => {
    let active = true
    const controller = new AbortController()
    fetch('/health', { signal: controller.signal })
      .then((r) => {
        if (active) setPortalOnline(r.ok)
      })
      .catch(() => {
        if (active) setPortalOnline(false)
      })
    fetch('/api/v1/m4/health', { signal: controller.signal })
      .then(async (r) => {
        if (!active) return
        if (!r.ok) {
          setAssistantReady(false)
          return
        }
        const data = await r.json().catch(() => null)
        setAssistantReady(Boolean(data?.ollama_reachable ?? r.ok))
      })
      .catch(() => {
        if (active) setAssistantReady(false)
      })
    return () => {
      active = false
      controller.abort()
    }
  }, [])

  const trimmedEmail = email.trim().toLowerCase()
  const emailInvalid = trimmedEmail.length > 0 && !KL_EMAIL_RE.test(trimmedEmail)
  const strength = computePasswordStrength(password)
  const passwordsMatch = confirmPassword.length === 0 || password === confirmPassword

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)

    if (!KL_EMAIL_RE.test(trimmedEmail)) {
      setError('Please use your official @kluniversity.in email address.')
      return
    }

    if (mode === 'register') {
      if (!firstName.trim() || !lastName.trim()) {
        setError('Please enter both your first name and last name.')
        return
      }
      const cleanRoll = rollNumber.trim().toUpperCase()
      if (!ROLL_RE.test(cleanRoll)) {
        setError('Roll number must be 6–15 letters or digits (e.g. 2400030001).')
        return
      }
      if (password !== confirmPassword) {
        setError('Passwords do not match. Please verify both password fields.')
        return
      }
      setLoading(true)
      try {
        await registerStudent({
          email: trimmedEmail,
          password,
          first_name: firstName.trim(),
          last_name: lastName.trim(),
          roll_number: cleanRoll,
          hostel_block: hostelBlock,
        })
      } catch (err) {
        setError(err instanceof ApiError ? err.message : 'Unable to reach campus sign-in service.')
      } finally {
        setLoading(false)
      }
      return
    }

    setLoading(true)
    try {
      await login(trimmedEmail, password)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'Unable to reach campus sign-in service.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen bg-[#F6F7FA] flex items-center justify-center p-0 sm:p-5 lg:p-8">
      <div className="w-full max-w-[1180px] sm:rounded-[28px] bg-white sm:border border-[#E6EAF0] card-shadow overflow-hidden grid lg:grid-cols-12 min-h-[100svh] sm:min-h-0">
        {/* Left 56% — Architectural Deep Navy Brand Panel */}
        <div className="lg:col-span-7 bg-gradient-to-br from-[#071529] via-[#0B1F3A] to-[#0F2A56] text-white p-6 sm:p-9 lg:p-11 flex flex-col justify-between relative overflow-hidden">
          <KLCampusBackdrop variant="navy" className="absolute inset-0" />

          <div className="relative z-10 space-y-6 lg:space-y-8">
            <div className="flex items-center gap-3">
              <KLCrestMark className="h-10 w-10 shrink-0" />
              <div>
                <div className="text-base font-bold tracking-tight leading-none">KL University</div>
                <div className="text-[11px] text-[#FBF3E0]/80 mt-1 tracking-wide">
                  Campus Services &amp; Hostel Helpdesk
                </div>
              </div>
            </div>

            <motion.div
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.45, ease: EASE_EDITORIAL }}
              className="space-y-3"
            >
              <h1 className="font-display text-3xl sm:text-[42px] lg:text-[48px] font-normal leading-[1.08] tracking-tight text-white">
                Every campus request, <em className="text-[#FDE68A] not-italic">heard clearly</em> and resolved faster.
              </h1>
              <p className="text-xs sm:text-sm text-blue-100/80 leading-relaxed max-w-lg">
                Official resident helpdesk for KL University Vaddeswaram — connecting students,
                hostel wardens, Central Mess, and campus teams under one roof.
              </p>
            </motion.div>

            {/* 3 Serene Product Pillars (hidden compactly on tiny mobile so Sign In stays above fold) */}
            <div className="hidden sm:grid gap-3 pt-1 max-w-xl">
              {PILLARS.map((p, idx) => {
                const Icon = p.icon
                return (
                  <motion.div
                    key={p.num}
                    initial={{ opacity: 0, y: 10 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ duration: 0.4, delay: 0.08 * idx, ease: EASE_EDITORIAL }}
                    className="flex items-start gap-3.5 rounded-2xl bg-white/[0.06] border border-white/10 px-4 py-3 backdrop-blur-xs"
                  >
                    <div className="h-9 w-9 rounded-xl bg-white/10 border border-[#C8922A]/40 flex items-center justify-center text-[#FDE68A] shrink-0">
                      <Icon className="h-4 w-4" />
                    </div>
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-[10px] text-[#FDE68A]/80">{p.num}</span>
                        <span className="text-xs font-semibold text-white">{p.title}</span>
                      </div>
                      <p className="text-[11px] text-blue-100/75 mt-0.5 leading-snug">{p.desc}</p>
                    </div>
                  </motion.div>
                )
              })}
            </div>
          </div>

          <div className="relative z-10 mt-6 lg:mt-10 pt-4 border-t border-white/10 flex flex-wrap items-center justify-between gap-2 text-[11px] text-blue-100/80">
            <div className="flex items-center gap-4">
              <span className="inline-flex items-center gap-1.5">
                <span
                  className={`h-2 w-2 rounded-full ${
                    portalOnline === null
                      ? 'bg-slate-400'
                      : portalOnline
                        ? 'bg-emerald-400'
                        : 'bg-rose-400'
                  }`}
                />
                {portalOnline === null ? 'Checking portal' : portalOnline ? 'Portal Online' : 'Portal Offline'}
              </span>
              <span className="inline-flex items-center gap-1.5">
                <span
                  className={`h-2 w-2 rounded-full ${
                    assistantReady === null
                      ? 'bg-slate-400'
                      : assistantReady
                        ? 'bg-emerald-400'
                        : 'bg-amber-400'
                  }`}
                />
                {assistantReady === null
                  ? 'Checking assistant'
                  : assistantReady
                    ? 'Assistant Ready'
                    : 'Assistant Standby'}
              </span>
            </div>
            <span className="inline-flex items-center gap-1.5 text-[#FBF3E0]/85">
              <ShieldCheck className="h-3.5 w-3.5 text-[#FDE68A]" />
              Protected University Sign-In
            </span>
          </div>
        </div>

        {/* Right 44% — Clean Elevated Auth Card */}
        <div className="lg:col-span-5 -mt-5 sm:mt-0 relative z-20 rounded-t-3xl sm:rounded-none bg-white p-6 sm:p-8 lg:p-10 flex flex-col justify-center">
          <div className="w-full max-w-sm mx-auto space-y-5">
            <div>
              <h2 className="text-xl font-bold text-[#0B1F3A]">
                {mode === 'login' ? 'Welcome back' : 'Create Student Account'}
              </h2>
              <p className="text-xs text-slate-500 mt-1">
                {mode === 'login'
                  ? 'Sign in with your official @kluniversity.in address.'
                  : 'Register once using your university email and hostel block.'}
              </p>
            </div>

            {/* Sliding Tab Switcher */}
            <div className="relative grid grid-cols-2 rounded-xl border border-[#E6EAF0] bg-[#F6F7FA] p-1">
              {(['login', 'register'] as const).map((t) => {
                const active = mode === t
                return (
                  <button
                    key={t}
                    type="button"
                    onClick={() => {
                      setMode(t)
                      setError(null)
                    }}
                    className={`relative z-10 min-h-[40px] rounded-lg text-xs font-semibold transition-colors cursor-pointer ${
                      active ? 'text-[#0B1F3A]' : 'text-slate-500 hover:text-slate-800'
                    }`}
                  >
                    {active && (
                      <motion.span
                        layoutId="authModePill"
                        transition={SPRING_SNAPPY}
                        className="absolute inset-0 -z-10 rounded-lg bg-white shadow-xs border border-[#E6EAF0]/80"
                      />
                    )}
                    {t === 'login' ? 'Sign In' : 'Create Account'}
                  </button>
                )
              })}
            </div>

            <form onSubmit={handleSubmit} className="space-y-3.5" noValidate>
              <AnimatePresence mode="wait">
                {mode === 'register' && (
                  <motion.div
                    key="reg-fields"
                    initial={{ opacity: 0, height: 0 }}
                    animate={{ opacity: 1, height: 'auto' }}
                    exit={{ opacity: 0, height: 0 }}
                    transition={{ duration: 0.25, ease: EASE_EDITORIAL }}
                    className="space-y-3.5 overflow-hidden"
                  >
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                      <div>
                        <label htmlFor="reg-first" className="block text-xs font-semibold text-slate-700 mb-1">
                          First Name
                        </label>
                        <input
                          id="reg-first"
                          type="text"
                          required
                          autoComplete="given-name"
                          value={firstName}
                          onChange={(e) => setFirstName(e.target.value)}
                          placeholder="Enter first name"
                          className="w-full min-h-[42px] rounded-xl border border-[#DCE2EC] bg-[#FAFBFD] px-3.5 py-2 text-sm text-[#0B1F3A] focus:border-[#0B1F3A] focus:bg-white"
                        />
                      </div>
                      <div>
                        <label htmlFor="reg-last" className="block text-xs font-semibold text-slate-700 mb-1">
                          Last Name
                        </label>
                        <input
                          id="reg-last"
                          type="text"
                          required
                          autoComplete="family-name"
                          value={lastName}
                          onChange={(e) => setLastName(e.target.value)}
                          placeholder="Enter last name"
                          className="w-full min-h-[42px] rounded-xl border border-[#DCE2EC] bg-[#FAFBFD] px-3.5 py-2 text-sm text-[#0B1F3A] focus:border-[#0B1F3A] focus:bg-white"
                        />
                      </div>
                    </div>

                    <div>
                      <label htmlFor="reg-roll" className="block text-xs font-semibold text-slate-700 mb-1">
                        University Roll Number
                      </label>
                      <input
                        id="reg-roll"
                        type="text"
                        required
                        autoComplete="off"
                        value={rollNumber}
                        onChange={(e) => setRollNumber(e.target.value.toUpperCase())}
                        placeholder="Enter university roll number"
                        className="w-full min-h-[42px] rounded-xl border border-[#DCE2EC] bg-[#FAFBFD] px-3.5 py-2 font-mono text-sm text-[#0B1F3A] focus:border-[#0B1F3A] focus:bg-white"
                      />
                      <p className="mt-1 text-[10px] text-slate-500">
                        Format: 10-digit KL ID, e.g. <span className="font-mono">2400030001</span>
                      </p>
                    </div>

                    <div>
                      <div className="block text-xs font-semibold text-slate-700 mb-1.5">
                        Hostel Block
                      </div>
                      <div className="grid grid-cols-3 gap-2">
                        {HOSTEL_OPTIONS.map((opt) => {
                          const selected = hostelBlock === opt.id
                          return (
                            <button
                              key={opt.id}
                              type="button"
                              onClick={() => setHostelBlock(opt.id)}
                              className={`min-h-[54px] rounded-xl border p-2 text-center transition cursor-pointer ${
                                selected
                                  ? 'border-[#0B1F3A] bg-[#0B1F3A] text-white shadow-xs'
                                  : 'border-[#DCE2EC] bg-[#FAFBFD] text-slate-700 hover:border-[#0B1F3A]/40'
                              }`}
                            >
                              <Building2
                                className={`h-3.5 w-3.5 mx-auto mb-0.5 ${
                                  selected ? 'text-[#FDE68A]' : 'text-slate-400'
                                }`}
                              />
                              <div className="text-[11px] font-bold leading-tight">{opt.id}</div>
                              <div className={`text-[9px] ${selected ? 'text-blue-100/80' : 'text-slate-400'}`}>
                                {opt.sub}
                              </div>
                            </button>
                          )
                        })}
                      </div>
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>

              <div>
                <label htmlFor="auth-email" className="block text-xs font-semibold text-slate-700 mb-1">
                  University Email
                </label>
                <input
                  id="auth-email"
                  type="email"
                  required
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="name@kluniversity.in"
                  className={`w-full min-h-[42px] rounded-xl border bg-[#FAFBFD] px-3.5 py-2 text-sm text-[#0B1F3A] focus:bg-white ${
                    emailInvalid ? 'border-rose-400 focus:border-rose-500' : 'border-[#DCE2EC] focus:border-[#0B1F3A]'
                  }`}
                />
                {emailInvalid && (
                  <p className="mt-1 text-[11px] text-rose-600">
                    Must end with <span className="font-mono">@kluniversity.in</span>
                  </p>
                )}
              </div>

              <div>
                <label htmlFor="auth-password" className="block text-xs font-semibold text-slate-700 mb-1">
                  Password
                </label>
                <div className="relative">
                  <input
                    id="auth-password"
                    type={showPassword ? 'text' : 'password'}
                    required
                    autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder={mode === 'register' ? 'Minimum 8 characters' : 'Enter your password'}
                    className="w-full min-h-[42px] rounded-xl border border-[#DCE2EC] bg-[#FAFBFD] px-3.5 py-2 pr-10 text-sm text-[#0B1F3A] focus:border-[#0B1F3A] focus:bg-white"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((p) => !p)}
                    aria-label={showPassword ? 'Hide password' : 'Show password'}
                    className="absolute inset-y-0 right-0 flex items-center px-3 text-slate-400 hover:text-[#0B1F3A] cursor-pointer"
                  >
                    {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
                {mode === 'register' && password.length > 0 && (
                  <div className="mt-1.5 space-y-1">
                    <div className="flex items-center gap-2">
                      <div className="flex-1 flex gap-1">
                        {[1, 2, 3, 4].map((lvl) => (
                          <span
                            key={lvl}
                            className={`h-1 flex-1 rounded-full transition-colors ${
                              strength.score >= lvl ? strength.color : 'bg-slate-200'
                            }`}
                          />
                        ))}
                      </div>
                      <span className="text-[10px] font-semibold text-slate-600">{strength.label}</span>
                    </div>
                  </div>
                )}
              </div>

              {mode === 'register' && (
                <div>
                  <label htmlFor="reg-confirm" className="block text-xs font-semibold text-slate-700 mb-1">
                    Confirm Password
                  </label>
                  <div className="relative">
                    <input
                      id="reg-confirm"
                      type={showConfirm ? 'text' : 'password'}
                      required
                      autoComplete="new-password"
                      value={confirmPassword}
                      onChange={(e) => setConfirmPassword(e.target.value)}
                      placeholder="Re-enter your password"
                      className={`w-full min-h-[42px] rounded-xl border bg-[#FAFBFD] px-3.5 py-2 pr-10 text-sm text-[#0B1F3A] focus:bg-white ${
                        !passwordsMatch ? 'border-rose-400' : 'border-[#DCE2EC] focus:border-[#0B1F3A]'
                      }`}
                    />
                    <button
                      type="button"
                      onClick={() => setShowConfirm((p) => !p)}
                      aria-label={showConfirm ? 'Hide confirm password' : 'Show confirm password'}
                      className="absolute inset-y-0 right-0 flex items-center px-3 text-slate-400 hover:text-[#0B1F3A] cursor-pointer"
                    >
                      {showConfirm ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                    </button>
                  </div>
                  {confirmPassword.length > 0 && (
                    <p
                      className={`mt-1 text-[11px] flex items-center gap-1 ${
                        passwordsMatch ? 'text-emerald-700' : 'text-rose-600'
                      }`}
                    >
                      {passwordsMatch ? (
                        <>
                          <CheckCircle2 className="h-3 w-3" /> Passwords match
                        </>
                      ) : (
                        'Passwords do not match'
                      )}
                    </p>
                  )}
                </div>
              )}

              {error && (
                <motion.div
                  initial={{ opacity: 0, y: -4 }}
                  animate={{ opacity: 1, y: 0 }}
                  className="flex items-start gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs text-rose-700"
                >
                  <AlertCircle className="h-4 w-4 shrink-0 mt-0.5 text-rose-600" />
                  <span>{error}</span>
                </motion.div>
              )}

              <motion.button
                whileTap={{ scale: 0.985 }}
                type="submit"
                disabled={loading}
                className="w-full min-h-[46px] inline-flex items-center justify-center gap-2 rounded-xl bg-[#0B1F3A] hover:bg-[#0F2A56] px-4 py-2.5 text-sm font-semibold text-white transition disabled:opacity-60 cursor-pointer shadow-xs"
              >
                {mode === 'login' ? (
                  <>
                    <KeyRound className="h-4 w-4" />
                    {loading ? 'Signing in...' : 'Sign In'}
                  </>
                ) : (
                  <>
                    <UserCheck className="h-4 w-4" />
                    {loading ? 'Creating account...' : 'Create Student Account'}
                  </>
                )}
              </motion.button>

              <p className="text-[11px] text-slate-500 text-center pt-1">
                {mode === 'register'
                  ? 'Student accounts only. Hostel Warden and Admin accounts are assigned by the university.'
                  : 'Official KL University residential services portal.'}
              </p>
            </form>
          </div>
        </div>
      </div>
    </div>
  )
}
