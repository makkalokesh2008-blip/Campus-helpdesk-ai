import React, { createContext, useContext, useEffect, useState } from 'react'
import {
  authApi,
  loadSession,
  refreshAccessToken,
  registerSessionListener,
  type StoredSession,
} from '../api/client'

interface AuthContextValue {
  session: StoredSession | null
  secondsRemaining: number
  isRefreshing: boolean
  login: (email: string, password: string) => Promise<void>
  registerStudent: (payload: {
    email: string
    password: string
    first_name: string
    last_name: string
    hostel_block: 'Hostel-A' | 'Hostel-B' | 'Hostel-C'
    roll_number: string
    room_number?: string
  }) => Promise<void>
  forceRefresh: () => Promise<boolean>
  logout: () => Promise<void>
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [session, setSession] = useState<StoredSession | null>(() => loadSession())
  const [nowMs, setNowMs] = useState(() => Date.now())
  const [isRefreshing, setIsRefreshing] = useState(false)

  useEffect(() => {
    registerSessionListener((updated) => setSession(updated))
  }, [])

  useEffect(() => {
    const id = window.setInterval(() => setNowMs(Date.now()), 1000)
    return () => window.clearInterval(id)
  }, [])

  const secondsRemaining = session
    ? Math.max(0, Math.floor((session.expiresAt - nowMs) / 1000))
    : 0

  // Proactive silent access-token refresh before 15m expiry so active users stay signed in seamlessly
  useEffect(() => {
    if (!session || isRefreshing || secondsRemaining > 90) return
    let cancelled = false
    setIsRefreshing(true)
    refreshAccessToken()
      .then((updated) => {
        if (!cancelled && updated) setSession(updated)
      })
      .finally(() => {
        if (!cancelled) setIsRefreshing(false)
      })
    return () => {
      cancelled = true
    }
  }, [session, secondsRemaining, isRefreshing])

  const login = async (email: string, password: string) => {
    const next = await authApi.login(email, password)
    setSession(next)
  }

  const registerStudent = async (payload: {
    email: string
    password: string
    first_name: string
    last_name: string
    hostel_block: 'Hostel-A' | 'Hostel-B' | 'Hostel-C'
    roll_number: string
    room_number?: string
  }) => {
    const next = await authApi.registerStudent(payload)
    setSession(next)
  }

  const forceRefresh = async () => {
    setIsRefreshing(true)
    try {
      const updated = await refreshAccessToken()
      setSession(updated)
      return Boolean(updated)
    } finally {
      setIsRefreshing(false)
    }
  }

  const logout = async () => {
    await authApi.logout(session?.refreshToken)
    setSession(null)
  }

  return (
    <AuthContext.Provider
      value={{
        session,
        secondsRemaining,
        isRefreshing,
        login,
        registerStudent,
        forceRefresh,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider')
  return ctx
}
