import { CheckCircle2, Circle, Keyboard, MousePointer2, OctagonX, Power, ShieldCheck } from 'lucide-react'
import Button from '../components/ui/Button'
import Kbd from '../components/ui/Kbd'
import Panel, { PanelHeader } from '../components/ui/Panel'
import StatusPill from '../components/ui/StatusPill'
import { EmptyState } from '../components/ui/States'
import CursorTuning from '../components/features/CursorTuning'
import { useActions, useConnection, useSlice } from '../hooks/useAgent'
import { useEnableControl } from '../hooks/useControlFlow'
import { DIRECTION_LABEL } from '../services/format'

function Check({ ok, children, hint }) {
  const Icon = ok ? CheckCircle2 : Circle
  return (
    <li className="flex items-start gap-3 text-sm">
      <Icon className={`mt-0.5 size-4 shrink-0 ${ok ? 'text-eye' : 'text-faint'}`} aria-hidden="true" />
      <span><span className={ok ? '' : 'text-muted'}>{children}</span>{!ok && hint && <span className="block text-faint">{hint}</span>}</span>
    </li>
  )
}

const CLICK_LABEL = { off: 'Clicking is off', dwell: 'Dwell click', blink: 'Long-blink click' }

export default function CursorControl() {
  const { online } = useConnection()
  const control = useSlice('control')
  const camera = useSlice('camera')
  const calibration = useSlice('calibration')
  const detection = useSlice('detection')
  const agent = useSlice('agent')
  const actions = useActions()
  const enableControl = useEnableControl()

  if (!online) {
    return <Panel><EmptyState icon={MousePointer2} title="Cursor control needs the local agent">Connect the agent using the banner above. The mouse is only ever moved by the agent on your own computer.</EmptyState></Panel>
  }
  const on = !!control?.enabled
  const hk = agent?.hotkeys
  const cursor = control?.cursor

  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_24rem]">
      <div className="space-y-6">
        <Panel className={on ? 'border-amber/40' : ''}>
          <div className="flex flex-col gap-5 p-6 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-start gap-4">
              <span className={`grid size-12 shrink-0 place-items-center rounded-2xl ${on ? 'bg-amber/15 text-amber' : 'bg-raised text-muted'}`}><Power className="size-6" aria-hidden="true" /></span>
              <div>
                <h2 className="text-xl font-semibold">{on ? 'Your eyes are moving the cursor' : 'Cursor control is off'}</h2>
                <p className="mt-1 text-muted">{on ? 'Press F8 or Esc, or hit Emergency stop, to take the mouse back.' : 'Nothing moves until you turn it on. It never turns on by itself.'}</p>
              </div>
            </div>
            <div className="flex shrink-0 gap-2">
              {on
                ? <Button variant="danger" size="lg" icon={OctagonX} onClick={() => actions.disableControl()}>Disable</Button>
                : <Button variant="success" size="lg" icon={MousePointer2} disabled={!control?.available} onClick={enableControl}>Enable cursor control</Button>}
            </div>
          </div>
          <div className="grid gap-6 border-t border-line p-6 sm:grid-cols-2">
            <div>
              <h3 className="mb-3 text-sm font-semibold">Before you can enable it</h3>
              <ul className="space-y-2.5">
                <Check ok={!!camera?.running} hint="Start the camera on the Live tracking page.">Camera is running</Check>
                <Check ok={!!detection?.tracking} hint="Face the camera so both eyes are visible.">Eyes are tracked</Check>
                <Check ok={!!calibration?.calibrated} hint="Run the nine-point calibration.">Calibration is valid</Check>
                <Check ok={!control?.view_only} hint="The agent was started with --view-only. Restart it without that flag.">Agent allows mouse control</Check>
              </ul>
            </div>
            <div>
              <h3 className="mb-3 text-sm font-semibold">Movement</h3>
              <dl className="space-y-2.5 text-sm">
                <div className="flex justify-between gap-4"><dt className="text-muted">Status</dt>
                  <dd><StatusPill tone={on ? (cursor ? 'ok' : 'warn') : 'idle'}>{on ? (cursor ? 'Moving the cursor' : 'On, waiting for your eyes') : 'Idle'}</StatusPill></dd></div>
                <div className="flex justify-between gap-4"><dt className="text-muted">Cursor position</dt><dd className="tnum font-medium">{cursor ? `${cursor[0]}, ${cursor[1]} px` : '–'}</dd></div>
                <div className="flex justify-between gap-4"><dt className="text-muted">Looking</dt><dd className="font-medium">{detection?.direction ? DIRECTION_LABEL[detection.direction] : '–'}</dd></div>
                <div className="flex justify-between gap-4"><dt className="text-muted">Clicking</dt><dd className="font-medium">{CLICK_LABEL[control?.click_mode || 'off']}</dd></div>
                {control?.click_mode === 'dwell' && on && (
                  <div>
                    <div className="mb-1 flex justify-between text-xs text-faint"><span>Dwell progress</span><span className="tnum">{Math.round(control.dwell_progress * 100)}%</span></div>
                    <div className="h-1.5 overflow-hidden rounded-full bg-raised"><div className="h-full rounded-full bg-amber transition-[width] duration-100" style={{ width: `${control.dwell_progress * 100}%` }} /></div>
                  </div>
                )}
              </dl>
            </div>
          </div>
        </Panel>

        <Panel>
          <PanelHeader title="Tune the cursor" description="Changes apply immediately and are saved." icon={MousePointer2} />
          <div className="p-5"><CursorTuning /></div>
        </Panel>
      </div>

      <div className="space-y-6">
        <Panel className="border-pupil/25">
          <PanelHeader title="Emergency stop" icon={ShieldCheck}
            description="Any of these takes the mouse back immediately." />
          <ul className="space-y-4 p-5 text-sm">
            <li><div className="flex flex-wrap items-center gap-2"><Kbd>F8</Kbd><span className="font-medium">Toggle cursor control</span></div>
              <p className="mt-1 text-muted">Switches control off. To switch it on, F8 still asks for confirmation. {hk?.global_active ? 'Works in any window.' : 'Works while this tab is focused.'}</p></li>
            <li><div className="flex flex-wrap items-center gap-2"><Kbd>Esc</Kbd><span className="font-medium">Stop</span></div>
              <p className="mt-1 text-muted">Switches cursor control off. Also cancels a running calibration.</p></li>
            <li><div className="font-medium">Mouse into a screen corner</div>
              <p className="mt-1 text-muted">PyAutoGUI fail-safe. Always active; the cursor never reaches a corner by eye movement alone.</p></li>
            <li><div className="font-medium">Move the physical mouse</div>
              <p className="mt-1 text-muted">If you keep moving it by hand, control pauses automatically.</p></li>
            <li><div className="font-medium">Close or lose this dashboard</div>
              <p className="mt-1 text-muted">When the last dashboard disconnects, the agent switches control off.</p></li>
            <li><Button variant="outlineDanger" size="sm" icon={OctagonX} onClick={() => actions.emergencyStop()}>Emergency stop now</Button></li>
          </ul>
        </Panel>

        <Panel>
          <PanelHeader title="Keys that work in any window" icon={Keyboard} />
          <div className="space-y-2 p-5 text-sm">
            <StatusPill tone={hk?.global_active ? 'ok' : 'warn'}>{hk?.global_active ? 'Listener running' : 'Not available'}</StatusPill>
            {hk?.global_active ? (
              <p className="text-muted">
                F8 and Esc can only switch control <b>off</b> from outside the browser. {hk.presses > 0
                  ? `Last press detected: ${hk.last_key} at ${new Date(hk.last_at * 1000).toLocaleTimeString()}.`
                  : 'Press F8 once now to check that your system delivers the key. It will show up here.'}
              </p>
            ) : (
              <p className="text-muted">{hk?.reason || 'Unknown'} Until then, F8 and Esc only work while this tab is focused, so keep the physical-mouse corner stop in mind.</p>
            )}
          </div>
        </Panel>
      </div>
    </div>
  )
}
