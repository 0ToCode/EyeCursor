import { AlertTriangle, Loader2 } from 'lucide-react'

export function EmptyState({ icon: Icon, title, children, action, className = '' }) {
  return (
    <div className={`flex flex-col items-center px-6 py-12 text-center ${className}`}>
      {Icon && <span className="mb-4 grid size-12 place-items-center rounded-2xl bg-raised text-iris"><Icon className="size-6" aria-hidden="true" /></span>}
      <h3 className="text-base font-semibold">{title}</h3>
      {children && <div className="mt-1.5 max-w-md text-sm text-muted">{children}</div>}
      {action && <div className="mt-5 flex flex-wrap justify-center gap-2">{action}</div>}
    </div>
  )
}

export function ErrorState({ title, children, action, className = '' }) {
  return (
    <div role="alert" className={`flex gap-4 rounded-xl border border-pupil/30 bg-pupil/[0.07] p-4 ${className}`}>
      <AlertTriangle className="mt-0.5 size-5 shrink-0 text-pupil" aria-hidden="true" />
      <div className="min-w-0 flex-1">
        <p className="font-semibold">{title}</p>
        {children && <div className="mt-1 space-y-1 text-sm text-muted">{children}</div>}
        {action && <div className="mt-3 flex flex-wrap gap-2">{action}</div>}
      </div>
    </div>
  )
}

export function Skeleton({ className = '' }) {
  return <div className={`skeleton rounded-lg ${className}`} aria-hidden="true" />
}

export function Spinner({ label = 'Loading' }) {
  return <span className="inline-flex items-center gap-2 text-sm text-muted"><Loader2 className="size-4 spin" aria-hidden="true" />{label}</span>
}
