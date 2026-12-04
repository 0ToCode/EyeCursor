import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react'
import { AlertTriangle, ShieldAlert } from 'lucide-react'
import Button from '../components/ui/Button'

const ConfirmCtx = createContext(null)

/** Promise based confirmation dialog:  if (await confirm({ title, body, confirmLabel })) { ... } */
export function ConfirmProvider({ children }) {
  const [req, setReq] = useState(null)
  const resolver = useRef(null)
  const confirmBtn = useRef(null)

  const confirm = useCallback((options) => new Promise((resolve) => {
    resolver.current = resolve
    setReq(options)
  }), [])

  const close = useCallback((answer) => {
    resolver.current?.(answer)
    resolver.current = null
    setReq(null)
  }, [])

  useEffect(() => {
    if (!req) return undefined
    const previous = document.activeElement
    confirmBtn.current?.focus()
    const onKey = (e) => {
      if (e.key === 'Escape') {
        e.stopPropagation()
        close(false)
      }
    }
    window.addEventListener('keydown', onKey, true)
    return () => {
      window.removeEventListener('keydown', onKey, true)
      previous?.focus?.()
    }
  }, [req, close])

  const danger = req?.tone === 'danger'
  const Icon = danger ? ShieldAlert : AlertTriangle
  return (
    <ConfirmCtx.Provider value={confirm}>
      {children}
      {req && (
        <div className="fixed inset-0 z-[90] grid place-items-center bg-sunken/80 p-4 backdrop-blur-sm" onMouseDown={() => close(false)}>
          <div role="alertdialog" aria-modal="true" aria-labelledby="confirm-title" aria-describedby="confirm-body"
               className="dialog-in w-full max-w-md rounded-2xl bg-panel p-6 shadow-pop" onMouseDown={(e) => e.stopPropagation()}>
            <div className="flex items-start gap-4">
              <span className={`grid size-10 shrink-0 place-items-center rounded-xl ${danger ? 'bg-pupil/15 text-pupil' : 'bg-amber/15 text-amber'}`}>
                <Icon className="size-5" aria-hidden="true" />
              </span>
              <div>
                <h2 id="confirm-title" className="text-lg font-semibold">{req.title}</h2>
                <div id="confirm-body" className="mt-1.5 space-y-2 text-sm text-muted">{req.body}</div>
              </div>
            </div>
            <div className="mt-6 flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
              <Button variant="secondary" onClick={() => close(false)}>{req.cancelLabel || 'Cancel'}</Button>
              <Button ref={confirmBtn} variant={danger ? 'danger' : 'primary'} onClick={() => close(true)}>
                {req.confirmLabel || 'Confirm'}
              </Button>
            </div>
          </div>
        </div>
      )}
    </ConfirmCtx.Provider>
  )
}

export function useConfirm() {
  return useContext(ConfirmCtx)
}
