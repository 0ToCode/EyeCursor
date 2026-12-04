import { useCallback, useEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import { CheckCircle2, Maximize, XCircle } from 'lucide-react'
import { useActions, useSlice } from '../../hooks/useAgent'
import Button from '../ui/Button'
import Kbd from '../ui/Kbd'

/**
 * Full-screen calibration.  The agent runs the sequence and timing (settle, then collect, for each target);
 * this component only draws the target the agent is currently on.  Full screen matters: the targets are
 * placed as fractions of the screen, so the mapping is only correct when this page covers the whole screen.
 */
export default function CalibrationOverlay({ open, onClose }) {
  const actions = useActions()
  const calibration = useSlice('calibration')
  const detection = useSlice('detection')
  const run = calibration?.run
  const [phase, setPhase] = useState('intro') // intro | running | result
  const [fs, setFs] = useState(true)
  const [busy, setBusy] = useState(false)
  const seenRunning = useRef(false)
  const phaseRef = useRef(phase)
  phaseRef.current = phase
  // `close` must keep a stable identity: the page re-renders ~15x per second and effects that depend on it
  // (the auto-close timer) would otherwise be reset forever.
  const actionsRef = useRef(actions)
  actionsRef.current = actions
  const onCloseRef = useRef(onClose)
  onCloseRef.current = onClose

  const leaveFullscreen = useCallback(() => {
    if (document.fullscreenElement) document.exitFullscreen?.().catch(() => {})
  }, [])

  const close = useCallback(() => {
    if (phaseRef.current === 'running') actionsRef.current.cancelCalibration()
    leaveFullscreen()
    onCloseRef.current()
  }, [leaveFullscreen])

  // enter full screen as soon as the overlay opens (this runs inside the click that opened it)
  useEffect(() => {
    if (!open) return undefined
    setPhase('intro'); setBusy(false); seenRunning.current = false
    const el = document.documentElement
    if (el.requestFullscreen) el.requestFullscreen().then(() => setFs(true)).catch(() => setFs(false))
    else setFs(false)
    const onFs = () => { if (!document.fullscreenElement) close() }
    document.addEventListener('fullscreenchange', onFs)
    return () => { document.removeEventListener('fullscreenchange', onFs); leaveFullscreen() }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [open])

  const begin = useCallback(async () => {
    if (phaseRef.current !== 'intro' || busy) return
    setBusy(true)
    seenRunning.current = false
    const res = await actions.startCalibration()
    setBusy(false)
    if (res.ok) setPhase('running')
  }, [actions, busy])

  // follow the agent's state
  useEffect(() => {
    if (phase !== 'running' || !run) return
    if (run.state === 'running') seenRunning.current = true
    else if (seenRunning.current) setPhase('result')
  }, [run, phase])

  // keyboard
  useEffect(() => {
    if (!open) return undefined
    const onKey = (e) => {
      if (e.key === 'Escape') { e.preventDefault(); close() }
      else if ((e.key === ' ' || e.key === 'Enter') && phaseRef.current === 'intro') { e.preventDefault(); begin() }
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open, close, begin])

  // success closes itself
  useEffect(() => {
    if (phase === 'result' && run?.state === 'complete') {
      const t = setTimeout(close, 2400)
      return () => clearTimeout(t)
    }
    return undefined
  }, [phase, run?.state, close])

  if (!open) return null
  const eyesOk = !!detection?.tracking
  const target = run?.state === 'running' && run.index != null ? run.targets[run.index] : null

  return createPortal(
    <div className="force-dark fixed inset-0 z-[100] select-none bg-black text-fg" style={{ cursor: phase === 'running' ? 'none' : 'default' }}
         role="dialog" aria-modal="true" aria-label="Eye calibration">
      {phase === 'intro' && (
        <div className="grid h-full place-items-center p-6 text-center">
          <div className="max-w-xl">
            <h2 className="text-4xl font-semibold tracking-tight">Eye calibration</h2>
            <p className="mt-4 text-lg text-muted">
              Sit about an arm's length from the screen and keep your head still. Look at each dot until it moves.
              Move your eyes, not your head.
            </p>
            {!fs && (
              <p className="mt-5 rounded-xl bg-amber/10 p-3 text-sm text-amber">
                Full screen was not allowed, so the dots are placed inside this window. Accuracy will be lower. Press F11 to go full screen, then start.
              </p>
            )}
            <div className="mt-8 flex flex-col items-center gap-3">
              <Button variant="primary" size="lg" icon={Maximize} loading={busy} onClick={begin}>Begin calibration</Button>
              <p className="text-sm text-faint">or press <Kbd>Space</Kbd>. Press <Kbd>Esc</Kbd> to cancel.</p>
            </div>
          </div>
        </div>
      )}

      {phase === 'running' && run && (
        <>
          {target && (
            <div className="absolute -translate-x-1/2 -translate-y-1/2" style={{ left: `${target[0] * 100}%`, top: `${target[1] * 100}%` }}>
              <svg width="120" height="120" viewBox="-60 -60 120 120" aria-hidden="true">
                {run.phase === 'settle' ? (
                  <>
                    <circle r={46 - 30 * run.phase_progress} fill="none" stroke="#55c8f5" strokeWidth="3" />
                    <circle r="11" fill="#fff" />
                  </>
                ) : (
                  <>
                    <circle r="30" fill="none" stroke="#1a1f2d" strokeWidth="5" />
                    <circle r="30" fill="none" stroke="#3fdc98" strokeWidth="5" strokeLinecap="round" transform="rotate(-90)"
                            strokeDasharray={`${2 * Math.PI * 30 * run.phase_progress} ${2 * Math.PI * 30}`} />
                    <circle r="11" fill="#3fdc98" />
                  </>
                )}
                <circle r="2" fill="#000" />
              </svg>
            </div>
          )}
          <div className="absolute inset-x-0 bottom-[5%] text-center">
            {!eyesOk && <p className="mb-2 text-base font-semibold text-pupil">Face the camera in even light. Your eyes are not detected.</p>}
            <p className="text-sm text-faint tnum">
              Point {Math.min((run.index ?? 0) + 1, run.total)} of {run.total}. {eyesOk ? 'Eyes detected.' : ''} Esc cancels.
            </p>
          </div>
        </>
      )}

      {phase === 'result' && run && (
        <div className="grid h-full place-items-center p-6 text-center">
          <div className="max-w-lg">
            {run.state === 'complete' ? <CheckCircle2 className="mx-auto size-14 text-eye" aria-hidden="true" /> : <XCircle className="mx-auto size-14 text-pupil" aria-hidden="true" />}
            <h2 className={`mt-4 text-3xl font-semibold ${run.state === 'complete' ? 'text-eye' : 'text-pupil'}`}>
              {run.state === 'complete' ? 'Calibration complete' : run.state === 'cancelled' ? 'Calibration cancelled' : 'Calibration failed'}
            </h2>
            <p className="mt-3 text-muted" role="status">{run.message}</p>
            {run.state !== 'complete' && (
              <div className="mt-8 flex justify-center gap-3">
                <Button variant="secondary" onClick={close}>Close</Button>
                {run.state === 'failed' && <Button variant="primary" onClick={() => { setPhase('intro') }}>Try again</Button>}
              </div>
            )}
          </div>
        </div>
      )}
    </div>,
    document.body,
  )
}
