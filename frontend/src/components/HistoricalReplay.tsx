import { useMemo, useEffect, useRef, useState } from 'react'
import type { PitProbabilityResponse, RaceSequenceResponse } from '../api'
import { buildCircuitGeometry } from './circuitGeometry'
import { PitProbabilityPanel } from './PitProbabilityPanel'

// ─── colors ───────────────────────────────────────────────────────────────────
const DRIVER_COLORS: string[] = [
  '#e10600','#00d2ff','#ffb700','#00ff88','#b784ff',
  '#ff6b35','#56f0ff','#ff4fbf','#a3e635','#f59e0b',
  '#818cf8','#34d399','#fb7185','#38bdf8','#a78bfa',
  '#fbbf24','#f87171','#4ade80','#60a5fa','#e879f9',
]

const COMPOUND_COLORS: Record<string, string> = {
  SOFT: '#e8002d', MEDIUM: '#ffd700', HARD: '#e8e8e8',
  INTER: '#43b02a', WET: '#0067ff', UNKNOWN: '#6b7280',
}

interface LapRow {
  driver_code: string | null
  lap_number: number | null
  position: number | null
  lap_time_seconds: number | null
  gap_to_leader: number | null
  compound: string | null
  pit_in: boolean
  pit_out: boolean
}

interface Pt { x: number; y: number }

// ─── build cumulative timeline per driver ─────────────────────────────────────
interface DriverEntry {
  lap: number
  cumTime: number        // cumulative race time at end of this lap (seconds)
  lapTime: number        // this lap duration (seconds)
  position: number | null
  compound: string | null
  pitIn: boolean
}

function buildDriverTimelines(rows: LapRow[]): Record<string, DriverEntry[]> {
  const byDriver: Record<string, DriverEntry[]> = {}
  const cumulative: Record<string, number> = {}

  const sorted = [...rows]
    .filter((r) => r.driver_code && r.lap_number != null)
    .sort((a, b) => (a.lap_number ?? 0) - (b.lap_number ?? 0))

  for (const r of sorted) {
    const d = r.driver_code!
    const lap = r.lap_number!
    const lapTime = r.lap_time_seconds ?? 90
    cumulative[d] = (cumulative[d] ?? 0) + lapTime
    if (!byDriver[d]) byDriver[d] = []
    byDriver[d].push({
      lap,
      cumTime: cumulative[d],
      lapTime,
      position: r.position,
      compound: r.compound,
      pitIn: r.pit_in,
    })
  }
  return byDriver
}

/**
 * Given a driver's timeline and the current race time (seconds),
 * return their 0..1 fraction around the circuit for this moment.
 *
 * Key insight: fraction = progress within the CURRENT lap (0 = lap start, 1 = lap end).
 * Different drivers have different lap times → different fractions at the same raceTime
 * → they appear spread out around the circuit.
 */
function getDriverFraction(timeline: DriverEntry[], raceTime: number): number {
  if (!timeline.length) return 0

  const lastEntry = timeline[timeline.length - 1]

  // Before race starts
  if (raceTime <= 0) return 0

  // After last recorded lap: keep moving with the last known lap time
  if (raceTime >= lastEntry.cumTime) {
    const overTime = raceTime - lastEntry.cumTime
    const lastLapTime = lastEntry.lapTime > 0 ? lastEntry.lapTime : 90
    return (overTime % lastLapTime) / lastLapTime
  }

  // Find which lap interval we're currently in
  for (let i = 0; i < timeline.length; i++) {
    const entry = timeline[i]
    const prevCumTime = i > 0 ? timeline[i - 1].cumTime : 0
    if (raceTime <= entry.cumTime) {
      const lapTime = entry.lapTime > 0 ? entry.lapTime : 90
      // Progress within THIS specific lap (0..1)
      const lapProgress = (raceTime - prevCumTime) / lapTime
      return Math.max(0, Math.min(1, lapProgress))
    }
  }
  return 0
}

/** Get current lap entry for a driver at this raceTime */
function getCurrentEntry(timeline: DriverEntry[], raceTime: number): DriverEntry | null {
  if (!timeline.length) return null
  for (let i = 0; i < timeline.length; i++) {
    if (raceTime <= timeline[i].cumTime) {
      return timeline[i]
    }
  }
  return timeline[timeline.length - 1]
}

function getPointOnPath(pts: Pt[], fraction: number): Pt {
  if (!pts.length) return { x: 0, y: 0 }
  const f = ((fraction % 1) + 1) % 1
  const idx = Math.floor(f * pts.length)
  const next = (idx + 1) % pts.length
  const t = f * pts.length - idx
  return {
    x: pts[idx].x + (pts[next].x - pts[idx].x) * t,
    y: pts[idx].y + (pts[next].y - pts[idx].y) * t,
  }
}

