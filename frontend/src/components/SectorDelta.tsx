import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, LineChart, Line, Legend,
} from 'recharts'
import type { SectorDeltaResponse } from '../api'
import type { RaceSequenceResponse } from '../api'

const S_COLORS = { s1: '#e10600', s2: '#00d2ff', s3: '#00ff88' }

function fmtSec(v: number) {
  return `${v.toFixed(3)}s`
}

// Single-driver sector times per lap (when no comparison selected)
export function SingleDriverSectors({ sequence, driverCode }: {
  sequence: RaceSequenceResponse | null
  driverCode: string
}) {
  if (!sequence?.rows.length) return <div className="chart-empty">No lap data available</div>

  const rows = sequence.rows
    .filter(r => r.driver_code === driverCode && r.sector1_seconds != null)
    .slice(0, 55)
    .map(r => ({
      lap: r.lap_number,
      S1: r.sector1_seconds != null ? +r.sector1_seconds.toFixed(3) : null,
      S2: r.sector2_seconds != null ? +r.sector2_seconds.toFixed(3) : null,
      S3: r.sector3_seconds != null ? +r.sector3_seconds.toFixed(3) : null,
    }))

  if (!rows.length) return (
    <div className="chart-empty">
      No sector timing data for {driverCode} — select a different session or driver
    </div>
  )

  // Summary stats
  const s1vals = rows.map(r => r.S1).filter(Boolean) as number[]
  const s2vals = rows.map(r => r.S2).filter(Boolean) as number[]
  const s3vals = rows.map(r => r.S3).filter(Boolean) as number[]
  const best = (arr: number[]) => arr.length ? Math.min(...arr) : null
  const avg  = (arr: number[]) => arr.length ? arr.reduce((a,b) => a+b,0)/arr.length : null

  return (
    <div className="sector-single-wrap">
      {/* Best/avg stats always visible */}
      <div className="sector-stats-row">
        {[
          { label: 'S1', vals: s1vals, color: S_COLORS.s1 },
          { label: 'S2', vals: s2vals, color: S_COLORS.s2 },
          { label: 'S3', vals: s3vals, color: S_COLORS.s3 },
        ].map(({ label, vals, color }) => {
          const b = best(vals), a = avg(vals)
          return (
            <div key={label} className="sector-stat-card" style={{ borderColor: color + '55' }}>
              <span className="sector-stat-label" style={{ color }}>{label}</span>
              <div className="sector-stat-vals">
                <span>Best <strong style={{ color }}>{b != null ? fmtSec(b) : '—'}</strong></span>
                <span>Avg <strong>{a != null ? fmtSec(a) : '—'}</strong></span>
              </div>
            </div>
          )
        })}
      </div>

      <div className="sd-hint">Select a driver in the COMPARE dropdown to see sector deltas between two drivers.</div>

      <ResponsiveContainer width="100%" height={300}>
        <LineChart data={rows} margin={{ top: 8, right: 24, bottom: 8, left: 56 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
          <XAxis dataKey="lap" tick={{ fill: '#6b7280', fontSize: 10 }}
            label={{ value: 'Lap', position: 'insideBottomRight', fill: '#6b7280', fontSize: 10 }} />
          <YAxis tick={{ fill: '#6b7280', fontSize: 10 }} tickFormatter={v => `${v.toFixed(0)}s`}
            label={{ value: 'Sector time (s)', angle: -90, position: 'insideLeft', fill: '#6b7280', fontSize: 10 }} />
          <Tooltip
            contentStyle={{ background: '#13131f', border: '1px solid rgba(255,255,255,0.1)', borderRadius: 8, fontSize: 11 }}
            formatter={(v: unknown) => [`${(v as number).toFixed(3)}s`]}
          />
          <Legend wrapperStyle={{ fontSize: 10 }} />
          <Line isAnimationActive={false} type="monotone" dataKey="S1" stroke={S_COLORS.s1} dot={false} strokeWidth={1.5} connectNulls />
          <Line isAnimationActive={false} type="monotone" dataKey="S2" stroke={S_COLORS.s2} dot={false} strokeWidth={1.5} connectNulls />
          <Line isAnimationActive={false} type="monotone" dataKey="S3" stroke={S_COLORS.s3} dot={false} strokeWidth={1.5} connectNulls />
        </LineChart>
      </ResponsiveContainer>
    </div>
  )
}

// Two-driver delta chart
export function SectorDeltaChart({ data, driverA, driverB }: {
  data: SectorDeltaResponse | null
  driverA: string
  driverB: string
}) {
  const rows = data?.rows ?? []
  if (!rows.length) return null

  const chartData = rows.map(r => ({
    lap: r.lap,
    S1: r.s1_delta != null ? +r.s1_delta.toFixed(3) : null,
    S2: r.s2_delta != null ? +r.s2_delta.toFixed(3) : null,
    S3: r.s3_delta != null ? +r.s3_delta.toFixed(3) : null,
  }))

  return (
    <div className="sector-delta-wrap">
      <div className="sd-legend">
        <span>Negative = <span style={{ color: '#00ff88' }}>■</span> <strong>{driverA}</strong> faster &nbsp;|&nbsp;
              Positive = <span style={{ color: '#e10600' }}>■</span> <strong>{driverB}</strong> faster</span>
      </div>

      {(['S1', 'S2', 'S3'] as const).map((sector, si) => {
        const color = [S_COLORS.s1, S_COLORS.s2, S_COLORS.s3][si]
        const vals = chartData.map(r => r[sector]).filter(v => v != null) as number[]
        const best  = vals.length ? Math.min(...vals) : null
        const worst = vals.length ? Math.max(...vals) : null
        return (
          <div key={sector} className="sd-sector-block">
            <div className="sd-sector-header">
              <span className="sd-sector-name" style={{ color }}>{sector}</span>
              <span className="sd-sector-stats">
                {best != null && <><span>Best Δ: <strong style={{ color: '#00ff88' }}>{best.toFixed(3)}s</strong></span>
                <span>Worst Δ: <strong style={{ color: '#e10600' }}>{worst!.toFixed(3)}s</strong></span></>}
              </span>
            </div>
            <ResponsiveContainer width="100%" height={120}>
              <BarChart data={chartData} margin={{ top: 4, right: 12, bottom: 4, left: 44 }}
                barCategoryGap="20%">
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.05)" vertical={false} />
                <XAxis dataKey="lap" tick={{ fill: '#4b5563', fontSize: 9 }} tickLine={false} />
                <YAxis tick={{ fill: '#6b7280', fontSize: 9 }} tickFormatter={v => `${v>0?'+':''}${v.toFixed(1)}`} />
                <Tooltip
                  contentStyle={{ background: '#13131f', border: '1px solid rgba(255,255,255,0.1)', borderRadius: 8, fontSize: 11 }}
                  formatter={(v: unknown) => {
                    const n = v as number
                    return [`${n > 0 ? '+' : ''}${n.toFixed(3)}s`, `${sector} Δ`]
                  }}
                  labelFormatter={l => `Lap ${l}`}
                />
                <Bar isAnimationActive={false} dataKey={sector} radius={[2,2,0,0]}
                  fill={color}
                  label={{ position: 'top', fontSize: 7, fill: '#6b7280',
                    formatter: (v: unknown) => { const n = v as number; return n != null && Math.abs(n) > 0.05 ? `${n>0?'+':''}${n.toFixed(2)}` : '' } }}>
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        )
      })}
    </div>
  )
}
