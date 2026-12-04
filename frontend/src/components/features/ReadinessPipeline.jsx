import { Check, Loader2, X } from 'lucide-react'

const STATE_UI = {
  done: { cls: 'bg-eye/15 text-eye border-eye/40', icon: Check },
  active: { cls: 'bg-iris/15 text-iris border-iris/50', icon: Loader2 },
  error: { cls: 'bg-pupil/15 text-pupil border-pupil/40', icon: X },
  todo: { cls: 'bg-raised text-faint border-line', icon: null },
}

/** A real sequence: each step needs the one before it.  The connector turns green once a step is done. */
export default function ReadinessPipeline({ steps }) {
  return (
    <ol className="space-y-0">
      {steps.map((s, i) => {
        const ui = STATE_UI[s.state]
        const Icon = ui.icon
        const last = i === steps.length - 1
        return (
          <li key={s.key} className="relative flex gap-3.5 pb-5 last:pb-0">
            {!last && <span className={`absolute left-[13px] top-7 h-[calc(100%-1.75rem)] w-px ${s.state === 'done' ? 'bg-eye/40' : 'bg-line-strong'}`} aria-hidden="true" />}
            <span className={`relative grid size-7 shrink-0 place-items-center rounded-full border text-xs font-semibold ${ui.cls}`}>
              {Icon ? <Icon className={`size-3.5 ${s.state === 'active' ? 'spin' : ''}`} aria-hidden="true" /> : i + 1}
            </span>
            <div className="min-w-0 pt-0.5">
              <p className="text-sm font-medium leading-tight">
                {s.title}
                <span className="sr-only">: {s.state === 'done' ? 'ready' : s.state === 'error' ? 'problem' : s.state === 'active' ? 'in progress' : 'waiting'}</span>
              </p>
              <p className={`mt-0.5 text-sm ${s.state === 'error' ? 'text-pupil' : 'text-muted'}`}>{s.detail}</p>
            </div>
          </li>
        )
      })}
    </ol>
  )
}
