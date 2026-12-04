/** Small, dependency-free formatting helpers. */

export function fmtDuration(totalSeconds) {
  if (totalSeconds == null || Number.isNaN(totalSeconds)) return '–'
  const s = Math.max(0, Math.round(totalSeconds))
  const h = Math.floor(s / 3600)
  const m = Math.floor((s % 3600) / 60)
  const sec = s % 60
  if (h > 0) return `${h}h ${String(m).padStart(2, '0')}m`
  if (m > 0) return `${m}m ${String(sec).padStart(2, '0')}s`
  return `${sec}s`
}

export function fmtPercent(ratio, digits = 0) {
  if (ratio == null || Number.isNaN(ratio)) return '–'
  return `${(ratio * 100).toFixed(digits)}%`
}

export function fmtDateTime(iso) {
  if (!iso) return '–'
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return '–'
  return d.toLocaleString(undefined, { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })
}

export function fmtClock(sec) {
  const m = Math.floor(sec / 60)
  const s = Math.floor(sec % 60)
  return `${m}:${String(s).padStart(2, '0')}`
}

export function greeting(date = new Date()) {
  const h = date.getHours()
  if (h < 5) return 'Working late'
  if (h < 12) return 'Good morning'
  if (h < 18) return 'Good afternoon'
  return 'Good evening'
}

export function clamp(v, lo, hi) {
  return Math.min(hi, Math.max(lo, v))
}

export const DIRECTION_LABEL = {
  center: 'Center',
  left: 'Left',
  right: 'Right',
  up: 'Up',
  down: 'Down',
  'up-left': 'Up left',
  'up-right': 'Up right',
  'down-left': 'Down left',
  'down-right': 'Down right',
}

/**
 * Normalised 0..1 position for the live eye / gaze pad.
 * Calibrated: where the user looks on the screen.  Not calibrated: the raw pupil ratio, stretched around the
 * centre because raw ratios only span roughly 0.3 - 0.7.
 */
export function gazePoint(detection, calibrated) {
  if (!detection) return null
  if (calibrated && detection.gaze_screen) return detection.gaze_screen
  if (!detection.gaze) return null
  return [clamp(0.5 + (detection.gaze[0] - 0.5) * 1.8, 0, 1), clamp(0.5 + (detection.gaze[1] - 0.5) * 1.8, 0, 1)]
}
