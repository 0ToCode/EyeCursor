/** Nine-point preview of the calibration: a miniature screen with the targets. */
export default function CalibrationGrid({ run }) {
  const n = run?.total || 9
  const targets = run?.targets?.length ? run.targets : defaultTargets()
  const running = run?.state === 'running'
  const index = run?.index
  const completed = run?.state === 'complete'
  return (
    <figure className="m-0">
      <div className="relative aspect-[16/10] w-full overflow-hidden rounded-xl border border-line-strong bg-sunken"
           role="img" aria-label={`Calibration targets: ${(run?.done || []).filter(Boolean).length} of ${n} recorded`}>
        {targets.map(([fx, fy], i) => {
          const done = completed || run?.done?.[i]
          const current = running && index === i
          return (
            <span key={i} className="absolute -translate-x-1/2 -translate-y-1/2" style={{ left: `${fx * 100}%`, top: `${fy * 100}%` }}>
              <span className={`block rounded-full transition-all duration-300 ${
                current ? 'size-4 bg-iris ring-4 ring-iris/30' : done ? 'size-3 bg-eye' : 'size-3 border-2 border-line-strong bg-raised'}`} />
            </span>
          )
        })}
      </div>
      <figcaption className="mt-2 text-xs text-faint">The targets cover your whole screen, 8% in from the edges.</figcaption>
    </figure>
  )
}

function defaultTargets() {
  const s = [0.08, 0.5, 0.92]
  return s.flatMap((fy) => s.map((fx) => [fx, fy]))
}
