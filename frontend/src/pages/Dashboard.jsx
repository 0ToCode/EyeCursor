import { Link } from 'react-router-dom'
import { CameraOff, Clock, Crosshair, MousePointerClick, ScanEye, Target } from 'lucide-react'
import Button from '../components/ui/Button'
import Panel, { PanelHeader } from '../components/ui/Panel'
import { Skeleton } from '../components/ui/States'
import StatusPill from '../components/ui/StatusPill'
import IrisEye from '../components/features/IrisEye'
import ReadinessPipeline from '../components/features/ReadinessPipeline'
import ActivityLog from '../components/features/ActivityLog'
import { LogoMark } from '../components/features/Logo'
import { useActions, useConnection, useSlice } from '../hooks/useAgent'
import { useAnalytics } from '../hooks/useAnalytics'
import { usePrefs } from '../hooks/usePrefs'
import { useReadiness } from '../hooks/useReadiness'
import { DIRECTION_LABEL, fmtDuration, gazePoint, greeting } from '../services/format'

const CLICK_LABEL = { off: 'Off', dwell: 'Dwell', blink: 'Long blink' }

function StatCard({ icon: Icon, label, value, sub, tone = 'text-iris', loading }) {
  return (
    <div className="surface surface-hover rounded-panel border border-line p-4">
      <div className="flex items-center gap-2.5 text-sm text-muted">
        <span className="grid size-7 place-items-center rounded-lg bg-raised"><Icon className={`size-4 ${tone}`} aria-hidden="true" /></span>{label}
      </div>
      {loading ? <Skeleton className="mt-2 h-8 w-24" /> : <p className="tnum mt-1.5 text-2xl font-semibold leading-tight">{value}</p>}
      <p className="mt-0.5 min-h-5 text-sm text-faint">{sub}</p>
    </div>
  )
}

