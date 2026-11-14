import { useMemo } from 'react'
import type { CircuitInfo, CircuitMapResponse, TelemetryFrame } from '../api'

// ─── types ────────────────────────────────────────────────────────────────────
interface Corner {
  Number?: number
  X?: number
  Y?: number
  Letter?: string
  Angle?: number
  Distance?: number
}

interface Pt { x: number; y: number }

// ─── geometry ─────────────────────────────────────────────────────────────────
export function buildCircuitGeometry(corners: Corner[], rotation?: number | null) {
  if (!corners.length) return null
  const pts = corners
    .filter((c) => c.X != null && c.Y != null)
    .map((c) => ({ x: c.X!, y: c.Y! }))
  if (!pts.length) return null

  // Apply rotation if provided (FastF1 circuit rotation in degrees)
  const rotRad = rotation != null ? (rotation * Math.PI) / 180 : 0
  const rotated = pts.map((p) => ({
    x: p.x * Math.cos(rotRad) - p.y * Math.sin(rotRad),
    y: p.x * Math.sin(rotRad) + p.y * Math.cos(rotRad),
  }))

  const minX = Math.min(...rotated.map((p) => p.x))
  const maxX = Math.max(...rotated.map((p) => p.x))
  const minY = Math.min(...rotated.map((p) => p.y))
  const maxY = Math.max(...rotated.map((p) => p.y))
  const rangeX = maxX - minX || 1
  const rangeY = maxY - minY || 1

  const PADDING = 30
  const VW = 500
  const VH = 340

  const scaleX = (VW - PADDING * 2) / rangeX
  const scaleY = (VH - PADDING * 2) / rangeY
  const scale = Math.min(scaleX, scaleY)

  // Center the track
  const offsetX = PADDING + ((VW - PADDING * 2) - rangeX * scale) / 2
  const offsetY = PADDING + ((VH - PADDING * 2) - rangeY * scale) / 2

  const normalized: Pt[] = rotated.map((p) => ({
    x: offsetX + (p.x - minX) * scale,
    y: VH - (offsetY + (p.y - minY) * scale),  // flip Y axis
  }))

  // Close the track loop
  const closed = [...normalized, normalized[0]]

  return {
    pts: normalized,
    pathD: closed.map((p, i) => `${i === 0 ? 'M' : 'L'} ${p.x.toFixed(1)} ${p.y.toFixed(1)}`).join(' ') + ' Z',
    viewBox: `0 0 ${VW} ${VH}`,
    VW,
    VH,
    minX, maxX, minY, maxY, scale, offsetX, offsetY, rotRad,
  }
}

