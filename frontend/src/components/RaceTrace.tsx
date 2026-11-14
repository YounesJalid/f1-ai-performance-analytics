import { useEffect, useRef, useState } from 'react'
import type { RaceSequenceResponse } from '../api'
import { EmptyState } from './ui'

const DRIVER_COLORS = [
  '#E10600', '#56F0FF', '#70E000', '#FFB000', '#C9CED6',
  '#B784FF', '#FF5EA8', '#00C2A8', '#F4F6F8', '#FF7A00',
  '#A8FF3E', '#FF9500', '#00B4D8', '#F72585', '#4CC9F0',
  '#7B2D8B', '#06D6A0', '#EF233C', '#FFD60A', '#8338EC',
]

function clamp(v: number, min: number, max: number) { return Math.min(max, Math.max(min, v)) }
function nof(v: number | null | undefined, fb: number) {
  return typeof v === 'number' && Number.isFinite(v) ? v : fb
}

function lapBounds(rows: RaceSequenceResponse['rows']) {
  const laps = [...new Set(rows.map((r) => r.lap_number).filter((l): l is number => typeof l === 'number'))].sort((a, b) => a - b)
  return { laps, minLap: laps[0] ?? 1, maxLap: laps.at(-1) ?? 1 }
}

export function RaceTrace({ sequence }: { sequence: RaceSequenceResponse | null }) {
  const [playing, setPlaying] = useState(true)
  const [speed, setSpeed] = useState(1)
  const [traceLap, setTraceLap] = useState(1)
  const lastTime = useRef<number | null>(null)
  const rows = sequence?.rows ?? []
  const { laps, minLap, maxLap } = lapBounds(rows)
  const drivers = [...new Set(rows.map((r) => r.driver_code).filter(Boolean))].slice(0, 20)
  const currentLap = clamp(traceLap, minLap, maxLap)

  useEffect(() => {
    if (laps.length) setTraceLap((l) => clamp(l || minLap, minLap, maxLap))
  }, [laps.length, minLap, maxLap])

  useEffect(() => {
    if (!playing || !laps.length) return
    let raf = 0
    const animate = (now: number) => {
      const prev = lastTime.current ?? now
      lastTime.current = now
      setTraceLap((l) => { const next = l + ((now - prev) / 950) * speed; return next > maxLap ? minLap : next })
      raf = requestAnimationFrame(animate)
    }
    raf = requestAnimationFrame(animate)
    return () => { lastTime.current = null; cancelAnimationFrame(raf) }
  }, [playing, laps.length, maxLap, minLap, speed])

  if (!drivers.length) return <EmptyState title="No position trace data" detail="Race sequence data unavailable." />

  const W = 760, H = 300
  const driverAtLap = (drv: string, lap: number) => rows.find((r) => r.driver_code === drv && r.lap_number === lap)
  const prev = Math.max(minLap, Math.floor(currentLap))
  const next = Math.min(maxLap, prev + 1)
  const mix = clamp(currentLap - prev, 0, 1)

  return (
    <div className="race-trace-wrap">
      <div className="trace-controls">
        <button className="ctrl-btn" onClick={() => setPlaying((p) => !p)}>
          {playing ? '⏸ Pause' : '▶ Play'}
        </button>
        <button className="ctrl-btn ghost" onClick={() => setTraceLap(minLap)}>↺ Reset</button>
        <label className="ctrl-label">
          Speed
          <select value={speed} onChange={(e) => setSpeed(Number(e.target.value))} className="ctrl-select">
            <option value={0.5}>×0.5</option>
            <option value={1}>×1</option>
            <option value={2}>×2</option>
            <option value={4}>×4</option>
          </select>
        </label>
        <label className="ctrl-label timeline-ctrl">
          Lap {Math.round(currentLap)}
          <input
            type="range" min={minLap} max={maxLap} step="0.01" value={currentLap}
            onChange={(e) => setTraceLap(Number(e.target.value))}
            className="lap-slider"
          />
        </label>
        <label className="ctrl-label">
          Jump
          <select value={Math.round(currentLap)} onChange={(e) => setTraceLap(Number(e.target.value))} className="ctrl-select">
            {laps.map((l) => <option key={l} value={l}>Lap {l}</option>)}
          </select>
        </label>
      </div>

      <div className="trace-chart-wrap">
        {/* Y axis labels */}
        <div className="trace-y-axis">
          {[1, 5, 10, 15, 20].map((p) => (
            <span key={p} style={{ top: `${((p - 1) / 19) * 100}%` }}>P{p}</span>
          ))}
        </div>

        <svg viewBox={`0 0 ${W} ${H}`} className="trace-svg" role="img" aria-label="Race position evolution">
          {/* Grid lines */}
          {[1, 5, 10, 15, 20].map((p) => {
            const y = 18 + ((p - 1) / 19) * (H - 56)
            return <line key={p} x1={42} y1={y} x2={W - 16} y2={y} stroke="rgba(255,255,255,0.05)" />
          })}
          {/* Lap axis */}
          <path d={`M42 18 V${H - 34} H${W - 16}`} stroke="#2a2d36" fill="none" />

          {drivers.map((drv, idx) => {
            const color = DRIVER_COLORS[idx % DRIVER_COLORS.length]
            const driverRows = rows
              .filter((r) => r.driver_code === drv && r.lap_number && r.position)
              .sort((a, b) => nof(a.lap_number, 0) - nof(b.lap_number, 0))
            const visible = driverRows.filter((r) => nof(r.lap_number, 0) <= currentLap)
            const points = visible.map((r) => {
              const x = 42 + (nof(r.lap_number, 0) / maxLap) * (W - 58)
              const y = 18 + ((nof(r.position, 20) - 1) / 19) * (H - 56)
              return `${x},${y}`
            }).join(' ')

            const rowPrev = driverAtLap(drv, prev)
            const rowNext = driverAtLap(drv, next) ?? rowPrev
            const posPrev = nof(rowPrev?.position, nof(rowNext?.position, 20))
            const posNext = nof(rowNext?.position, posPrev)
            const interp = posPrev + (posNext - posPrev) * mix

            const lx = 42 + (currentLap / maxLap) * (W - 58)
            const ly = 18 + ((interp - 1) / 19) * (H - 56)

            const isPit = Boolean(rowPrev?.pit_in || rowPrev?.pit_out)

            return (
              <g key={drv}>
                {points && <polyline points={points} fill="none" stroke={color} strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" opacity={0.85} />}
                <circle cx={lx} cy={ly} r={isPit ? 7 : 4.5} fill={color} opacity={isPit ? 1 : 0.9} />
                {isPit && <circle cx={lx} cy={ly} r={12} fill="none" stroke={color} strokeWidth="1.5" opacity={0.5} />}
                <text x={lx + 8} y={ly + 4} fill={color} fontSize="11" fontWeight="700">{drv}</text>
              </g>
            )
          })}
        </svg>
      </div>

      <div className="trace-legend">
        {drivers.map((drv, idx) => {
          const row = driverAtLap(drv, Math.round(currentLap))
          return (
            <span key={drv} className="trace-legend-item">
              <span className="trace-dot-sm" style={{ background: DRIVER_COLORS[idx % DRIVER_COLORS.length] }} />
              <strong>{drv}</strong>
              {row?.position ? <span>P{row.position}</span> : null}
            </span>
          )
        })}
      </div>

      <p className="source-note">
        Race trace: real lap positions from FastF1. Gap to leader = cumulative race time delta (fixed). Pit markers shown as circles.
      </p>
    </div>
  )
}
