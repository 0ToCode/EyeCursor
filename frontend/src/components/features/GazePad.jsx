import { clamp } from '../../services/format'

/** Where the user looks.  Calibrated: position on the screen.  Uncalibrated: raw pupil ratio inside the eye box. */
export default function GazePad({ screen, raw, calibrated }) {
  const p = calibrated ? screen : raw
  return (
    <figure className="m-0">
      <div className="relative aspect-[16/10] w-full overflow-hidden rounded-xl border border-line-strong bg-sunken"
           role="img" aria-label={p ? `Gaze at ${Math.round(p[0] * 100)} percent across, ${Math.round(p[1] * 100)} percent down` : 'No gaze data'}>
        <div className="absolute inset-0 opacity-60"
             style={{ backgroundImage: 'linear-gradient(var(--color-line) 1px, transparent 1px), linear-gradient(90deg, var(--color-line) 1px, transparent 1px)', backgroundSize: '33.33% 33.33%' }} />
        {p && (
          <>
            <span className="absolute top-0 h-full w-px bg-iris/25" style={{ left: `${clamp(p[0], 0, 1) * 100}%` }} />
            <span className="absolute left-0 h-px w-full bg-iris/25" style={{ top: `${clamp(p[1], 0, 1) * 100}%` }} />
            <span className="absolute size-4 -translate-x-1/2 -translate-y-1/2 rounded-full bg-pupil ring-4 ring-pupil/25 transition-[left,top] duration-100 ease-linear"
                  style={{ left: `${clamp(p[0], 0, 1) * 100}%`, top: `${clamp(p[1], 0, 1) * 100}%` }} />
          </>
        )}
        {!p && <span className="absolute inset-0 grid place-items-center text-sm text-faint">No gaze data</span>}
      </div>
      <figcaption className="mt-2 text-xs text-faint">
        {calibrated ? 'Position on your screen (calibrated)' : 'Raw pupil position in the eye. Calibrate to see screen position.'}
      </figcaption>
    </figure>
  )
}
