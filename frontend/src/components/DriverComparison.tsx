import { useMemo } from 'react'
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer, LineChart, Line, LabelList } from 'recharts'
import type { SeasonComparisonResponse } from '../api'

const POS_POINTS = [25,18,15,12,10,8,6,4,2,1]
function posToPoints(pos: number | null) {
  if (pos == null || pos < 1) return 0
  return POS_POINTS[pos - 1] ?? 0
}

export function DriverComparison({ data, driverA, driverB }: {
  data: SeasonComparisonResponse | null; driverA: string; driverB: string
}) {
  const { chartData, stats } = useMemo(() => {
    if (!data?.races.length) return { chartData: [], stats: null }
    let ptsA = 0, ptsB = 0, winsA = 0, winsB = 0, podA = 0, podB = 0, h2hA = 0, h2hB = 0
    const chartData = data.races.map(r => {
      const pa = posToPoints(r.driver_a.position)
      const pb = posToPoints(r.driver_b.position)
      ptsA += pa; ptsB += pb
      if (r.driver_a.position === 1) winsA++
      if (r.driver_b.position === 1) winsB++
      if ((r.driver_a.position ?? 99) <= 3) podA++
      if ((r.driver_b.position ?? 99) <= 3) podB++
      const posA = r.driver_a.position ?? 99
      const posB = r.driver_b.position ?? 99
      if (posA < posB) h2hA++; else if (posB < posA) h2hB++
      return {
        gp: r.grand_prix.replace(' Grand Prix', '').replace('Grand Prix', '').trim(),
        [`${driverA} Pts`]: pa,
        [`${driverB} Pts`]: pb,
        [`${driverA} Pos`]: r.driver_a.position,
        [`${driverB} Pos`]: r.driver_b.position,
      }
    })
    return { chartData, stats: { ptsA, ptsB, winsA, winsB, podA, podB, h2hA, h2hB } }
  }, [data, driverA, driverB])

  if (!chartData.length) return <div className="chart-empty">Select two drivers to compare</div>

  return (
    <div className="driver-comparison-wrap">
      {stats && (
        <div className="dc-stats-row">
          {[
            { label: 'Points', a: stats.ptsA, b: stats.ptsB },
            { label: 'Wins', a: stats.winsA, b: stats.winsB },
            { label: 'Podiums', a: stats.podA, b: stats.podB },
            { label: 'H2H', a: stats.h2hA, b: stats.h2hB },
          ].map(({ label, a, b }) => (
            <div key={label} className="dc-stat-card">
              <span className="dc-stat-a" style={{ color: '#e10600' }}>{a}</span>
              <span className="dc-stat-label">{label}</span>
              <span className="dc-stat-b" style={{ color: '#00d2ff' }}>{b}</span>
            </div>
          ))}
        </div>
      )}

      <div className="dc-chart-title">Points per Race</div>
      <ResponsiveContainer width="100%" height={220}>
        <BarChart data={chartData} margin={{ top: 4, right: 12, bottom: 40, left: 8 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
          <XAxis dataKey="gp" tick={{ fill: '#6b7280', fontSize: 9 }} angle={-45} textAnchor="end" interval={0} />
          <YAxis tick={{ fill: '#6b7280', fontSize: 10 }} />
          <Tooltip contentStyle={{ background: '#13131f', border: '1px solid rgba(255,255,255,0.1)', borderRadius: 8, fontSize: 11 }} />
          <Legend wrapperStyle={{ fontSize: 10, paddingTop: 8 }} />
          <Bar isAnimationActive={false} dataKey={`${driverA} Pts`} fill="#e10600" radius={[2,2,0,0]}>
            <LabelList dataKey={`${driverA} Pts`} position="top" fontSize={8} fill="#e10600"
              formatter={(v: unknown) => { const n = v as number; return n > 0 ? String(n) : '' }} />
          </Bar>
          <Bar isAnimationActive={false} dataKey={`${driverB} Pts`} fill="#00d2ff" radius={[2,2,0,0]}>
            <LabelList dataKey={`${driverB} Pts`} position="top" fontSize={8} fill="#00d2ff"
              formatter={(v: unknown) => { const n = v as number; return n > 0 ? String(n) : '' }} />
          </Bar>
        </BarChart>
      </ResponsiveContainer>

      <div className="dc-chart-title">Race Positions</div>
      <ResponsiveContainer width="100%" height={200}>
        <LineChart data={chartData} margin={{ top: 4, right: 12, bottom: 40, left: 8 }}>
          <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.06)" />
          <XAxis dataKey="gp" tick={{ fill: '#6b7280', fontSize: 9 }} angle={-45} textAnchor="end" interval={0} />
          <YAxis reversed tick={{ fill: '#6b7280', fontSize: 10 }} domain={[1, 20]} />
          <Tooltip contentStyle={{ background: '#13131f', border: '1px solid rgba(255,255,255,0.1)', borderRadius: 8, fontSize: 11 }} />
          <Legend wrapperStyle={{ fontSize: 10, paddingTop: 8 }} />
          <Line isAnimationActive={false} dataKey={`${driverA} Pos`} stroke="#e10600" dot={{ r: 3 }} strokeWidth={2} connectNulls />
          <Line isAnimationActive={false} dataKey={`${driverB} Pos`} stroke="#00d2ff" dot={{ r: 3 }} strokeWidth={2} connectNulls />
        </LineChart>
      </ResponsiveContainer>
    </div>
  )
}
