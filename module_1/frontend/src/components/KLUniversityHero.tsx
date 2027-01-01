import { useState } from 'react'

/**
 * KL University architectural blueprint backdrop with subtle breathing geometry.
 */
export function KLCampusBackdrop({
  variant = 'navy',
  className = '',
}: {
  variant?: 'navy' | 'cream'
  className?: string
}) {
  const [photoLoaded, setPhotoLoaded] = useState(false)

  return (
    <div className={`pointer-events-none select-none overflow-hidden ${className}`} aria-hidden="true">
      <img
        src="/kl-campus-hero.jpg"
        alt=""
        onLoad={() => setPhotoLoaded(true)}
        onError={() => setPhotoLoaded(false)}
        className={`absolute inset-0 h-full w-full object-cover transition-opacity duration-700 ${
          photoLoaded ? (variant === 'navy' ? 'opacity-20' : 'opacity-15') : 'opacity-0'
        }`}
      />
      <div
        className={`animate-blueprint-breathe absolute -top-20 -right-12 h-72 w-72 rounded-full blur-3xl ${
          variant === 'navy' ? 'bg-[#C8922A]/20' : 'bg-[#1D4ED8]/10'
        }`}
      />
      <svg
        viewBox="0 0 800 320"
        preserveAspectRatio="xMidYMax slice"
        className={`relative w-full h-full ${variant === 'navy' ? 'text-white/10' : 'text-[#0B1F3A]/8'}`}
        fill="none"
        stroke="currentColor"
        strokeWidth="1"
      >
        {/* Subtle blueprint drafting grid */}
        <path d="M0 80 H800 M0 160 H800 M0 240 H800" strokeDasharray="4 8" opacity="0.5" />
        <path d="M160 0 V320 M320 0 V320 M480 0 V320 M640 0 V320" strokeDasharray="4 8" opacity="0.4" />
        {/* Architectural arch silhouettes */}
        <g fill="currentColor" stroke="none">
          <rect x="44" y="210" width="128" height="110" rx="4" opacity="0.42" />
          <rect x="292" y="168" width="216" height="152" rx="4" opacity="0.52" />
          <rect x="374" y="128" width="52" height="40" rx="3" opacity="0.6" />
          <polygon points="400,104 364,130 436,130" opacity="0.62" />
          <circle cx="400" cy="148" r="8" fill={variant === 'navy' ? '#C8922A' : '#1D4ED8'} opacity="0.22" />
          <rect x="556" y="196" width="120" height="124" rx="4" opacity="0.44" />
          <rect x="692" y="220" width="84" height="100" rx="4" opacity="0.34" />
        </g>
        {/* Graceful concentric courtyard arcs */}
        <circle cx="400" cy="280" r="190" opacity="0.35" />
        <circle cx="400" cy="280" r="250" opacity="0.22" strokeDasharray="6 10" />
      </svg>
    </div>
  )
}

export function KLCrestMark({ className = 'h-9 w-9' }: { className?: string }) {
  return (
    <svg viewBox="0 0 40 40" className={className} fill="none" aria-hidden="true">
      <rect x="2" y="2" width="36" height="36" rx="10" fill="rgba(255,255,255,0.12)" stroke="rgba(200,146,42,0.8)" strokeWidth="1.5" />
      <path d="M9.5 27.5V12.5h3v6.5L18.8 12.5h3.7l-6.2 6.6 6.6 8.4h-3.8l-5-6.4-1.6 1.6v4.8h-3z" fill="#FFFFFF" />
      <path d="M24 12.5h3v12.2h5.2v2.8H24v-15z" fill="#FDE68A" />
    </svg>
  )
}