export default function Dashboard() {
  const { online, phase } = useConnection()
  const detection = useSlice('detection')
  const calibration = useSlice('calibration')
  const control = useSlice('control')
  const session = useSlice('session')
  const clicks = useSlice('clicks')
  const camera = useSlice('camera')
  const actions = useActions()
  const { prefs } = usePrefs()
  const ready = useReadiness()
  const { data: analytics } = useAnalytics({ pollMs: 15000 })

  const eyeState = !ready.camOn ? 'off' : ready.tracking ? 'tracking' : 'searching'
  const point = gazePoint(detection, calibration?.calibrated)
  const loading = phase === 'connecting'
  const totalTime = analytics?.summary?.total_duration_s

  return (
    <div className="space-y-6">
      {/* hero: the live eye is the one memorable element */}
      <Panel className="relative overflow-hidden">
        <div className="pointer-events-none absolute -right-24 -top-24 size-96 rounded-full opacity-70 blur-3xl" style={{ background: 'radial-gradient(closest-side, var(--glow), transparent)' }} aria-hidden="true" />
        <div className="relative grid items-center gap-6 p-6 sm:p-8 lg:grid-cols-[1fr_21rem]">
          <div>
            <p className="flex items-center gap-2 text-sm text-muted"><LogoMark className="size-6" />{greeting()}. Welcome to EyeCursor.</p>
            <h2 className="mt-4 text-3xl font-semibold leading-tight sm:text-4xl">{ready.headline}</h2>
            <p className="mt-3 max-w-xl text-muted">{ready.sub}</p>
            <div className="mt-6 flex flex-wrap gap-2.5">
              {ready.next && <Button size="lg" variant={ready.next.variant} onClick={ready.next.onClick}>{ready.next.label}</Button>}
              {online && (
                <>
                  {ready.camOn && (
                    <Button size="lg" variant="secondary" icon={CameraOff} onClick={() => actions.stopCamera()}>Stop camera</Button>
                  )}
                  <Link to="/live" className="inline-flex h-12 items-center gap-2.5 rounded-control border border-line-strong bg-raised px-6 text-[15px] hover:bg-hover">
                    <ScanEye className="size-4" aria-hidden="true" />Live view
                  </Link>
                </>
              )}
            </div>
          </div>
          <div className="mx-auto w-full max-w-xs">
            <IrisEye state={eyeState} point={point} className="w-full" />
            <p className="mt-1 text-center text-sm text-muted" aria-live="polite">
              {eyeState === 'tracking'
                ? (detection?.direction ? `Looking ${DIRECTION_LABEL[detection.direction].toLowerCase()}` : 'Tracking, calibrate for direction')
                : eyeState === 'searching' ? 'Searching for your eyes' : online ? 'Camera off' : 'No signal from the agent'}
            </p>
          </div>
        </div>
      </Panel>

      {/* statistics */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard icon={Clock} label="Session time" loading={loading}
          value={session ? fmtDuration(session.duration_s) : '–'}
          sub={session ? (totalTime != null ? `All time ${fmtDuration(totalTime)}` : 'Since the camera started') : 'No session running'} />
        <StatCard icon={MousePointerClick} label="Clicks" tone="text-eye" loading={loading}
          value={online ? clicks?.session ?? 0 : '–'} sub={online ? `${clicks?.total ?? 0} in total` : ''} />
        <StatCard icon={Crosshair} label="Click mode" tone="text-amber" loading={loading}
          value={control ? CLICK_LABEL[control.click_mode] : '–'}
          sub={control?.click_mode === 'dwell' ? `${control.dwell_progress > 0 ? `${Math.round(control.dwell_progress * 100)}% to click` : 'Hold your gaze still'}` : control?.click_mode === 'blink' ? 'Close both eyes about 0.5 s' : online ? 'Clicking is disabled' : ''} />
        <StatCard icon={ScanEye} label="Eye tracking" tone="text-face" loading={loading}
          value={!online ? '–' : ready.tracking ? 'Active' : ready.camOn ? 'Searching' : 'Idle'}
          sub={camera?.running ? `${camera.fps.toFixed(0)} frames/s` : ''} />
      </div>

      <div className="grid gap-6 lg:grid-cols-5">
        <Panel className="lg:col-span-2">
          <PanelHeader title="Readiness" description="What is standing between you and cursor control."
            action={<StatusPill tone={ready.controlOn ? 'warn' : ready.calibrated && ready.tracking ? 'ok' : 'idle'}>{ready.controlOn ? 'Control on' : ready.calibrated && ready.tracking ? 'Ready' : 'Setting up'}</StatusPill>} />
          <div className="p-5">
            <div className="mb-5" role="progressbar" aria-label="Setup progress" aria-valuemin={0} aria-valuemax={ready.steps.length} aria-valuenow={ready.steps.filter((s) => s.state === 'done').length}>
              <div className="h-1.5 overflow-hidden rounded-full bg-raised">
                <div className="h-full rounded-full bg-eye transition-[width] duration-700 ease-out" style={{ width: `${(ready.steps.filter((s) => s.state === 'done').length / ready.steps.length) * 100}%` }} />
              </div>
              <p className="mt-1.5 text-xs text-faint tnum">{ready.steps.filter((s) => s.state === 'done').length} of {ready.steps.length} steps ready</p>
            </div>
            <ReadinessPipeline steps={ready.steps} />
          </div>
        </Panel>
        <div className="space-y-6 lg:col-span-3">
          <Panel>
            <PanelHeader title="Calibration" description={calibration?.info || 'Waiting for the agent'}
              action={<Link to="/calibration" className="inline-flex h-8 items-center gap-1.5 rounded-control border border-line-strong bg-raised px-3 text-[13px] hover:bg-hover"><Target className="size-4" aria-hidden="true" />{calibration?.calibrated ? 'Recalibrate' : 'Calibrate'}</Link>} />
            <div className="px-5 pb-5 pt-3 text-sm text-muted">
              {calibration?.calibrated
                ? `${calibration.points} targets recorded, fit error ${(calibration.fit_error * 100).toFixed(1)}% of the screen.`
                : 'Cursor control stays locked until a calibration exists for the current mirror setting.'}
            </div>
          </Panel>
          {prefs.showActivityLog && (
            <Panel>
              <PanelHeader title="Activity" description="Latest events from the agent." />
              <div className="p-5"><ActivityLog limit={30} height="h-44" /></div>
            </Panel>
          )}
        </div>
      </div>
    </div>
  )
}
