import { useEffect, useState } from 'react'
import { Camera, Eye, Link2, MousePointerClick, Monitor, Mouse, RefreshCw, Trash2 } from 'lucide-react'
import Button from '../components/ui/Button'
import { Field, inputCls } from '../components/ui/Field'
import Panel, { PanelHeader } from '../components/ui/Panel'
import Segmented from '../components/ui/Segmented'
import Slider from '../components/ui/Slider'
import { EmptyState } from '../components/ui/States'
import Toggle from '../components/ui/Toggle'
import CursorTuning from '../components/features/CursorTuning'
import { useActions, useConnection, useSlice } from '../hooks/useAgent'
import { useConfirm } from '../hooks/useConfirm'
import { usePrefs } from '../hooks/usePrefs'
import { useToast } from '../hooks/useToast'
import { useUi } from '../hooks/useUi'

function CameraSection() {
  const { client, online } = useConnection()
  const settings = useSlice('settings')
  const camera = useSlice('camera')
  const actions = useActions()
  const toast = useToast()
  const [list, setList] = useState({ cameras: [], scanned_at: null })
  const [scanning, setScanning] = useState(false)
  const [custom, setCustom] = useState('')
  const running = !!camera?.running

  useEffect(() => { if (online) client.cameras().then(setList).catch(() => {}) }, [online, client])

  const src = settings.camera_source
  const known = list.cameras.some((c) => c.id === src)
  const isCustom = !/^\d+$/.test(src) || (!known && list.scanned_at)
  const options = [...list.cameras.map((c) => ({ value: c.id, label: c.label })),
    ...(!known && /^\d+$/.test(src) ? [{ value: src, label: `Camera ${src}` }] : []),
    ...(!/^\d+$/.test(src) ? [{ value: src, label: `File: ${src.split(/[\\/]/).pop()}` }] : []),
    { value: '__custom', label: 'Video or image file…' }]

  const scan = async () => {
    setScanning(true)
    const res = await actions.scanCameras()
    setScanning(false)
    if (res.ok) { setList(res.data); toast.info(res.data.cameras.length ? `Found ${res.data.cameras.length} camera(s).` : 'No cameras found. Check the connection and permissions.') }
  }

  return (
    <Panel>
      <PanelHeader title="Camera" icon={Camera} description="Which camera EyeCursor reads from." />
      <div className="space-y-5 p-5">
        <Field label="Camera" htmlFor="camera-source" hint={running ? 'Stop the camera to change the source.' : list.scanned_at ? undefined : 'Press Scan to look for connected cameras.'}>
          <div className="flex gap-2">
            <select id="camera-source" className={inputCls} disabled={running || !online}
                    value={isCustom && !options.some((o) => o.value === src) ? '__custom' : src}
                    onChange={(e) => e.target.value === '__custom' ? setCustom(src.match(/^\d+$/) ? '' : src) : actions.patchSettings({ camera_source: e.target.value })}>
              {options.map((o, i) => <option key={`${o.value}-${i}`} value={o.value}>{o.label}</option>)}
            </select>
            <Button variant="secondary" icon={RefreshCw} loading={scanning} disabled={running || !online} onClick={scan}>Scan</Button>
          </div>
        </Field>
        {(custom !== '' || !/^\d+$/.test(src)) && (
          <Field label="Video or image file path" htmlFor="camera-file" hint="A path on the computer that runs the agent. Useful for testing with a recorded video.">
            <div className="flex gap-2">
              <input id="camera-file" className={`${inputCls} font-mono`} value={custom || (!/^\d+$/.test(src) ? src : '')} disabled={running}
                     onChange={(e) => setCustom(e.target.value)} placeholder="/path/to/video.mp4" spellCheck="false" />
              <Button variant="secondary" disabled={running || !custom.trim()} onClick={() => actions.patchSettings({ camera_source: custom.trim() })}>Apply</Button>
            </div>
          </Field>
        )}
        <Toggle id="mirror" checked={settings.mirror} onChange={(v) => actions.patchSettings({ mirror: v })} disabled={!online}
          label="Mirror the camera image" description="Moving your eyes right moves the cursor right. Changing this requires a new calibration." />
      </div>
    </Panel>
  )
}