// ─── component ────────────────────────────────────────────────────────────────
export function HistoricalReplay({
  sequence,
  circuitMap,
  tick: _tick,  // external tick ignored — we use our own clock
  pitProbabilities = null,
}: {
  sequence: RaceSequenceResponse | null
  pitProbabilities?: PitProbabilityResponse | null
  circuitMap: { corners?: unknown[]; rotation?: number | null; map_available?: boolean } | null
  tick: number
}) {
  const [playing, setPlaying] = useState(true)
  const [speed, setSpeed] = useState(1)
  // raceTime in real seconds (advances at speed * realSeconds)
  const [raceTime, setRaceTime] = useState(0)
  const clockRef = useRef<number | null>(null)
  const lastNow = useRef<number | null>(null)

  const rows = useMemo(() => sequence?.rows ?? [], [sequence])

  // Average lap time — used to set animation tick speed
  const avgLapTime = useMemo(() => {
    const times = rows
      .map((r) => (r as LapRow).lap_time_seconds)
      .filter((t): t is number => t != null && t > 0)
    return times.length ? times.reduce((s, v) => s + v, 0) / times.length : 90
  }, [rows])

  const maxRaceTime = useMemo(() => {
    const timelines = buildDriverTimelines(rows as LapRow[])
    const maxCum = Object.values(timelines)
      .map((tl) => tl[tl.length - 1]?.cumTime ?? 0)
      .reduce((a, b) => Math.max(a, b), 0)
    return maxCum || avgLapTime * 60
  }, [rows, avgLapTime])

  // Animation: advance raceTime at speed * realSeconds
  useEffect(() => {
    if (!playing) {
      if (clockRef.current) cancelAnimationFrame(clockRef.current)
      clockRef.current = null
      return
    }
    const animate = (now: number) => {
      const prev = lastNow.current ?? now
      lastNow.current = now
      const dtMs = now - prev
      // dtMs is real elapsed ms; multiply by speed to get simulated seconds
      setRaceTime((t) => {
        const next = t + (dtMs / 1000) * speed * 10  // ×10 so 1s real ≈ 10s race time
        return next > maxRaceTime ? 0 : next  // loop
      })
      clockRef.current = requestAnimationFrame(animate)
    }
    clockRef.current = requestAnimationFrame(animate)
    return () => {
      if (clockRef.current) cancelAnimationFrame(clockRef.current)
      clockRef.current = null
      lastNow.current = null
    }
  }, [playing, speed, maxRaceTime])

  const geo = useMemo(() => {
    const corners = circuitMap?.corners as { X?: number; Y?: number }[] | undefined
    if (!corners?.length) return null
    return buildCircuitGeometry(corners, circuitMap?.rotation)
  }, [circuitMap])

  const timelines = useMemo(() => buildDriverTimelines(rows as LapRow[]), [rows])
  const allDrivers = useMemo(() => Object.keys(timelines).sort(), [timelines])

  const colorMap = useMemo(() => {
    const map: Record<string, string> = {}
    allDrivers.forEach((d, i) => { map[d] = DRIVER_COLORS[i % DRIVER_COLORS.length] })
    return map
  }, [allDrivers])

  const maxLap = useMemo(() => {
    const laps = rows.map((r) => (r as LapRow).lap_number ?? 0)
    return laps.length ? Math.max(...laps) : 0
  }, [rows])

  // Compute each driver's state at this raceTime
  const driverStates = useMemo(() => {
    return allDrivers.map((drv) => {
      const timeline = timelines[drv] ?? []
      const fraction = getDriverFraction(timeline, raceTime)
      const entry = getCurrentEntry(timeline, raceTime)
      return {
        driver: drv,
        color: colorMap[drv],
        fraction,
        position: entry?.position ?? null,
        compound: entry?.compound ?? null,
        pitIn: entry?.pitIn ?? false,
        lap: entry?.lap ?? 0,
      }
    })
  }, [allDrivers, timelines, raceTime, colorMap])

  const leaderboard = useMemo(
    () => [...driverStates].sort((a, b) => (a.position ?? 99) - (b.position ?? 99)).slice(0, 10),
    [driverStates],
  )

  // Current lap shown = median lap across all drivers
  const currentLap = useMemo(() => {
    const laps = driverStates.map((d) => d.lap).filter((l) => l > 0)
    if (!laps.length) return 0
    laps.sort((a, b) => a - b)
    return laps[Math.floor(laps.length / 2)]
  }, [driverStates])

  const currentLaps = useMemo(
    () => Object.fromEntries(driverStates.filter((d) => d.lap > 0).map((d) => [d.driver, d.lap])),
    [driverStates],
  )

  const progressPct = maxRaceTime > 0 ? Math.min(100, (raceTime / maxRaceTime) * 100) : 0

  if (!rows.length) {
    return (
      <div className="replay-empty">
        <div className="replay-empty-icon">🏎</div>
        <p>Select a race to see the historical replay.</p>
        <p className="replay-empty-sub">Replay requires collected race data with lap timing.</p>
      </div>
    )
  }

  return (
    <div className="replay-root">
      <div className="replay-disclaimer">
        🔬 Historical replay generated from real lap timing data · Positions simulated from lap-by-lap timing
      </div>

      <div className="replay-body">
        {/* Track SVG */}
        <div className="replay-track-wrap">
          {geo ? (
            <svg
              viewBox={geo.viewBox}
              preserveAspectRatio="xMidYMid meet"
              className="replay-svg"
              style={{ width: '100%', height: '100%', maxHeight: 320 }}
            >
              <defs>
                <filter id="rdr-glow">
                  <feGaussianBlur stdDeviation="2.5" result="blur" />
                  <feMerge>
                    <feMergeNode in="blur" />
                    <feMergeNode in="SourceGraphic" />
                  </feMerge>
                </filter>
              </defs>
              {/* Track */}
              <path d={geo.pathD} fill="none" stroke="rgba(255,255,255,0.04)" strokeWidth={14} strokeLinecap="round" strokeLinejoin="round" />
              <path d={geo.pathD} fill="none" stroke="rgba(255,255,255,0.14)" strokeWidth={7} strokeLinecap="round" strokeLinejoin="round" />
              <path d={geo.pathD} fill="none" stroke="rgba(255,255,255,0.04)" strokeWidth={1.5} strokeLinecap="round" strokeLinejoin="round" strokeDasharray="6 5" />

              {/* S/F line */}
              {geo.pts[0] && (
                <rect x={geo.pts[0].x - 6} y={geo.pts[0].y - 3} width={12} height={5} fill="#fff" rx={1} opacity={0.7} />
              )}

              {/* Driver dots — all drivers spread around the circuit */}
              {driverStates.map(({ driver, color, fraction, pitIn }) => {
                const pt = getPointOnPath(geo.pts, fraction)
                return (
                  <g key={driver}>
                    {pitIn && (
                      <circle cx={pt.x} cy={pt.y} r={9} fill="none" stroke="#ffb700" strokeWidth={1.5} opacity={0.8} />
                    )}
                    <circle cx={pt.x} cy={pt.y} r={5} fill={color} filter="url(#rdr-glow)" />
                    <text
                      x={pt.x}
                      y={pt.y - 9}
                      textAnchor="middle"
                      fill={color}
                      fontSize={7}
                      fontWeight="bold"
                      style={{ paintOrder: 'stroke', stroke: '#080810', strokeWidth: 2.5 }}
                    >
                      {driver}
                    </text>
                  </g>
                )
              })}
            </svg>
          ) : (
            <div className="replay-no-map">
              <p>Circuit map unavailable — collect this session to enable track view.</p>
              <div className="replay-fallback-bars">
                {leaderboard.map(({ driver, color, position }) => (
                  <div key={driver} className="rfb-row">
                    <span className="rfb-pos">P{position ?? '?'}</span>
                    <span className="rfb-code" style={{ color }}>{driver}</span>
                    <div className="rfb-bar">
                      <div className="rfb-fill" style={{ width: `${Math.max(5, 100 - ((position ?? 10) - 1) * 5)}%`, background: color }} />
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Leaderboard */}
        <div className="replay-leaderboard">
          <div className="rbl-header">Lap {currentLap} / {maxLap}</div>
          {leaderboard.map(({ driver, color, position, compound, pitIn }) => (
            <div key={driver} className="rbl-row">
              <span className="rbl-pos">P{position ?? '?'}</span>
              <span className="rbl-dot" style={{ background: color }} />
              <span className="rbl-code">{driver}</span>
              {compound && (
                <span
                  className="rbl-compound"
                  style={{
                    background: COMPOUND_COLORS[compound] ?? '#6b7280',
                    color: compound === 'HARD' ? '#111' : '#fff',
                  }}
                >
                  {compound[0]}
                </span>
              )}
              {pitIn && <span className="rbl-pit">PIT</span>}
            </div>
          ))}
        </div>
      </div>

      <PitProbabilityPanel data={pitProbabilities} currentLaps={currentLaps} colors={colorMap} />

      {/* Progress bar */}
      <div className="replay-progress-wrap">
        <div className="replay-progress-bar">
          <div className="replay-progress-fill" style={{ width: `${progressPct.toFixed(1)}%` }} />
        </div>
        <input
          type="range"
          className="replay-scrubber"
          min={0}
          max={maxRaceTime}
          step={avgLapTime / 20}
          value={raceTime}
          onChange={(e) => { setRaceTime(Number(e.target.value)); setPlaying(false) }}
        />
      </div>

      {/* Controls */}
      <div className="replay-controls">
        <button className="ctrl-btn" onClick={() => setPlaying((p) => !p)}>
          {playing ? '⏸ Pause' : '▶ Play'}
        </button>
        <button className="ctrl-btn ghost" onClick={() => { setRaceTime(0); setPlaying(false) }}>
          ↺ Reset
        </button>
        <label className="ctrl-label">
          Speed
          <select className="ctrl-select" value={speed} onChange={(e) => setSpeed(Number(e.target.value))}>
            {[0.25, 0.5, 1, 2, 5, 10].map((s) => <option key={s} value={s}>×{s}</option>)}
          </select>
        </label>
        <span className="replay-lap-indicator">Lap {currentLap} / {maxLap}</span>
      </div>
    </div>
  )
}
