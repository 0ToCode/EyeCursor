import { useState } from 'react'
import { Link } from 'react-router-dom'
import { CheckCircle2, ListChecks, Play, RotateCcw, Target, X } from 'lucide-react'
import Button from '../components/ui/Button'
import Panel, { PanelHeader } from '../components/ui/Panel'
import StatusPill from '../components/ui/StatusPill'
import { EmptyState, ErrorState } from '../components/ui/States'
import CalibrationGrid from '../components/features/CalibrationGrid'
import CalibrationOverlay from '../components/features/CalibrationOverlay'
import { useActions, useConnection, useSlice } from '../hooks/useAgent'
import { useConfirm } from '../hooks/useConfirm'
import { fmtDateTime } from '../services/format'

const TIPS = [
  'Sit 50 to 70 cm from the screen with the camera at eye level.',
  'Light your face evenly. Avoid a bright window behind you.',
  'Keep your head still. Move your eyes, not your head.',
  'Look at the centre of each dot until it moves on.',
]

export default function Calibration() {
  const { online } = useConnection()
  const calibration = useSlice('calibration')
  const camera = useSlice('camera')
  const control = useSlice('control')
  const detection = useSlice('detection')
  const actions = useActions()
  const confirm = useConfirm()
  const [open, setOpen] = useState(false)

  const run = calibration?.run
  const camOn = !!camera?.running
  const running = run?.state === 'running'
  const failed = run?.state === 'failed' || run?.state === 'cancelled'
  const pct = Math.round((run?.overall_progress ?? 0) * 100)

  const start = async () => {
    if (control?.enabled) {
      const ok = await confirm({ title: 'Switch cursor control off?', body: <p>Calibrating takes over your eyes for about 20 seconds, so cursor control is switched off first.</p>, confirmLabel: 'Switch off and calibrate' })
      if (!ok) return
    }
    setOpen(true)
  }

  if (!online) {
    return <Panel><EmptyState icon={Target} title="Calibration needs the local agent">Connect the agent using the banner above, then start the camera.</EmptyState></Panel>
  }

  const status = running ? { tone: 'info', text: `Calibrating, point ${Math.min((run.index ?? 0) + 1, run.total)} of ${run.total}` }
    : run?.state === 'complete' ? { tone: 'ok', text: 'Calibration complete' }
    : failed ? { tone: 'bad', text: run.state === 'cancelled' ? 'Cancelled' : 'Failed' }
    : calibration?.calibrated ? { tone: 'ok', text: 'Calibrated' }
    : { tone: 'warn', text: 'Not calibrated' }

  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <div className="space-y-6">
        <Panel>
          <PanelHeader title="Calibrate your eyes" icon={Target}
            description="EyeCursor learns how your pupil moves when you look at the corners of the screen. You look at nine dots, one after another." />
          <div className="space-y-5 p-5">
            <ul className="space-y-2.5 text-sm">
              {TIPS.map((t) => <li key={t} className="flex gap-2.5 text-muted"><ListChecks className="mt-0.5 size-4 shrink-0 text-iris" aria-hidden="true" />{t}</li>)}
            </ul>
            {!camOn && (
              <ErrorState title="Start the camera first" action={<Button size="sm" variant="primary" onClick={() => actions.startCamera()}>Start camera</Button>}>
                Calibration needs to see your eyes.
              </ErrorState>
            )}
            {camOn && !detection?.tracking && !running && <p className="rounded-lg bg-amber/10 px-3 py-2 text-sm text-amber">Your eyes are not detected right now. Face the camera, or calibration will fail.</p>}
            <div className="flex flex-wrap gap-2.5">
              {running
                ? <Button variant="danger" icon={X} onClick={() => actions.cancelCalibration()}>Cancel calibration</Button>
                : <Button variant="primary" size="lg" icon={failed || calibration?.calibrated ? RotateCcw : Play} disabled={!camOn} onClick={start}>
                    {failed ? 'Retry calibration' : calibration?.calibrated ? 'Recalibrate' : 'Start calibration'}
                  </Button>}
            </div>
            <p className="text-sm text-faint">The screen goes full screen so the dots land at the real screen positions. It takes about 20 seconds. Press Esc to cancel.</p>
          </div>
        </Panel>

        {run?.state === 'complete' && (
          <div role="status" className="flex gap-4 rounded-xl border border-eye/30 bg-eye/[0.07] p-4">
            <CheckCircle2 className="mt-0.5 size-5 shrink-0 text-eye" aria-hidden="true" />
            <div><p className="font-semibold">Calibration complete</p><p className="mt-1 text-sm text-muted">{run.message}</p>
              <p className="mt-2 text-sm text-muted">Next, <Link to="/control" className="text-iris underline">turn on cursor control</Link>.</p></div>
          </div>
        )}
        {failed && run.message && (
          <ErrorState title={run.state === 'cancelled' ? 'Calibration was cancelled' : 'Calibration did not work'}
            action={<Button size="sm" variant="secondary" icon={RotateCcw} disabled={!camOn} onClick={start}>Retry calibration</Button>}>
            <p>{run.message}</p>
          </ErrorState>
        )}
      </div>

      <Panel>
        <PanelHeader title="Nine-point grid" description="Your progress across the screen."
          action={<StatusPill tone={status.tone}>{status.text}</StatusPill>} />
        <div className="space-y-5 p-5">
          <CalibrationGrid run={run} />
          <div>
            <div className="mb-1.5 flex justify-between text-sm"><span className="text-muted">Progress</span><span className="tnum font-medium">{running ? pct : run?.state === 'complete' ? 100 : 0}%</span></div>
            <div className="h-2 overflow-hidden rounded-full bg-raised" role="progressbar" aria-valuemin={0} aria-valuemax={100} aria-valuenow={running ? pct : 0} aria-label="Calibration progress">
              <div className="h-full rounded-full bg-iris transition-[width] duration-200" style={{ width: `${running ? pct : run?.state === 'complete' ? 100 : 0}%` }} />
            </div>
          </div>
          <dl className="grid grid-cols-2 gap-x-4 gap-y-3 rounded-xl bg-sunken p-4 text-sm">
            <div><dt className="text-faint">Saved calibration</dt><dd className="font-medium">{calibration?.created ? fmtDateTime(calibration.created.replace(' ', 'T')) : 'None'}</dd></div>
            <div><dt className="text-faint">Fit error</dt><dd className="tnum font-medium">{calibration?.fit_error != null ? `${(calibration.fit_error * 100).toFixed(1)}% of screen` : '–'}</dd></div>
            <div><dt className="text-faint">Targets</dt><dd className="tnum font-medium">{calibration?.points ?? '–'}</dd></div>
            <div><dt className="text-faint">Valid for this setup</dt><dd className="font-medium">{calibration?.calibrated ? 'Yes' : calibration?.created ? 'No, mirror changed' : 'No'}</dd></div>
          </dl>
        </div>
      </Panel>
      <CalibrationOverlay open={open} onClose={() => setOpen(false)} />
    </div>
  )
}
