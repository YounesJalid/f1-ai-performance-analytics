import { useMemo } from 'react'
import type { RaceSequenceResponse } from '../api'

const COMPOUND_COLORS: Record<string, string> = {
  SOFT: '#e8002d', MEDIUM: '#ffd700', HARD: '#ffffff',
  INTER: '#43b02a', WET: '#0067ff', UNKNOWN: '#6b7280',
}

interface Stint { driver: string; compound: string; startLap: number; endLap: number; laps: number }

export function TyreStrategyChart({ sequence }: { sequence: RaceSequenceResponse | null }) {
  const { stints, drivers, maxLap } = useMemo(() => {
    if (!sequence?.rows.length) return { stints: [], drivers: [], maxLap: 0 }
    const rows = sequence.rows
    const maxLap = Math.max(...rows.map(r => r.lap_number ?? 0))
    const byDriver: Record<string, typeof rows> = {}
    for (const r of rows) {
      if (!r.driver_code) continue
      if (!byDriver[r.driver_code]) byDriver[r.driver_code] = []
      byDriver[r.driver_code].push(r)
    }
    const stints: Stint[] = []
    for (const [drv, laps] of Object.entries(byDriver)) {
      const sorted = [...laps].sort((a,b) => (a.lap_number??0)-(b.lap_number??0))
      let cur: Stint | null = null
      for (const lap of sorted) {
        const compound = lap.compound ?? 'UNKNOWN'
        if (!cur || cur.compound !== compound) {
          if (cur) stints.push(cur)
          cur = { driver: drv, compound, startLap: lap.lap_number??0, endLap: lap.lap_number??0, laps: 1 }
        } else {
          cur.endLap = lap.lap_number ?? cur.endLap
          cur.laps++
        }
      }
      if (cur) stints.push(cur)
    }
    const drivers = Object.keys(byDriver).sort()
    return { stints, drivers, maxLap }
  }, [sequence])

  if (!stints.length) return <div className="chart-empty">No tyre data available</div>

  return (
    <div className="tyre-strategy-wrap">
      {drivers.map(drv => {
        const drvStints = stints.filter(s => s.driver === drv)
        return (
          <div key={drv} className="ts-row">
            <span className="ts-label">{drv}</span>
            <div className="ts-bar-area">
              {drvStints.map((s, i) => {
                const left = maxLap > 0 ? ((s.startLap - 1) / maxLap) * 100 : 0
                const width = maxLap > 0 ? (s.laps / maxLap) * 100 : 0
                const col = COMPOUND_COLORS[s.compound] ?? '#6b7280'
                return (
                  <div key={i} className="ts-stint" title={`${s.compound} · Laps ${s.startLap}–${s.endLap} (${s.laps} laps)`}
                    style={{ left: `${left}%`, width: `${Math.max(width, 0.5)}%`, background: col,
                      color: s.compound === 'HARD' ? '#111' : s.compound === 'MEDIUM' ? '#111' : '#fff' }}>
                    {width > 6 && <span className="ts-stint-label">{s.compound[0]}</span>}
                  </div>
                )
              })}
            </div>
          </div>
        )
      })}
      <div className="ts-lap-axis">
        {Array.from({ length: Math.min(maxLap, 20) }, (_, i) => {
          const lap = Math.round((i / 19) * maxLap)
          return <span key={i} style={{ position: 'absolute', left: `${(lap/maxLap)*100}%`, fontSize: 9, color: '#4b5563' }}>{lap}</span>
        })}
      </div>
      <div className="ts-legend">
        {Object.entries(COMPOUND_COLORS).filter(([k]) => k !== 'UNKNOWN').map(([k, c]) => (
          <span key={k} className="ts-leg-item">
            <span className="ts-leg-dot" style={{ background: c, border: k === 'HARD' ? '1px solid #555' : 'none' }} />
            {k}
          </span>
        ))}
      </div>
    </div>
  )
}
