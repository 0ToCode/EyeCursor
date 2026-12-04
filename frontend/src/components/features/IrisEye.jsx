import { useId } from 'react'
import { clamp } from '../../services/format'

/**
 * The live eye.  It only moves when the agent really reports a gaze:
 *   state "off"       camera stopped            -> lid closed, dim
 *   state "searching" camera on, no usable eyes -> open, pupil centred and dim
 *   state "tracking"  eyes tracked              -> pupil follows the gaze
 * `point` is a normalised position 0..1 (calibrated screen position, or the raw pupil ratio before calibration).
 */
export default function IrisEye({ state = 'off', point = null, className = '' }) {
  const clip = useId()
  const open = state !== 'off'
  const live = state === 'tracking' && point
  const px = live ? (clamp(point[0], 0, 1) - 0.5) * 2 * 66 : 0
  const py = live ? (clamp(point[1], 0, 1) - 0.5) * 2 * 20 : 0

  return (
    <svg viewBox="0 0 320 180" className={className} role="img"
         aria-label={state === 'tracking' ? 'Live eye: tracking your gaze' : state === 'searching' ? 'Live eye: looking for your eyes' : 'Live eye: camera off'}>
      <defs>
        <clipPath id={clip}><path d="M10 90Q160 -22 310 90Q160 202 10 90Z" /></clipPath>
        <radialGradient id={`${clip}-iris`} cx="50%" cy="45%" r="60%">
          <stop offset="0%" stopColor="#b6c0ff" /><stop offset="55%" stopColor="#8d9bff" /><stop offset="100%" stopColor="#4f5fd6" />
        </radialGradient>
      </defs>
      <g className="eye-lid" data-open={open}>
        <path d="M10 90Q160 -22 310 90Q160 202 10 90Z" fill="#0a0c12" />
        <g clipPath={`url(#${clip})`}>
          <rect x="0" y="0" width="320" height="180" fill="#171c2a" />
          <g className="eye-iris" style={{ transform: `translate(${px}px, ${py}px)`, opacity: live ? 1 : 0.45 }}>
            <circle cx="160" cy="90" r="54" fill={`url(#${clip}-iris)`} />
            {[...Array(18)].map((_, i) => (
              <line key={i} x1="160" y1="90" x2={160 + 54 * Math.cos((i * Math.PI) / 9)} y2={90 + 54 * Math.sin((i * Math.PI) / 9)}
                    stroke="#0d1017" strokeOpacity="0.16" strokeWidth="1" />
            ))}
            <circle cx="160" cy="90" r="22" fill={live ? '#ff6178' : '#0d1017'} />
            <circle cx="160" cy="90" r="9" fill="#0a0c12" />
            <circle cx="147" cy="76" r="6" fill="#fff" fillOpacity="0.85" />
          </g>
        </g>
        <path d="M10 90Q160 -22 310 90Q160 202 10 90Z" fill="none" stroke="#8d9bff" strokeOpacity={live ? 0.9 : 0.4} strokeWidth="3" strokeLinejoin="round" />
      </g>
    </svg>
  )
}
