import { useLocation } from 'react-router-dom'
import { Menu, Moon, OctagonX, Sun } from 'lucide-react'
import { NAV } from './Sidebar'
import Button from '../components/ui/Button'
import StatusPill from '../components/ui/StatusPill'
import { useActions, useConnection, useSlice } from '../hooks/useAgent'
import { useUi } from '../hooks/useUi'
import { usePrefs } from '../hooks/usePrefs'

export default function Topbar() {
  const { pathname } = useLocation()
  const { online, phase } = useConnection()
  const camera = useSlice('camera')
  const control = useSlice('control')
  const actions = useActions()
  const { setNavOpen, openConnect } = useUi()
  const page = NAV.find((n) => (n.end ? pathname === n.to : pathname.startsWith(n.to)))?.label || 'EyeCursor'
  const on = !!control?.enabled
  const { prefs, update } = usePrefs()
  const isLight = document.documentElement.dataset.theme === 'light'

  return (
    <header className="sticky top-0 z-20 flex h-16 items-center gap-3 border-b border-line bg-ink/80 px-4 backdrop-blur-md sm:px-6 lg:px-8">
      <button onClick={() => setNavOpen(true)} aria-label="Open navigation" className="-ml-1 rounded-lg p-2 text-muted hover:bg-raised hover:text-fg lg:hidden">
        <Menu className="size-5" />
      </button>
      <h1 className="truncate text-[17px] font-semibold">{page}</h1>

      <div className="ml-auto flex items-center gap-2">
        <div className="hidden items-center gap-2 md:flex">
          <button onClick={openConnect} aria-label="Agent connection settings">
            <StatusPill tone={online ? 'ok' : phase === 'connecting' ? 'warn' : 'bad'}>
              {online ? 'Agent online' : phase === 'connecting' ? 'Connecting' : 'Agent offline'}
            </StatusPill>
          </button>
          {online && <StatusPill tone={camera?.running ? 'ok' : 'idle'}>{camera?.running ? 'Camera on' : 'Camera off'}</StatusPill>}
          {online && <StatusPill tone={on ? 'warn' : 'idle'}>{on ? 'Cursor control on' : 'Control off'}</StatusPill>}
        </div>
        <button onClick={() => update({ theme: isLight ? 'dark' : 'light' })} aria-label={isLight ? 'Switch to dark theme' : 'Switch to light theme'}
                title={isLight ? 'Dark theme' : 'Light theme'} data-theme-pref={prefs.theme}
                className="grid size-8 place-items-center rounded-control border border-line text-muted transition-colors hover:bg-raised hover:text-fg">
          {isLight ? <Moon className="size-4" aria-hidden="true" /> : <Sun className="size-4" aria-hidden="true" />}
        </button>
        <Button variant={on ? 'danger' : 'outlineDanger'} size="sm" icon={OctagonX} disabled={!online}
                className={on ? 'pulse-danger' : ''} onClick={() => actions.emergencyStop()}
                aria-label="Emergency stop: switch cursor control off">
          <span className="hidden sm:inline">Emergency stop</span><span className="sm:hidden">Stop</span>
        </Button>
      </div>
    </header>
  )
}