function getPointAtFraction(pts: Pt[], fraction: number): Pt {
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

function fmtTime(s: number | null | undefined) {
  if (!s || !Number.isFinite(s)) return '—'
  const m = Math.floor(s / 60)
  const sec = (s % 60).toFixed(3)
  return m > 0 ? `${m}:${sec.padStart(6, '0')}` : `${sec}s`
}

// ─── main component ───────────────────────────────────────────────────────────
export function CircuitMap({
  circuit,
  circuitMap,
  frame,
  telemetryAvailable,
  lapTime,
}: {
  circuit: CircuitInfo | null
  circuitMap: CircuitMapResponse | null
  frame?: TelemetryFrame
  telemetryAvailable: boolean
  lapTime?: number | null
}) {
  const geo = useMemo(
    () =>
      circuitMap?.corners?.length
        ? buildCircuitGeometry(circuitMap.corners as any, circuitMap.rotation)
        : null,
    [circuitMap],
  )

  if (!geo) {
    return (
      <div className="circuit-unavailable">
        <div className="circuit-unavailable-icon">🏁</div>
        <div className="circuit-unavailable-text">
          {circuitMap?.message ?? 'Circuit map requires FastF1 data. Collect this session to enable.'}
        </div>
        {circuit && (
          <div className="circuit-meta">
            <span>{circuit.circuit_name}</span>
            {circuit.country && <span> · {circuit.country}</span>}
          </div>
        )}
      </div>
    )
  }

  const fraction = frame?.distance_fraction ?? 0
  const driverPt = getPointAtFraction(geo.pts, fraction)
  const drs = frame?.drs != null && frame.drs >= 10
  const speed = frame?.speed ?? null
  const distance = frame?.distance ?? null
  const totalDist = frame?.distance_total ?? null

  // Sector coloring: approx 0-33% S1, 33-66% S2, 66-100% S3
  const sectorColors = ['#e10600', '#ffd700', '#00d2ff']
  const sectorIdx = Math.floor(fraction * 3)
  const dotColor = drs ? '#00ff88' : sectorColors[Math.min(sectorIdx, 2)]

  // DRS zones (approximate: 10–20% and 60–70% of lap by default)
  // const drsZones = [[0.10, 0.20], [0.60, 0.70]]

  return (
    <div className="circuit-card">
      {/* SVG track */}
      <div className="circuit-svg-wrap">
        <svg
          viewBox={geo.viewBox}
          preserveAspectRatio="xMidYMid meet"
          className="circuit-svg"
          style={{ width: '100%', height: '100%' }}
        >
          <defs>
            <filter id="glow">
              <feGaussianBlur stdDeviation="3" result="coloredBlur" />
              <feMerge>
                <feMergeNode in="coloredBlur" />
                <feMergeNode in="SourceGraphic" />
              </feMerge>
            </filter>
            {/* DRS zone gradient */}
            <marker id="arrow" markerWidth="4" markerHeight="4" refX="2" refY="2" orient="auto">
              <path d="M0,0 L0,4 L4,2 z" fill="#00ff88" />
            </marker>
          </defs>

          {/* Track shadow */}
          <path d={geo.pathD} fill="none" stroke="rgba(255,255,255,0.04)" strokeWidth={16} strokeLinecap="round" strokeLinejoin="round" />
          {/* Track surface */}
          <path d={geo.pathD} fill="none" stroke="rgba(255,255,255,0.15)" strokeWidth={8} strokeLinecap="round" strokeLinejoin="round" />
          {/* Track center line */}
          <path d={geo.pathD} fill="none" stroke="rgba(255,255,255,0.06)" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" strokeDasharray="6 4" />

          {/* Corner markers */}
          {geo.pts.map((p, i) => (
            <circle key={i} cx={p.x} cy={p.y} r={2.5} fill="rgba(255,255,255,0.12)" />
          ))}

          {/* Start/Finish marker */}
          {geo.pts[0] && (
            <g>
              <rect x={geo.pts[0].x - 6} y={geo.pts[0].y - 2} width={12} height={4} fill="#fff" rx={1} opacity={0.8} />
              <text x={geo.pts[0].x} y={geo.pts[0].y - 6} textAnchor="middle" fill="rgba(255,255,255,0.5)" fontSize={7}>S/F</text>
            </g>
          )}

          {/* Driver dot (only when telemetry running) */}
          {telemetryAvailable && (
            <g>
              {/* Glow ring */}
              <circle cx={driverPt.x} cy={driverPt.y} r={10} fill="none" stroke={dotColor} strokeWidth={1.5} opacity={0.4} />
              {/* Main dot */}
              <circle cx={driverPt.x} cy={driverPt.y} r={6} fill={dotColor} filter="url(#glow)" />
              {/* DRS indicator */}
              {drs && (
                <text x={driverPt.x} y={driverPt.y - 14} textAnchor="middle" fill="#00ff88" fontSize={7} fontWeight="bold">DRS</text>
              )}
            </g>
          )}
        </svg>
      </div>

      {/* Overlay metrics */}
      <div className="circuit-overlay">
        <div className="circuit-overlay-row">
          <div className="circuit-stat">
            <span className="cs-label">Speed</span>
            <span className="cs-value" style={{ color: '#00d2ff' }}>
              {speed != null ? `${Math.round(speed)} km/h` : '—'}
            </span>
          </div>
          <div className="circuit-stat">
            <span className="cs-label">Lap Time</span>
            <span className="cs-value">{fmtTime(lapTime)}</span>
          </div>
          <div className="circuit-stat">
            <span className="cs-label">Distance</span>
            <span className="cs-value" style={{ color: '#00ff88' }}>
              {distance != null
                ? `${(distance / 1000).toFixed(2)} km`
                : '—'}
            </span>
          </div>
          <div className="circuit-stat">
            <span className="cs-label">DRS</span>
            <span className="cs-value" style={{ color: drs ? '#00ff88' : '#4b5568' }}>
              {drs ? '● OPEN' : '○ CLOSED'}
            </span>
          </div>
        </div>

        {/* Distance progress bar */}
        {telemetryAvailable && totalDist && (
          <div className="dist-progress-bar">
            <div className="dist-progress-fill" style={{ width: `${Math.min(100, fraction * 100).toFixed(1)}%` }} />
          </div>
        )}
      </div>

      {/* Circuit info footer */}
      {circuit && (
        <div className="circuit-footer">
          <span className="circuit-name">{circuit.circuit_name ?? '—'}</span>
          {circuit.country && <span className="circuit-country">{circuit.country}</span>}
          {circuit.circuit_length_km && (
            <span className="circuit-len">{circuit.circuit_length_km.toFixed(3)} km</span>
          )}
          {!telemetryAvailable && (
            <span className="circuit-note">Collect session to enable live position replay</span>
          )}
        </div>
      )}
    </div>
  )
}
