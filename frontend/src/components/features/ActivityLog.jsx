import { useEffect, useRef } from 'react'
import { ScrollText } from 'lucide-react'
import { useLogs } from '../../hooks/useAgent'
import { EmptyState } from '../ui/States'

export default function ActivityLog({ limit = 50, height = 'h-56' }) {
  const logs = useLogs()
  const box = useRef(null)
  useEffect(() => { if (box.current) box.current.scrollTop = box.current.scrollHeight }, [logs])
  const shown = logs.slice(-limit)
  return (
    <div ref={box} className={`${height} overflow-y-auto rounded-xl bg-sunken p-3`} role="log" aria-label="Agent activity log">
      {shown.length === 0 ? (
        <EmptyState icon={ScrollText} title="No activity yet" className="py-6">Camera, calibration and click events from the agent appear here.</EmptyState>
      ) : (
        <ul className="space-y-1 font-mono text-[12.5px] leading-relaxed">
          {shown.map((l) => (
            <li key={l.id} className="flex gap-3">
              <time className="shrink-0 text-faint tnum">{l.time}</time>
              <span className={/EMERGENCY|error|failed|cannot|stopped delivering/i.test(l.message) ? 'text-pupil' : 'text-muted'}>{l.message}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
