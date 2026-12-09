import { useMemo } from 'react'
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer,
} from 'recharts'
import type { GapChartResponse } from '../api'

const COLORS = [
  '#e10600','#00d2ff','#ffb700','#00ff88','#b784ff',
  '#ff6b35','#56f0ff','#ff4fbf','#a3e635','#f59e0b',
  '#818cf8','#34d399','#fb7185','#38bdf8','#a78bfa',
  '#fbbf24','#f87171','#4ade80','#60a5fa','#e879f9',
]

function fmtGap(v: number) {
  if (v === 0) return 'Leader'
  const m = Math.floor(v / 60)
  const sec = (v % 60).toFixed(1)
  return m > 0 ? `+${m}m ${sec}s` : `+${sec}s`
}


export function GapChart({ data }: { data: GapChartResponse | null }) {
  const { drivers, chartData } = useMemo(() => {
    if (!data?.rows.length) return { drivers: [], chartData: [] }
    const drvSet = [...new Set(data.rows.map(r => r.driver))].sort()
    const byLap: Record<number, Record<string, number>> = {}
    for (const r of data.rows) {
      if (!byLap[r.lap]) byLap[r.lap] = { lap: r.lap }
      byLap[r.lap][r.driver] = r.gap
    }
    return {
      drivers: drvSet,
      chartData: Object.values(byLap).sort((a, b) => (a.lap as number) - (b.lap as number)),
    }
  }, [data])

  if (!chartData.length) return <div className="chart-empty">No gap data available</div>

  const maxGap = Math.max(...drivers.flatMap(d => chartData.map(r => (r[d] as number) ?? 0)))
  const maxLap = (chartData[chartData.length - 1]?.lap as number) ?? 60

  return (
    <div className="gap-chart-wrap">
      {/* Legend strips — always visible, color-coded driver codes */}
      <div className="gap-legend">
        {drivers.map((d, i) => {
          const lastVal = chartData[chartData.length - 1]?.[d] as number | undefined
          return (
            <span key={d} className="gap-leg-item">
              <span className="gap-leg-dot" style={{ background: COLORS[i % COLORS.length] }} />
              <span className="gap-leg-code" style={{ color: COLORS[i % COLORS.length] }}>{d}</span>
              {lastVal != null && (
                <span className="gap-leg-val">{fmtGap(lastVal)}</span>
              )}
            </span>
          )
        })}
      </div>

      <ResponsiveContainer width="100%" height={340}>
        <LineChart data={chartData} margin={{ top: 8, right: 16, bottom: 8, left: 56 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
          <XAxis
            dataKey="lap"
            tick={{ fill: '#6b7280', fontSize: 10 }}
            label={{ value: 'Lap', position: 'insideBottomRight', fill: '#6b7280', fontSize: 10, offset: -4 }}
            tickCount={Math.min(maxLap, 20)}
          />
          <YAxis
            width={52}
            tick={{ fill: '#6b7280', fontSize: 10 }}
            tickFormatter={v => v === 0 ? '0' : `+${v >= 60 ? `${Math.floor(v/60)}m${(v%60).toFixed(0)}s` : `${v.toFixed(0)}s`}`}
            domain={[0, Math.ceil(maxGap * 1.05)]}
            label={{ value: 'Gap to leader', angle: -90, position: 'insideLeft', fill: '#6b7280', fontSize: 10, offset: 12 }}
          />
          <Tooltip
            contentStyle={{ background: '#13131f', border: '1px solid rgba(255,255,255,0.1)', borderRadius: 8, fontSize: 11, maxHeight: 300, overflowY: 'auto' }}
            labelStyle={{ color: '#fff', fontWeight: 700 }}
            labelFormatter={l => `Lap ${l}`}
            formatter={(v: unknown) => [fmtGap(v as number), '']}
            itemSorter={(item) => (item.value as number) ?? 0}
          />
          {drivers.map((d, i) => (
            <Line isAnimationActive={false}
              key={d}
              type="monotone"
              dataKey={d}
              stroke={COLORS[i % COLORS.length]}
              dot={false}
              strokeWidth={1.5}
              connectNulls
            />
          ))}
        </LineChart>
      </ResponsiveContainer>
    </div>
  )
}
