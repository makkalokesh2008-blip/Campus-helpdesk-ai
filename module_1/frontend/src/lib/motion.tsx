import { useEffect, useState } from 'react'
import { motion } from 'framer-motion'

export const SPRING_SNAPPY = { type: 'spring' as const, stiffness: 420, damping: 34, mass: 0.8 }
export const EASE_EDITORIAL = [0.22, 1, 0.36, 1] as const

export function AnimatedCounter({ value, durationMs = 550 }: { value: number; durationMs?: number }) {
  const [display, setDisplay] = useState(0)

  useEffect(() => {
    const target = Number.isFinite(value) ? value : 0
    const start = display
    const diff = target - start
    if (diff === 0) return
    const started = performance.now()
    let raf = 0
    const tick = (now: number) => {
      const t = Math.min(1, (now - started) / durationMs)
      const eased = 1 - Math.pow(1 - t, 3)
      setDisplay(Math.round(start + diff * eased))
      if (t < 1) raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value, durationMs])

  return <span className="tabular-nums">{String(display).padStart(2, '0')}</span>
}

export function AnimatedCheckmark({ className = 'h-12 w-12 text-emerald-600' }: { className?: string }) {
  return (
    <svg viewBox="0 0 52 52" className={className} fill="none">
      <motion.circle
        cx="26"
        cy="26"
        r="22"
        stroke="currentColor"
        strokeWidth="3"
        strokeLinecap="round"
        initial={{ pathLength: 0, opacity: 0.4 }}
        animate={{ pathLength: 1, opacity: 1 }}
        transition={{ duration: 0.45, ease: EASE_EDITORIAL }}
      />
      <motion.path
        d="M16 27l7 7 13-15"
        stroke="currentColor"
        strokeWidth="3.2"
        strokeLinecap="round"
        strokeLinejoin="round"
        initial={{ pathLength: 0 }}
        animate={{ pathLength: 1 }}
        transition={{ duration: 0.35, delay: 0.25, ease: EASE_EDITORIAL }}
      />
    </svg>
  )
}

export function AudioWaveform({ active }: { active: boolean }) {
  const heights = [38, 62, 48, 86, 54, 92, 66, 42, 78, 96, 58, 44, 82, 60, 90, 48, 74, 52, 84, 40, 68, 92, 56, 42]
  return (
    <div className="flex items-center justify-center gap-1 h-10" aria-hidden="true">
      {heights.map((h, i) => (
        <span
          key={i}
          className={`w-1 rounded-full transition-colors ${
            active ? 'bg-[#D9532F] animate-wave-bar' : 'bg-slate-300'
          }`}
          style={{
            height: `${Math.max(18, h * 0.42)}px`,
            animationDelay: active ? `${(i % 8) * 0.09}s` : undefined,
          }}
        />
      ))}
    </div>
  )
}
