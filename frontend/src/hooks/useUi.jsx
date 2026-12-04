import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import ConnectDialog from '../components/features/ConnectDialog'

const UiCtx = createContext(null)

export function UiProvider({ children }) {
  const [connectOpen, setConnectOpen] = useState(false)
  const [navOpen, setNavOpen] = useState(false)
  const openConnect = useCallback(() => setConnectOpen(true), [])

  useEffect(() => {
    if (!navOpen) return undefined
    const onKey = (e) => e.key === 'Escape' && setNavOpen(false)
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [navOpen])

  const value = useMemo(() => ({ openConnect, navOpen, setNavOpen }), [openConnect, navOpen])
  return (
    <UiCtx.Provider value={value}>
      {children}
      <ConnectDialog open={connectOpen} onClose={() => setConnectOpen(false)} />
    </UiCtx.Provider>
  )
}

export function useUi() {
  return useContext(UiCtx)
}
