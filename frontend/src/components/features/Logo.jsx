export function LogoMark({ className = 'size-8' }) {
  return (
    <svg viewBox="0 0 64 64" className={className} role="img" aria-label="EyeCursor logo">
      <rect width="64" height="64" rx="16" fill="#1a1f2d" />
      <rect x="1" y="1" width="62" height="62" rx="15" fill="none" stroke="#8d9bff" strokeOpacity="0.25" strokeWidth="2" />
      <path d="M6 32Q32 8 58 32Q32 56 6 32Z" fill="none" stroke="#8d9bff" strokeWidth="4" strokeLinejoin="round" />
      <circle cx="32" cy="32" r="9" fill="#8d9bff" />
      <circle cx="32" cy="32" r="4" fill="#ff6178" />
    </svg>
  )
}

export default function Logo() {
  return (
    <div className="flex items-center gap-2.5">
      <LogoMark />
      <span className="text-[17px] font-semibold tracking-tight">EyeCursor</span>
    </div>
  )
}
