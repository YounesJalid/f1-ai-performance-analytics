import type { CircuitCorner } from '../api'

// ─── types ────────────────────────────────────────────────────────────────────
type Corner = CircuitCorner

export interface Pt { x: number; y: number }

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
