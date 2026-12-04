import { useEffect, useRef, useState } from 'react'

/** Range input that keeps local state while dragging and reports the value (debounced) via onCommit. */
export default function Slider({ id, label, description, value, min, max, step, onCommit, format = (v) => v, disabled = false,
                                 hintLow, hintHigh, delay = 250 }) {
  const [local, setLocal] = useState(value)
  const timer = useRef(null)
  const dragging = useRef(false)

  useEffect(() => { if (!dragging.current) setLocal(value) }, [value])
  useEffect(() => () => clearTimeout(timer.current), [])

  const change = (e) => {
    const v = Number(e.target.value)
    dragging.current = true
    setLocal(v)
    clearTimeout(timer.current)
    timer.current = setTimeout(() => { dragging.current = false; onCommit(v) }, delay)
  }
  const fill = ((local - min) / (max - min)) * 100

  return (
    <div>
      <div className="flex items-baseline justify-between gap-4">
        <label htmlFor={id} className="text-sm font-medium">{label}</label>
        <span className="tnum rounded-md bg-raised px-2 py-0.5 text-sm font-medium">{format(local)}</span>
      </div>
      {description && <p className="mt-0.5 text-sm text-muted">{description}</p>}
      <input id={id} type="range" className="range mt-2" min={min} max={max} step={step} value={local} disabled={disabled}
             onChange={change} style={{ '--fill': `${fill}%` }} />
      {(hintLow || hintHigh) && (
        <div className="mt-0.5 flex justify-between text-xs text-faint"><span>{hintLow}</span><span>{hintHigh}</span></div>
      )}
    </div>
  )
}