function ClickSection() {
  const { online } = useConnection()
  const settings = useSlice('settings')
  const actions = useActions()
  const confirm = useConfirm()

  const choose = async (mode) => {
    if (mode === settings.click_mode) return
    if (mode !== 'off') {
      const ok = await confirm({
        title: mode === 'dwell' ? 'Turn on dwell clicking?' : 'Turn on long-blink clicking?',
        confirmLabel: 'Turn on clicking',
        body: <p>These make <b>real left mouse clicks</b> while cursor control is on. Be careful when the cursor rests over buttons such as Close or Delete. There is a 1 second pause between clicks.</p>,
      })
      if (!ok) return
    }
    actions.patchSettings({ click_mode: mode })
  }

  return (
    <Panel>
      <PanelHeader title="Clicking" icon={MousePointerClick} description="Off by default. Your eyes move the cursor; this lets them click too." />
      <div className="space-y-5 p-5">
        <Segmented label="Click mode" value={settings.click_mode} disabled={!online} onChange={choose}
          options={[{ value: 'off', label: 'Off' }, { value: 'dwell', label: 'Dwell' }, { value: 'blink', label: 'Long blink' }]} />
        <p className="text-sm text-muted">
          {settings.click_mode === 'dwell' ? 'Hold your gaze still inside a small circle to click. Move away to click again.'
            : settings.click_mode === 'blink' ? 'Close both eyes on purpose for about half a second. Normal blinks are ignored.'
            : 'No clicks are made. Use your normal mouse or keyboard to click.'}
        </p>
        <Slider id="dwell" label="Dwell time" value={settings.dwell_time_s} min={0.5} max={3} step={0.1} disabled={!online || settings.click_mode !== 'dwell'}
          format={(v) => `${Number(v).toFixed(1)} s`} hintLow="Quick, easy to misclick" hintHigh="Slow, deliberate"
          description={settings.click_mode === 'dwell' ? undefined : 'Only used by dwell clicking.'}
          onCommit={(v) => actions.patchSettings({ dwell_time_s: v })} />
      </div>
    </Panel>
  )
}

export default function Settings() {
  const { online, conn, forget } = useConnection()
  const settings = useSlice('settings')
  const actions = useActions()
  const { prefs, update, reset } = usePrefs()
  const { openConnect } = useUi()
  const confirm = useConfirm()
  const toast = useToast()

  return (
    <div className="grid gap-6 lg:grid-cols-2">
      {!online || !settings ? (
        <Panel className="lg:col-span-2">
          <EmptyState icon={Mouse} title="Engine settings need the local agent">Connect the agent to change camera, clicking and cursor settings. Application preferences below work without it.</EmptyState>
        </Panel>
      ) : (
        <>
          <div className="space-y-6">
            <CameraSection />
            <Panel>
              <PanelHeader title="Display" icon={Eye} description="What the preview shows." />
              <div className="p-5">
                <Toggle id="overlay" checked={settings.show_overlay} onChange={(v) => actions.patchSettings({ show_overlay: v })}
                  label="Visual overlay" description="Draw the face box, eye boxes and pupil markers on the camera preview." />
              </div>
            </Panel>
          </div>
          <div className="space-y-6">
            <ClickSection />
            <Panel>
              <PanelHeader title="Cursor" icon={Mouse} description="Smoothing and steadiness." />
              <div className="p-5"><CursorTuning /></div>
            </Panel>
          </div>
        </>
      )}

      <Panel className="lg:col-span-2">
        <PanelHeader title="Application preferences" icon={Monitor} description="Stored in this browser only." />
        <div className="grid gap-6 p-5 md:grid-cols-2">
          <div className="space-y-5">
            <div>
              <p className="mb-2 text-sm font-medium">Theme</p>
              <Segmented label="Theme" value={prefs.theme} onChange={(v) => update({ theme: v })}
                options={[{ value: 'system', label: 'System' }, { value: 'dark', label: 'Dark' }, { value: 'light', label: 'Light' }]} />
            </div>
            <Toggle id="reduce-motion" checked={prefs.reduceMotion} onChange={(v) => update({ reduceMotion: v })}
              label="Reduce motion" description="Turn off animations. Your system setting is respected too." />
            <Toggle id="show-log" checked={prefs.showActivityLog} onChange={(v) => update({ showActivityLog: v })}
              label="Show activity on the dashboard" description="The latest agent events below the readiness steps." />
            <Button variant="secondary" size="sm" onClick={() => { reset(); toast.success('Preferences reset.') }}>Reset preferences</Button>
          </div>
          <div className="space-y-3 rounded-xl bg-sunken p-4">
            <p className="flex items-center gap-2 text-sm font-medium"><Link2 className="size-4 text-iris" aria-hidden="true" />Agent connection</p>
            <p className="break-all font-mono text-[13px] text-muted">{conn.url}</p>
            <p className="text-sm text-muted">{conn.token ? 'A pairing token is stored in this browser.' : 'No token stored.'}</p>
            <div className="flex flex-wrap gap-2">
              <Button size="sm" variant="secondary" onClick={openConnect}>Change connection</Button>
              {conn.token && (
                <Button size="sm" variant="outlineDanger" icon={Trash2} onClick={async () => {
                  if (await confirm({ title: 'Forget this agent?', tone: 'danger', confirmLabel: 'Forget agent', body: <p>The token is removed from this browser. You will need to paste it again to reconnect.</p> })) forget()
                }}>Forget agent</Button>
              )}
            </div>
          </div>
        </div>
      </Panel>
    </div>
  )
}
