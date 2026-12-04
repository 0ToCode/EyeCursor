import { useEffect, useState } from 'react'
import { BarChart3, Clock, MousePointerClick, ScanEye, Trash2, Video } from 'lucide-react'
import { Link } from 'react-router-dom'
import Button from '../components/ui/Button'
import Panel, { PanelHeader } from '../components/ui/Panel'
import StatusPill from '../components/ui/StatusPill'
import { EmptyState, ErrorState, Skeleton } from '../components/ui/States'
import { ActivityChart, DailyChart } from '../components/features/Charts'
import { useActions, useConnection, useSlice } from '../hooks/useAgent'
import { useAnalytics } from '../hooks/useAnalytics'
import { useConfirm } from '../hooks/useConfirm'
import { fmtDateTime, fmtDuration, fmtPercent } from '../services/format'

function Metric({ icon: Icon, label, value, sub, loading }) {
  return (
    <div className="rounded-panel border border-line bg-panel p-4">
      <p className="flex items-center gap-2 text-sm text-muted"><Icon className="size-4 text-iris" aria-hidden="true" />{label}</p>
      {loading ? <Skeleton className="mt-2 h-8 w-20" /> : <p className="tnum mt-1.5 text-2xl font-semibold">{value}</p>}
      <p className="mt-0.5 min-h-5 text-sm text-faint">{sub}</p>
    </div>
  )
}

export default function Analytics() {
  const { online } = useConnection()
  const actions = useActions()
  const confirm = useConfirm()
  const [selected, setSelected] = useState(null)
  const { data, error, loading, reload } = useAnalytics({ sessionId: selected, pollMs: 5000 })
  const camRunning = useSlice('camera')?.running

  // a session starts / ends right after the camera does: refresh instead of waiting for the next poll
  useEffect(() => {
    const t = setTimeout(reload, 700)
    return () => clearTimeout(t)
  }, [camRunning, reload])

  if (!online) {
    return <Panel><EmptyState icon={BarChart3} title="Analytics come from the local agent">Usage is recorded by the agent on your computer. Connect it using the banner above.</EmptyState></Panel>
  }
  if (error && !data) {
    return <ErrorState title="Could not load analytics" action={<Button size="sm" variant="secondary" onClick={reload}>Try again</Button>}><p>{error.message}</p></ErrorState>
  }

  const s = data?.summary
  const empty = s && s.total_sessions === 0
  const points = data?.activity?.points || []
  const activeId = data?.activity?.session_id

  const clear = async () => {
    const ok = await confirm({ title: 'Delete session history?', tone: 'danger', confirmLabel: 'Delete history',
      body: <p>All recorded sessions are removed from the agent's computer. A session that is running right now is kept. This cannot be undone.</p> })
    if (ok) { await actions.clearAnalytics(); setSelected(null); reload() }
  }

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Metric loading={loading && !data} icon={Video} label="Total sessions" value={s?.total_sessions ?? 0} sub={s?.active_session ? 'One running now' : 'Camera start to stop'} />
        <Metric loading={loading && !data} icon={MousePointerClick} label="Total clicks" value={s?.total_clicks ?? 0} sub="Made by dwell or blink" />
        <Metric loading={loading && !data} icon={Clock} label="Average session" value={s?.avg_duration_s != null ? fmtDuration(s.avg_duration_s) : '–'}
          sub={s?.completed_sessions ? `Over ${s.completed_sessions} finished` : 'After your first finished session'} />
        <Metric loading={loading && !data} icon={ScanEye} label="Eyes tracked" value={fmtPercent(s?.tracking_ratio)} sub="Share of camera time" />
      </div>

      {empty ? (
        <Panel>
          <EmptyState icon={BarChart3} title="No sessions recorded yet"
            action={<Link to="/live" className="inline-flex h-10 items-center rounded-control btn-primary px-4 text-sm font-semibold text-ink hover:brightness-110">Open live tracking</Link>}>
            A session is the time between starting and stopping the camera. Run one for at least a few seconds and it shows up here, with real numbers only.
          </EmptyState>
        </Panel>
      ) : (
        <>
          <div className="grid gap-6 lg:grid-cols-2">
            <Panel>
              <PanelHeader title="Eye tracking activity" description="Share of each 30 seconds in which your eyes were tracked." />
              <div className="p-5">
                {points.length >= 2 ? <ActivityChart points={points} bucketS={data.activity.bucket_s} />
                  : <EmptyState icon={ScanEye} title="Collecting data" className="py-10">The chart appears after about a minute of camera time in the selected session.</EmptyState>}
              </div>
            </Panel>
            <Panel>
              <PanelHeader title="Camera minutes per day" description="Last 14 days with activity." />
              <div className="p-5">{data?.daily?.length ? <DailyChart days={data.daily} /> : <Skeleton className="h-64 w-full" />}</div>
            </Panel>
          </div>

          <Panel>
            <PanelHeader title="Session history" description="Select a session to show its activity above."
              action={<Button size="sm" variant="outlineDanger" icon={Trash2} onClick={clear} disabled={!data?.sessions?.length}>Delete history</Button>} />
            <div className="overflow-x-auto p-5">
              <table className="w-full min-w-[34rem] text-left text-sm">
                <thead className="text-muted"><tr className="border-b border-line">
                  {['Started', 'Duration', 'Clicks', 'Eyes tracked', 'Cursor control', 'Status'].map((h) => <th key={h} className="pb-2 pr-4 font-medium">{h}</th>)}
                </tr></thead>
                <tbody>
                  {(data?.sessions || []).map((r) => (
                    <tr key={r.id} onClick={() => setSelected(r.id)} tabIndex={0} onKeyDown={(e) => e.key === 'Enter' && setSelected(r.id)}
                        aria-selected={r.id === activeId}
                        className={`cursor-pointer border-b border-line last:border-0 hover:bg-raised/60 ${r.id === activeId ? 'bg-raised' : ''}`}>
                      <td className="py-2.5 pr-4">{fmtDateTime(r.started_at)}</td>
                      <td className="tnum py-2.5 pr-4">{fmtDuration(r.duration_s)}</td>
                      <td className="tnum py-2.5 pr-4">{r.clicks}</td>
                      <td className="tnum py-2.5 pr-4">{fmtPercent(r.tracking_ratio)}</td>
                      <td className="tnum py-2.5 pr-4">{r.control_s > 0 ? fmtDuration(r.control_s) : '–'}</td>
                      <td className="py-2.5"><StatusPill tone={r.active ? 'ok' : r.interrupted ? 'warn' : 'idle'}>{r.active ? 'Running' : r.interrupted ? 'Interrupted' : 'Finished'}</StatusPill></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Panel>
        </>
      )}
    </div>
  )
}
