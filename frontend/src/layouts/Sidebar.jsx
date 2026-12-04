import { NavLink } from 'react-router-dom'
import { ChartColumn, CircleHelp, LayoutDashboard, MousePointer2, ScanEye, SlidersHorizontal, Target, X } from 'lucide-react'
import Logo from '../components/features/Logo'
import { useConnection, useSlice } from '../hooks/useAgent'
import { useUi } from '../hooks/useUi'

export const NAV = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard, end: true },
  { to: '/live', label: 'Live tracking', icon: ScanEye },
  { to: '/calibration', label: 'Calibration', icon: Target },
  { to: '/control', label: 'Cursor control', icon: MousePointer2 },
  { to: '/analytics', label: 'Analytics', icon: ChartColumn },
  { to: '/settings', label: 'Settings', icon: SlidersHorizontal },
  { to: '/help', label: 'Help and about', icon: CircleHelp },
]

function Links({ onNavigate }) {
  return (
    <nav aria-label="Main" className="flex flex-col gap-0.5">
      {NAV.map(({ to, label, icon: Icon, end }) => (
        <NavLink key={to} to={to} end={end} onClick={onNavigate}
          className={({ isActive }) => `group relative flex items-center gap-3 rounded-control px-3 py-2 text-sm font-medium transition-colors
            ${isActive ? 'bg-iris/10 text-fg ring-1 ring-iris/20' : 'text-muted hover:bg-raised/60 hover:text-fg'}`}>
          {({ isActive }) => (
            <>
              {isActive && <span className="absolute -left-3 top-2 h-5 w-[3px] rounded-r bg-iris" aria-hidden="true" />}
              <Icon className={`size-[18px] ${isActive ? 'text-iris' : 'text-faint group-hover:text-muted'}`} aria-hidden="true" />
              {label}
            </>
          )}
        </NavLink>
      ))}
    </nav>
  )
}

function AgentFooter() {
  const { online, phase } = useConnection()
  const agent = useSlice('agent')
  const { openConnect } = useUi()
  return (
    <button onClick={openConnect} className="w-full rounded-xl border border-line bg-panel p-3 text-left transition-colors hover:bg-raised">
      <span className="flex items-center gap-2 text-sm font-medium">
        <span className={`size-2 rounded-full ${online ? 'bg-eye' : phase === 'connecting' ? 'bg-amber' : 'bg-pupil'}`} aria-hidden="true" />
        {online ? 'Agent connected' : phase === 'connecting' ? 'Connecting…' : 'Agent offline'}
      </span>
      <span className="mt-0.5 block truncate text-xs text-faint">
        {online && agent ? `Version ${agent.version}${agent.view_only ? ', view-only' : ''}` : 'Click to connect'}
      </span>
    </button>
  )
}

export default function Sidebar() {
  const { navOpen, setNavOpen } = useUi()
  return (
    <>
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 flex-col border-r border-line bg-ink px-6 py-5 lg:flex">
        <div className="mb-7"><Logo /></div>
        <Links />
        <div className="mt-auto"><AgentFooter /></div>
      </aside>

      {navOpen && (
        <div className="fixed inset-0 z-50 lg:hidden">
          <div className="absolute inset-0 bg-sunken/80 backdrop-blur-sm" onClick={() => setNavOpen(false)} />
          <aside className="dialog-in absolute inset-y-0 left-0 flex w-72 max-w-[85vw] flex-col bg-ink px-6 py-5 shadow-pop" aria-label="Navigation">
            <div className="mb-7 flex items-center justify-between">
              <Logo />
              <button onClick={() => setNavOpen(false)} aria-label="Close navigation" className="rounded-lg p-1.5 text-muted hover:bg-raised"><X className="size-5" /></button>
            </div>
            <Links onNavigate={() => setNavOpen(false)} />
            <div className="mt-auto"><AgentFooter /></div>
          </aside>
        </div>
      )}
    </>
  )
}
