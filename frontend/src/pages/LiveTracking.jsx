import { Camera, CameraOff, Eye, ScanFace } from 'lucide-react'
import { Link } from 'react-router-dom'
import Button from '../components/ui/Button'
import Panel, { PanelHeader } from '../components/ui/Panel'
import StatusPill from '../components/ui/StatusPill'
import { EmptyState, ErrorState } from '../components/ui/States'
import GazePad from '../components/features/GazePad'
import IrisEye from '../components/features/IrisEye'
import PreviewImage from '../components/features/PreviewImage'
import { useActions, useConnection, useSlice } from '../hooks/useAgent'
import { DIRECTION_LABEL, clamp } from '../services/format'

function EyeCard({ label, eye, camOn, mirrored }) {
  const state = !camOn ? 'off' : eye?.pupil ? 'tracking' : 'searching'
  const point = eye?.ratio ? [clamp(0.5 + (eye.ratio[0] - 0.5) * 1.8, 0, 1), clamp(0.5 + (eye.ratio[1] - 0.5) * 1.8, 0, 1)] : null
  return (
    <div className="rounded-xl border border-line bg-sunken p-3">
      <p className="text-sm font-medium">{label}</p>
      <StatusPill className="mt-1.5" tone={!camOn ? 'idle' : eye?.pupil ? 'ok' : eye ? 'warn' : 'bad'}>
        {!camOn ? 'Off' : eye?.pupil ? 'Pupil found' : eye ? 'Eye found' : 'Not found'}
      </StatusPill>
      <IrisEye state={state} point={point} className="mx-auto mt-2 w-full max-w-[9.5rem]" />
      <p className="tnum mt-1 text-center text-xs text-faint">
        {eye?.ratio ? `pupil ${eye.ratio[0].toFixed(2)}, ${eye.ratio[1].toFixed(2)}` : 'no pupil data'}
      </p>
    </div>
  )
}

function cameraTips(message = '') {
  const tips = []
  if (/could not open camera|connected/i.test(message)) {
    tips.push('Check the webcam is plugged in and not used by another app (Zoom, Teams, a browser tab).')
    tips.push('Windows: Settings, Privacy and security, Camera, allow desktop apps. macOS: System Settings, Privacy and Security, Camera, allow Terminal or your Python app. Linux: your user must be in the "video" group.')
    tips.push('Several cameras? Pick another one in Settings, then scan again.')
  } else if (/unknown video source/i.test(message)) {
    tips.push('The camera source is not a camera number or an existing video file. Fix it in Settings.')
  } else if (/stopped delivering/i.test(message)) {
    tips.push('The camera was disconnected or taken over by another app. Reconnect it and start again.')
  } else {
    tips.push('Look at the activity log for details, or check the agent terminal.')
  }
  return tips
}

export default function LiveTracking() {
  const { online } = useConnection()
  const camera = useSlice('camera')
  const detection = useSlice('detection')
  const calibration = useSlice('calibration')
  const settings = useSlice('settings')
  const actions = useActions()
  const camOn = !!camera?.running

  if (!online) {
    return <Panel><EmptyState icon={Camera} title="Live tracking needs the local agent">The camera and the eye tracking run in the agent on your computer. Connect it using the banner above.</EmptyState></Panel>
  }

  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_21rem]">
      <div className="space-y-6">
        <Panel>
          <PanelHeader title="Camera preview" description="Overlay: face in blue, eyes in green, pupils as red crosses."
            action={camOn
              ? <Button variant="danger" size="sm" icon={CameraOff} onClick={() => actions.stopCamera()}>Stop camera</Button>
              : <Button variant="primary" size="sm" icon={Camera} onClick={() => actions.startCamera()}>Start camera</Button>} />
          <div className="space-y-4 p-5">
            {camera?.error && !camOn && (
              <ErrorState title="The camera could not be used" action={<Button size="sm" variant="secondary" onClick={() => actions.startCamera()}>Try again</Button>}>
                <p className="text-fg">{camera.error}</p>
                <ul className="list-disc space-y-1 pl-5">{cameraTips(camera.error).map((t) => <li key={t}>{t}</li>)}</ul>
                <p>Camera permission is granted to the agent by your operating system, not by this browser.</p>
              </ErrorState>
            )}
            <PreviewImage running={camOn} />
            {!settings?.show_overlay && camOn && (
              <p className="text-sm text-muted">The detection overlay is off, so the preview shows the raw camera image. Turn it on in <Link to="/settings" className="text-iris underline">Settings</Link>.</p>
            )}
            {!camOn && !camera?.error && <p className="text-sm text-muted">Start the camera to see your face and eyes. Frames stay on this computer; the dashboard only receives the preview.</p>}
          </div>
        </Panel>
      </div>

      <div className="space-y-6">
        <Panel>
          <PanelHeader title="Detection" icon={ScanFace} />
          <dl className="space-y-3 p-5 text-sm">
            <div className="flex items-center justify-between"><dt className="text-muted">Camera connection</dt>
              <dd><StatusPill tone={camOn ? 'ok' : camera?.error ? 'bad' : 'idle'}>{camOn ? 'Connected' : camera?.error ? 'Error' : 'Stopped'}</StatusPill></dd></div>
            <div className="flex items-center justify-between"><dt className="text-muted">Face</dt>
              <dd><StatusPill tone={!camOn ? 'idle' : detection?.face ? 'ok' : 'warn'}>{!camOn ? 'Off' : detection?.face ? 'Detected' : 'Not found'}</StatusPill></dd></div>
            <div className="flex items-center justify-between"><dt className="text-muted">Frame rate</dt><dd className="tnum font-medium">{camOn ? `${camera.fps.toFixed(0)} frames/s` : '–'}</dd></div>
            <div className="flex items-center justify-between gap-4"><dt className="shrink-0 text-muted">Source</dt><dd className="min-w-0 truncate font-medium" title={camera?.source}>{camera?.source}</dd></div>
          </dl>
          <div className="grid grid-cols-2 gap-3 px-5 pb-5">
            <EyeCard label="Left eye" eye={detection?.eye?.left} camOn={camOn} />
            <EyeCard label="Right eye" eye={detection?.eye?.right} camOn={camOn} />
          </div>
        </Panel>

        <Panel>
          <PanelHeader title="Gaze" icon={Eye}
            action={<StatusPill tone={detection?.direction ? 'info' : 'idle'}>{detection?.direction ? DIRECTION_LABEL[detection.direction] : calibration?.calibrated ? 'No gaze' : 'Needs calibration'}</StatusPill>} />
          <div className="space-y-3 p-5">
            <GazePad screen={detection?.gaze_screen} raw={detection?.gaze} calibrated={calibration?.calibrated} />
            <p className="tnum text-sm text-muted">
              Gaze ratio {detection?.gaze ? `${detection.gaze[0].toFixed(3)}, ${detection.gaze[1].toFixed(3)}` : '–'}
            </p>
            {!calibration?.calibrated && <p className="text-sm text-muted">Direction is shown after you <Link to="/calibration" className="text-iris underline">calibrate</Link>.</p>}
          </div>
        </Panel>
      </div>
    </div>
  )
}
