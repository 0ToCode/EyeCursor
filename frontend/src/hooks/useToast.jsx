import { createContext, useCallback, useContext, useMemo, useRef, useState } from 'react'
import { AlertTriangle, CheckCircle2, Info, X, XCircle } from 'lucide-react'

const ToastCtx = createContext(null)
const TONES = {
  success: { icon: CheckCircle2, cls: 'text-eye' },
  error: { icon: XCircle, cls: 'text-pupil' },
  warning: { icon: AlertTriangle, cls: 'text-amber' },
  info: { icon: Info, cls: 'text-iris' },
}

export function ToastProvider({ children }) {
  const [items, setItems] = useState([])
  const nextId = useRef(1)

  const dismiss = useCallback((id) => setItems((xs) => xs.filter((x) => x.id !== id)), [])
  const push = useCallback((tone, message, opts = {}) => {
    const id = nextId.current++
    setItems((xs) => [...xs.slice(-3), { id, tone, message, title: opts.title }])
    const ms = opts.duration ?? (tone === 'error' ? 8000 : 4500)
    if (ms > 0) setTimeout(() => dismiss(id), ms)
    return id
  }, [dismiss])

  const api = useMemo(() => ({
    success: (m, o) => push('success', m, o),
    error: (m, o) => push('error', m, o),
    warning: (m, o) => push('warning', m, o),
    info: (m, o) => push('info', m, o),
    dismiss,
  }), [push, dismiss])

  return (
    <ToastCtx.Provider value={api}>
      {children}
      <div className="pointer-events-none fixed inset-x-0 bottom-0 z-[80] flex flex-col items-center gap-2 p-4 sm:items-end"
           role="region" aria-label="Notifications" aria-live="polite">
        {items.map((t) => {
          const { icon: Icon, cls } = TONES[t.tone]
          return (
            <div key={t.id} className="toast-in pointer-events-auto flex w-full max-w-sm items-start gap-3 rounded-xl bg-raised p-3.5 pr-2.5 shadow-pop"
                 role={t.tone === 'error' ? 'alert' : 'status'}>
              <Icon className={`mt-0.5 size-5 shrink-0 ${cls}`} aria-hidden="true" />
              <div className="min-w-0 flex-1 text-sm">
                {t.title && <p className="font-semibold">{t.title}</p>}
                <p className={t.title ? 'text-muted' : ''}>{t.message}</p>
              </div>
              <button onClick={() => dismiss(t.id)} aria-label="Dismiss notification"
                      className="rounded-md p-1 text-faint hover:bg-hover hover:text-fg"><X className="size-4" /></button>
            </div>
          )
        })}
      </div>
    </ToastCtx.Provider>
  )
}

export function useToast() {
  return useContext(ToastCtx)
}
