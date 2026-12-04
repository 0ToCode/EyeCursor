import Slider from '../ui/Slider'
import { useActions, useConnection, useSlice } from '../../hooks/useAgent'

/** Smoothing and steadiness: the two settings that decide how calm the cursor feels. Shared by two pages. */
export default function CursorTuning() {
  const { online } = useConnection()
  const settings = useSlice('settings')
  const actions = useActions()
  if (!settings) return null
  return (
    <div className="space-y-6">
      <Slider id="smoothing" label="Smoothing" value={settings.smoothing_alpha} min={0.05} max={1} step={0.01} disabled={!online}
        format={(v) => Number(v).toFixed(2)} hintLow="Steadier, slower" hintHigh="Faster, shakier"
        description="Low values calm the cursor but make it lag behind your eyes. Default 0.20."
        onCommit={(v) => actions.patchSettings({ smoothing_alpha: v })} />
      <Slider id="steadiness" label="Cursor steadiness" value={settings.deadzone_px} min={0} max={60} step={1} disabled={!online}
        format={(v) => `${v} px`} hintLow="Follows every movement" hintHigh="Ignores small movements"
        description="The cursor ignores changes smaller than this. Raise it if the cursor still shakes. Default 15 px."
        onCommit={(v) => actions.patchSettings({ deadzone_px: v })} />
    </div>
  )
}
