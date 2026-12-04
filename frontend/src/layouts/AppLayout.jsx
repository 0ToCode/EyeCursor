import { useEffect } from 'react'
import { Outlet, useLocation } from 'react-router-dom'
import Sidebar from './Sidebar'
import Topbar from './Topbar'
import ConnectionBanner from './ConnectionBanner'
import { useActions } from '../hooks/useAgent'
import { useEnableControl } from '../hooks/useControlFlow'
import { useAgentSliceRef } from './useAgentSliceRef'

export default function AppLayout() {
  const { pathname } = useLocation()
  const actions = useActions()
  const enableControl = useEnableControl()
  const controlRef = useAgentSliceRef('control')

  // F8 toggles (enabling still asks for confirmation); Esc stops.  Both only act while this tab has focus.
  useEffect(() => {
    const onKey = (e) => {
      const c = controlRef.current
      if (e.key === 'F8') {
        e.preventDefault()
        if (c?.enabled) actions.emergencyStop()
        else if (c?.available) enableControl()
      } else if (e.key === 'Escape' && c?.enabled) {
        actions.emergencyStop()
      }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [actions, enableControl, controlRef])

  return (
    <div className="min-h-dvh bg-ink">
      <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-[200] focus:rounded-lg focus:bg-iris focus:px-4 focus:py-2 focus:text-ink">Skip to content</a>
      <Sidebar />
      <div className="lg:pl-64">
        <Topbar />
        <main id="main" className="mx-auto w-full max-w-6xl px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
          <ConnectionBanner />
          <div key={pathname} className="page-in"><Outlet /></div>
        </main>
      </div>
    </div>
  )
}
