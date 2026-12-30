import { useState } from 'react'

/**
 * KL University Architectural Skyline Backdrop with optional drop-in photo (`/kl-campus-hero.jpg`).
 * Drop any campus photo at `module_1/frontend/public/kl-campus-hero.jpg` to render it automatically.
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
    <div className={`pointer-events-none select-none overflow-hidden ${className}`}>
      <img
        src="/kl-campus-hero.jpg"
        alt="KL University Campus"
        onLoad={() => setPhotoLoaded(true)}
        onError={() => setPhotoLoaded(false)}
        className={`absolute inset-0 h-full w-full object-cover transition-opacity duration-500 ${
          photoLoaded ? (variant === 'navy' ? 'opacity-25' : 'opacity-20') : 'opacity-0'
        }`}
      />
      {/* Ambient sunlit glow orb */}
      <div
        className={`animate-sun-drift absolute -top-12 right-10 h-44 w-44 rounded-full blur-2xl ${
          variant === 'navy' ? 'bg-amber-300/20' : 'bg-amber-300/30'
        }`}
      />
      {/* Built-in Sunlit Architectural KL University Skyline SVG */}
      <svg
        viewBox="0 0 800 220"
        preserveAspectRatio="xMidYMax slice"
        className={`relative w-full h-full ${variant === 'navy' ? 'text-white/15' : 'text-[#0F2B5B]/12'}`}
        fill="currentColor"
      >
        <defs>
          <linearGradient id={`klSky-${variant}`} x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor={variant === 'navy' ? '#FDE68A' : '#93C5FD'} stopOpacity="0.18" />
            <stop offset="100%" stopColor={variant === 'navy' ? '#60A5FA' : '#FDE68A'} stopOpacity="0.02" />
          </linearGradient>
        </defs>
        <ellipse cx="640" cy="48" rx="180" ry="64" fill={`url(#klSky-${variant})`} />
        {/* Distant hills & sunlit dome */}
        <path d="M0 190 Q160 150 320 185 T640 178 L800 190 L800 220 L0 220 Z" opacity="0.45" />
        {/* Left Academic Wing */}
        <rect x="40" y="110" width="130" height="110" rx="6" opacity="0.72" />
        <rect x="58" y="128" width="18" height="24" rx="2" fill={variant === 'navy' ? '#0F2B5B' : '#FAF7F2'} opacity="0.75" />
        <rect x="88" y="128" width="18" height="24" rx="2" fill={variant === 'navy' ? '#0F2B5B' : '#FAF7F2'} opacity="0.75" />
        <rect x="118" y="128" width="18" height="24" rx="2" fill={variant === 'navy' ? '#0F2B5B' : '#FAF7F2'} opacity="0.75" />
        {/* Central Clocktower & Arch Block */}
        <rect x="290" y="72" width="210" height="148" rx="6" opacity="0.86" />
        <rect x="372" y="28" width="46" height="44" rx="4" opacity="0.95" />
        <polygon points="395,8 364,30 426,30" opacity="0.95" />
        <circle cx="395" cy="50" r="10" fill={variant === 'navy' ? '#FBBF24' : '#2563EB'} opacity="0.78" />
        {/* Classical arches */}
        <path d="M318 220 V168 A16 16 0 0 1 350 168 V220 Z" fill={variant === 'navy' ? '#0F2B5B' : '#FAF7F2'} opacity="0.58" />
        <path d="M379 220 V162 A16 16 0 0 1 411 162 V220 Z" fill={variant === 'navy' ? '#0F2B5B' : '#FAF7F2'} opacity="0.58" />
        <path d="M440 220 V168 A16 16 0 0 1 472 168 V220 Z" fill={variant === 'navy' ? '#0F2B5B' : '#FAF7F2'} opacity="0.58" />
        {/* Right Hostel / Engineering Towers */}
        <rect x="545" y="96" width="115" height="124" rx="6" opacity="0.72" />
        <rect x="678" y="124" width="88" height="96" rx="6" opacity="0.6" />
        {/* Courtyard trees */}
        <circle cx="235" cy="182" r="24" opacity="0.5" />
        <circle cx="262" cy="190" r="18" opacity="0.45" />
        <circle cx="525" cy="186" r="20" opacity="0.48" />
      </svg>
    </div>
  )
}
