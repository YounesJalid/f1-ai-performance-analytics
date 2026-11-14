import type { Lap } from '../api'
import { EmptyState } from './ui'

const COMPOUND_COLORS: Record<string, string> = {
  SOFT: '#e8002d',
  MEDIUM: '#ffd700',
  HARD: '#e8e8e8',
  INTERMEDIATE: '#43b02a',
  WET: '#0067ff',
  UNKNOWN: '#6b7280',
}

function nof(v: number | null | undefined, fb: number) {
  return typeof v === 'number' && Number.isFinite(v) ? v : fb
}

export function TyreStrategy({ laps }: { laps: Lap[] }) {
  if (!laps.length) return <EmptyState title="Tyre strategy unavailable" detail="No stint data for this driver." />

  const segments = laps.reduce<{ compound: string; start: number; end: number; length: number }[]>((acc, lap) => {
    const c = (lap.compound ?? 'UNKNOWN').toUpperCase()
    const cur = acc.at(-1)
    if (!cur || cur.compound !== c || nof(lap.tyre_age, 1) <= 1) {
      acc.push({ compound: c, start: lap.lap_number, end: lap.lap_number, length: 1 })
    } else {
      cur.end = lap.lap_number
      cur.length += 1
    }
    return acc
  }, [])

  const totalLaps = Math.max(...laps.map((l) => l.lap_number), 1)

  return (
    <div className="tyre-strategy-wrap">
      <div className="stint-bar">
        {segments.map((s, i) => (
          <div
            key={i}
            className="stint-segment"
            style={{
              flexGrow: s.length,
              background: COMPOUND_COLORS[s.compound] ?? COMPOUND_COLORS.UNKNOWN,
              opacity: 0.88,
            }}
            title={`${s.compound}: Laps ${s.start}–${s.end} (${s.length} laps)`}
          >
            <span className="stint-label">{s.compound[0]}</span>
            <span className="stint-range">L{s.start}–{s.end}</span>
          </div>
        ))}
      </div>

      <div className="stint-details">
        {segments.map((s, i) => (
          <div key={i} className="stint-detail-row">
            <span className="stint-color-dot" style={{ background: COMPOUND_COLORS[s.compound] ?? COMPOUND_COLORS.UNKNOWN }} />
            <span className="stint-compound">{s.compound}</span>
            <span className="stint-laps">Laps {s.start}–{s.end}</span>
            <span className="stint-count">{s.length} laps</span>
            <span className="stint-pct">{((s.length / totalLaps) * 100).toFixed(0)}%</span>
          </div>
        ))}
      </div>

      <div className="compound-legend">
        {Object.entries(COMPOUND_COLORS).filter(([k]) => k !== 'UNKNOWN').map(([k, c]) => (
          <span key={k} className="compound-legend-item">
            <span className="compound-swatch" style={{ background: c }} />
            {k}
          </span>
        ))}
      </div>
    </div>
  )
}
