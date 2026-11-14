import { useState } from 'react'
import type { LapHeatmapResponse } from '../api'
import { EmptyState } from './ui'

function clamp(v: number, min: number, max: number) { return Math.min(max, Math.max(min, v)) }

export function LapHeatmap({ heatmap }: { heatmap: LapHeatmapResponse | null }) {
  const [selected, setSelected] = useState<{ driver: string; lap: number; delta?: number | null; lapTime?: number | null } | null>(null)

  if (!heatmap?.rows.length) {
    return <EmptyState title="Lap heatmap unavailable" detail="No lap timing data for this session." />
  }

  const laps = heatmap.laps.slice(0, 80)

  return (
    <div className="heatmap-wrap">
      <div
        className="heatmap-grid"
        style={{ gridTemplateColumns: `56px repeat(${laps.length}, minmax(18px, 1fr))` }}
      >
        <span className="heat-corner">DRV</span>
        {laps.map((l) => (
          <span key={l} className="heat-lap-label">{l}</span>
        ))}

        {heatmap.rows.map((row) => (
          <>
            <strong key={`${row.driver_code}-name`} className="heat-driver-label">{row.driver_code}</strong>
            {laps.map((l) => {
              const cell = row.cells.find((c) => c.lap_number === l)
              const delta = cell?.delta
              const intensity = typeof delta === 'number' ? clamp(Math.abs(delta) / 3, 0.08, 1) : 0.04
              const bg = typeof delta !== 'number'
                ? 'rgba(60,65,80,0.3)'
                : delta <= 0
                  ? `rgba(0,255,136,${0.12 + intensity * 0.6})`
                  : `rgba(225,6,0,${0.12 + intensity * 0.65})`
              return (
                <button
                  key={`${row.driver_code}-${l}`}
                  className={`heat-cell ${selected?.driver === row.driver_code && selected?.lap === l ? 'heat-cell-selected' : ''}`}
                  style={{ background: bg }}
                  onClick={() => setSelected({ driver: row.driver_code, lap: l, delta, lapTime: cell?.lap_time_seconds })}
                  title={`${row.driver_code} Lap ${l}`}
                />
              )
            })}
          </>
        ))}
      </div>

      <div className="heat-detail">
        {selected ? (
          <>
            <strong>{selected.driver} — Lap {selected.lap}</strong>
            <span>
              {selected.lapTime != null ? `${selected.lapTime.toFixed(3)}s` : 'No lap time'}
              {typeof selected.delta === 'number'
                ? ` (${selected.delta >= 0 ? '+' : ''}${selected.delta.toFixed(3)}s vs median)`
                : ''}
            </span>
          </>
        ) : (
          <>
            <strong>Click a cell to inspect</strong>
            <span className="heat-legend">
              <span className="heat-leg green" /> Faster than median &nbsp;
              <span className="heat-leg red" /> Slower than median &nbsp;
              <span className="heat-leg grey" /> No data
            </span>
          </>
        )}
      </div>

      <p className="source-note">{heatmap.source}</p>
    </div>
  )
}
