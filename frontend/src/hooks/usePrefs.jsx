import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import { DEFAULT_PREFS, loadPrefs, resetPrefs, savePrefs } from '../services/storage'

const PrefsCtx = createContext(null)

export function PrefsProvider({ children }) {
  const [prefs, setPrefs] = useState(loadPrefs)

  useEffect(() => {
    document.documentElement.dataset.reduceMotion = prefs.reduceMotion ? 'true' : 'false'
  }, [prefs.reduceMotion])

  useEffect(() => {
    const mq = window.matchMedia ? window.matchMedia('(prefers-color-scheme: light)') : null
    const apply = () => {
      const light = prefs.theme === 'light' || (prefs.theme === 'system' && mq?.matches)
      document.documentElement.dataset.theme = light ? 'light' : 'dark'
      document.querySelector('meta[name="theme-color"]')?.setAttribute('content', light ? '#f4f6fb' : '#0d1017')
    }
    apply()
    if (prefs.theme !== 'system' || !mq) return undefined
    mq.addEventListener('change', apply)
    return () => mq.removeEventListener('change', apply)
  }, [prefs.theme])

  const update = useCallback((patch) => {
    setPrefs((p) => {
      const next = { ...p, ...patch }
      savePrefs(next)
      return next
    })
  }, [])
  const reset = useCallback(() => {
    resetPrefs()
    setPrefs({ ...DEFAULT_PREFS })
  }, [])

  const value = useMemo(() => ({ prefs, update, reset }), [prefs, update, reset])
  return <PrefsCtx.Provider value={value}>{children}</PrefsCtx.Provider>
}

export function usePrefs() {
  return useContext(PrefsCtx)
}
