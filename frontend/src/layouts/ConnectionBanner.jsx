import { PlugZap, ShieldAlert, WifiOff } from 'lucide-react'
import { useConnection } from '../hooks/useAgent'
import { useUi } from '../hooks/useUi'
import Button from '../components/ui/Button'

/** Shown on every page while the local agent is not connected, so nobody mistakes an empty dashboard for a working one. */
export default function ConnectionBanner() {
  const { phase, reason, conn } = useConnection()
  const { openConnect } = useUi()
  if (phase === 'online' || phase === 'connecting') return null

  const hosted = !['127.0.0.1', 'localhost'].includes(window.location.hostname)
  const view = {
    'no-token': { icon: PlugZap, tone: 'text-iris bg-iris/10', title: 'Pair this dashboard with your local agent',
      body: 'Run the agent on this computer, then paste its address and token.' },
    unauthorized: { icon: ShieldAlert, tone: 'text-pupil bg-pupil/10', title: reason === 'rate_limited' ? 'Too many wrong tokens' : 'The agent rejected the token',
      body: reason === 'rate_limited' ? 'The agent blocked this browser for a minute. Wait, then paste the current token.' :
        'The token changed or was mistyped. Copy it again from the agent terminal.' },
    unreachable: { icon: WifiOff, tone: 'text-amber bg-amber/10', title: 'Local agent disconnected',
      body: hosted
        ? `Start the agent on this computer with --allow-origin ${window.location.origin}. Retrying automatically.`
        : 'Start it with python main.py --agent. Retrying automatically.' },
  }[phase]
  const Icon = view.icon

  return (
    <div role="status" className="mb-6 flex flex-col gap-3 rounded-xl border border-line bg-panel p-4 sm:flex-row sm:items-center">
      <span className={`grid size-10 shrink-0 place-items-center rounded-xl ${view.tone}`}><Icon className="size-5" aria-hidden="true" /></span>
      <div className="min-w-0 flex-1">
        <p className="font-semibold">{view.title}</p>
        <p className="text-sm text-muted">{view.body}</p>
        {phase !== 'no-token' && <p className="mt-0.5 text-xs text-faint">Agent address: {conn.url}</p>}
      </div>
      <Button variant="primary" onClick={openConnect}>{phase === 'no-token' ? 'Connect agent' : 'Change connection'}</Button>
    </div>
  )
}
