import { useState } from 'react'
import { Area, AreaChart, Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { Table2, ChartColumn } from 'lucide-react'

// Single-series charts: one accent colour (iris). Text uses text tokens, never the data colour.
const IRIS = 'var(--color-iris)'
const GRID = 'var(--color-line)'
const AXIS = 'var(--color-muted)'
const SURFACE = 'var(--color-panel)'

function Tip({ active, payload, label, title, unit, labelFmt }) {
  if (!active || !payload?.length) return null
  return (
    <div className="rounded-lg bg-raised px-3 py-2 text-sm shadow-pop">
      <p className="text-xs text-muted">{labelFmt ? labelFmt(label) : label}</p>
      <p className="mt-0.5 flex items-center gap-2">
        <span className="h-0.5 w-3 rounded" style={{ background: IRIS }} aria-hidden="true" />
        <span className="tnum font-semibold text-fg">{payload[0].value}{unit}</span>
        <span className="text-muted">{title}</span>
      </p>
    </div>
  )
}

function ViewToggle({ table, onToggle }) {
  return (
    <button onClick={onToggle} className="inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-[13px] text-muted hover:bg-raised hover:text-fg" aria-pressed={table}>
      {table ? <ChartColumn className="size-4" aria-hidden="true" /> : <Table2 className="size-4" aria-hidden="true" />}
      {table ? 'Show chart' : 'Show table'}
    </button>
  )
}

function DataTable({ columns, rows }) {
  return (
    <div className="max-h-64 overflow-auto rounded-xl border border-line">
      <table className="w-full text-left text-sm">
        <thead className="sticky top-0 bg-raised text-muted"><tr>{columns.map((c) => <th key={c} className="px-3 py-2 font-medium">{c}</th>)}</tr></thead>
        <tbody>{rows.map((r, i) => <tr key={i} className="border-t border-line">{r.map((v, j) => <td key={j} className="tnum px-3 py-1.5">{v}</td>)}</tr>)}</tbody>
      </table>
    </div>
  )
}

/** Share of time the eyes were actually tracked, per 30-second slice of one session. */
export function ActivityChart({ points, bucketS }) {
  const [table, setTable] = useState(false)
  const data = points.map((p) => ({ min: +(p.t / 60).toFixed(1), pct: p.tracked_pct, clicks: p.clicks }))
  const fmt = (m) => `${m} min into the session`
  return (
    <div>
      <div className="mb-2 flex justify-end"><ViewToggle table={table} onToggle={() => setTable((t) => !t)} /></div>
      {table ? (
        <DataTable columns={['Minute', 'Eyes tracked', 'Clicks']} rows={data.map((d) => [d.min, `${d.pct}%`, d.clicks])} />
      ) : (
        <div className="h-64" role="img" aria-label={`Eye tracking activity over ${data.length} slices of ${bucketS} seconds`}>
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={data} margin={{ top: 8, right: 12, bottom: 0, left: -12 }}>
              <CartesianGrid stroke={GRID} vertical={false} />
              <XAxis dataKey="min" tick={{ fill: AXIS, fontSize: 12 }} axisLine={{ stroke: GRID }} tickLine={false} tickFormatter={(m) => `${m}m`} minTickGap={28} />
              <YAxis domain={[0, 100]} ticks={[0, 25, 50, 75, 100]} tick={{ fill: AXIS, fontSize: 12 }} axisLine={false} tickLine={false} tickFormatter={(v) => `${v}%`} />
              <Tooltip cursor={{ stroke: AXIS, strokeWidth: 1 }} content={<Tip title="eyes tracked" unit="%" labelFmt={fmt} />} />
              <Area type="monotone" dataKey="pct" stroke={IRIS} strokeWidth={2} strokeLinecap="round" fill={IRIS} fillOpacity={0.1}
                    dot={data.length <= 24 ? { r: 4, fill: IRIS, stroke: SURFACE, strokeWidth: 2 } : false}
                    activeDot={{ r: 5, fill: IRIS, stroke: SURFACE, strokeWidth: 2 }} isAnimationActive={false} />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  )
}

/** Minutes the camera ran per day. */
export function DailyChart({ days }) {
  const [table, setTable] = useState(false)
  const data = days.map((d) => ({ ...d, label: d.date.slice(5) }))
  return (
    <div>
      <div className="mb-2 flex justify-end"><ViewToggle table={table} onToggle={() => setTable((t) => !t)} /></div>
      {table ? (
        <DataTable columns={['Date', 'Minutes', 'Clicks']} rows={data.map((d) => [d.date, d.minutes, d.clicks])} />
      ) : (
        <div className="h-64" role="img" aria-label={`Camera minutes per day for ${data.length} days`}>
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data} margin={{ top: 8, right: 12, bottom: 0, left: -12 }}>
              <CartesianGrid stroke={GRID} vertical={false} />
              <XAxis dataKey="label" tick={{ fill: AXIS, fontSize: 12 }} axisLine={{ stroke: GRID }} tickLine={false} />
              <YAxis allowDecimals={false} tick={{ fill: AXIS, fontSize: 12 }} axisLine={false} tickLine={false} />
              <Tooltip cursor={{ fill: 'rgba(150,165,215,0.08)' }} content={<Tip title="camera minutes" unit="" labelFmt={(l) => days.find((d) => d.date.slice(5) === l)?.date || l} />} />
              <Bar dataKey="minutes" fill={IRIS} barSize={24} radius={[4, 4, 0, 0]} isAnimationActive={false} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
    </div>
  )
}
