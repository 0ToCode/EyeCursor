const TONES = {
  ok: 'bg-eye/12 text-eye',
  warn: 'bg-amber/12 text-amber',
  bad: 'bg-pupil/12 text-pupil',
  info: 'bg-iris/14 text-iris',
  idle: 'bg-raised text-muted',
}
const DOT = { ok: 'bg-eye', warn: 'bg-amber', bad: 'bg-pupil', info: 'bg-iris', idle: 'bg-faint' }

export default function StatusPill({ tone = 'idle', children, className = '' }) {
  return (
    <span className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2.5 py-1 text-xs font-medium ${TONES[tone]} ${className}`}>
      <span className={`size-1.5 rounded-full ${DOT[tone]}`} aria-hidden="true" />
      {children}
    </span>
  )
}
