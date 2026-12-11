import { useRef } from 'react'
import {
  AreaChart, Area, LineChart, Line, XAxis, YAxis, CartesianGrid,
  Tooltip, ResponsiveContainer, ReferenceLine,
} from 'recharts'
import type { TelemetryFrame, TelemetryResponse } from '../api'

// ─── tooltip ─────────────────────────────────────────────────────────────────
const TelTip = ({
  active, payload, label,
}: {
  active?: boolean
  payload?: { color: string; name: string; value: number | null }[]
  label?: number
}) => {
  if (!active || !payload?.length) return null
  return (
    <div className="chart-tooltip">
      <span className="tooltip-label">{typeof label === 'number' ? `${(label / 1000).toFixed(2)} km` : label}</span>
      {payload.filter((p) => p.value != null).map((p) => (
        <div key={p.name} className="tooltip-row">
          <span className="tooltip-dot" style={{ background: p.color }} />
          <span>{p.name}</span>
          <strong>{typeof p.value === 'number' ? p.value.toFixed(1) : p.value}</strong>
        </div>
      ))}
    </div>
  )
}

// ─── numeric helpers ─────────────────────────────────────────────────────────
type NumericChannel = 'speed' | 'throttle' | 'brake_pct' | 'rpm'
const channel = (frames: TelemetryFrame[], key: NumericChannel): number[] =>
  frames.map((f) => f[key]).filter((v): v is number => v != null)
const mean = (vals: number[]) => (vals.length ? vals.reduce((a, b) => a + b, 0) / vals.length : 0)

type Html2Canvas = (el: HTMLElement, opts: object) => Promise<HTMLCanvasElement>
const pageWindow = window as Window & { html2canvas?: Html2Canvas }

// ─── DRS strip ────────────────────────────────────────────────────────────────
function DRSStrip({ frames }: { frames: TelemetryFrame[] }) {
  if (!frames.length) return null
  const maxDist = frames.at(-1)?.distance ?? 1
  return (
    <div className="drs-strip-wrap">
      <span className="drs-label">DRS</span>
      <div className="drs-strip">
        {frames.map((f, i) => {
          const pct = ((f.distance ?? 0) / maxDist) * 100
          const open = (f.drs ?? 0) >= 10
          return open ? (
            <div
              key={i}
              className="drs-zone"
              style={{ left: `${pct.toFixed(1)}%`, width: '0.4%' }}
            />
          ) : null
        })}
      </div>
      <span className="drs-legend-open">■ OPEN</span>
    </div>
  )
}

// ─── shared chart props ───────────────────────────────────────────────────────
const AXIS_STYLE = { fill: '#6b7280', fontSize: 10 }
const GRID_STYLE = { strokeDasharray: '3 3', stroke: 'rgba(255,255,255,0.04)' }
const MARGIN = { top: 6, right: 8, bottom: 16, left: 0 }

// ─── main component ───────────────────────────────────────────────────────────
export function TelemetryCharts({
  telemetry,
  comparison,
  driverA,
  driverB,
}: {
  telemetry: TelemetryResponse | null
  comparison?: TelemetryResponse | null
  driverA: string
  driverB?: string
}) {
  const chartRef = useRef<HTMLDivElement>(null)

  if (!telemetry?.frames.length) {
    return (
      <div className="tel-empty">
        <div className="tel-empty-icon">📡</div>
        <p>No telemetry available for this driver/lap.</p>
        <p className="tel-empty-sub">Collect this session to enable telemetry replay.</p>
      </div>
    )
  }

  const frames = telemetry.frames
  const compFrames = comparison?.frames ?? []

  // Merge primary and comparison by distance index for delta chart
  const mergedFrames = frames.map((f, i) => {
    const cf = compFrames[Math.round((i / frames.length) * compFrames.length)] ?? null
    return {
      ...f,
      [`speed_${driverB ?? 'B'}`]: cf?.speed ?? null,
      speedDelta: cf != null && f.speed != null && cf.speed != null ? f.speed - cf.speed : null,
    }
  })

  async function exportPNG() {
    const el = chartRef.current
    if (!el) return
    // Use dynamic script injection for html2canvas (no npm dep needed)
    const loadH2C = (): Promise<Html2Canvas> =>
      new Promise((resolve, reject) => {
        if (pageWindow.html2canvas) { resolve(pageWindow.html2canvas); return }
        const s = document.createElement('script')
        s.src = 'https://cdnjs.cloudflare.com/ajax/libs/html2canvas/1.4.1/html2canvas.min.js'
        s.onload = () => (pageWindow.html2canvas ? resolve(pageWindow.html2canvas) : reject(new Error('html2canvas missing')))
        s.onerror = reject
        document.head.appendChild(s)
      })
    try {
      const h2c = await loadH2C()
      const canvas = await h2c(el, { backgroundColor: '#0d0d1a', scale: 2 })
      const link = document.createElement('a')
      link.download = `telemetry_${driverA}_${Date.now()}.png`
      link.href = canvas.toDataURL('image/png')
      link.click()
    } catch {
      alert('PNG export failed — check network connectivity.')
    }
  }

  return (
    <div className="tel-charts-grid" ref={chartRef}>
      <div style={{ display: 'flex', justifyContent: 'flex-end', marginBottom: 4 }}>
        <button className="btn-ghost btn-sm" onClick={exportPNG} title="Export chart as PNG">
          ⬇ Export PNG
        </button>
      </div>

      {/* ── Speed ── */}
      <div className="tel-chart-block">
        <div className="tel-chart-title-row">
          <span>Speed <span className="tel-unit">km/h</span></span>
          <div className="tel-chart-stats">
            {(() => {
              const vals = channel(frames, 'speed')
              if (!vals.length) return null
              const mn = Math.min(...vals), mx = Math.max(...vals), av = mean(vals)
              return <><span className="tel-stat">Min <strong style={{color:'#00d2ff'}}>{mn.toFixed(0)} km/h</strong></span>
                <span className="tel-stat">Max <strong style={{color:'#00d2ff'}}>{mx.toFixed(0)} km/h</strong></span>
                <span className="tel-stat">Avg <strong style={{color:'#00d2ff'}}>{av.toFixed(0)} km/h</strong></span></>
            })()}
          </div>
        </div>
        <ResponsiveContainer width="100%" height={140}>
          <AreaChart data={mergedFrames} margin={MARGIN}>
            <defs>
              <linearGradient id="speedGrad" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#00d2ff" stopOpacity={0.25} />
                <stop offset="95%" stopColor="#00d2ff" stopOpacity={0} />
              </linearGradient>
              {compFrames.length > 0 && (
                <linearGradient id="speedGradB" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#ffb700" stopOpacity={0.15} />
                  <stop offset="95%" stopColor="#ffb700" stopOpacity={0} />
                </linearGradient>
              )}
            </defs>
            <CartesianGrid {...GRID_STYLE} />
            <XAxis dataKey="distance" tick={AXIS_STYLE} tickFormatter={(v) => `${(v / 1000).toFixed(1)}km`} minTickGap={80} />
            <YAxis width={36} tick={AXIS_STYLE} unit="" domain={[0, 380]} />
            <Tooltip content={<TelTip />} />
            <Area isAnimationActive={false} type="monotone" dataKey="speed" name={`${driverA} (km/h)`} stroke="#00d2ff" fill="url(#speedGrad)" strokeWidth={2} dot={false} connectNulls />
            {compFrames.length > 0 && (
              <Area isAnimationActive={false} type="monotone" dataKey={`speed_${driverB}`} name={`${driverB ?? 'B'} (km/h)`} stroke="#ffb700" fill="url(#speedGradB)" strokeWidth={1.5} dot={false} connectNulls strokeDasharray="4 2" />
            )}
          </AreaChart>
        </ResponsiveContainer>
      </div>

      {/* ── Throttle & Brake ── */}
      <div className="tel-chart-block">
        <div className="tel-chart-title-row">
          <span>Throttle <span className="tel-unit">%</span> / Brake</span>
          <div className="tel-chart-stats">
            {(() => {
              const tAvg = mean(channel(frames, 'throttle'))
              const bAvg = mean(channel(frames, 'brake_pct'))
              return <><span className="tel-stat">Throttle avg <strong style={{color:'#00ff88'}}>{tAvg.toFixed(0)}%</strong></span>
                <span className="tel-stat">Brake avg <strong style={{color:'#e10600'}}>{bAvg.toFixed(0)}%</strong></span></>
            })()}
          </div>
        </div>
        <ResponsiveContainer width="100%" height={100}>
          <AreaChart data={frames} margin={MARGIN}>
            <defs>
              <linearGradient id="thrGrad" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#00ff88" stopOpacity={0.3} />
                <stop offset="95%" stopColor="#00ff88" stopOpacity={0} />
              </linearGradient>
              <linearGradient id="brakeGrad" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#e10600" stopOpacity={0.3} />
                <stop offset="95%" stopColor="#e10600" stopOpacity={0} />
              </linearGradient>
            </defs>
            <CartesianGrid {...GRID_STYLE} />
            <XAxis dataKey="distance" tick={AXIS_STYLE} tickFormatter={(v) => `${(v / 1000).toFixed(1)}km`} minTickGap={80} />
            <YAxis width={36} tick={AXIS_STYLE} domain={[0, 110]} unit="%" />
            <Tooltip content={<TelTip />} />
            <Area isAnimationActive={false} type="monotone" dataKey="throttle" name="Throttle %" stroke="#00ff88" fill="url(#thrGrad)" strokeWidth={1.5} dot={false} connectNulls />
            <Area isAnimationActive={false} type="monotone" dataKey="brake_pct" name="Brake %" stroke="#e10600" fill="url(#brakeGrad)" strokeWidth={1.5} dot={false} connectNulls />
          </AreaChart>
        </ResponsiveContainer>
      </div>

      {/* ── RPM ── */}
      <div className="tel-chart-block">
                <div className="tel-chart-title-row">
          <span>Engine RPM</span>
          <div className="tel-chart-stats">
            {(() => {
              const vals = channel(frames, 'rpm')
              if (!vals.length) return null
              const mn = Math.min(...vals), mx = Math.max(...vals), av = mean(vals)
              return <><span className="tel-stat">Min <strong style={{color:'#ffb700'}}>{mn.toFixed(0)}</strong></span>
                <span className="tel-stat">Max <strong style={{color:'#ffb700'}}>{mx.toFixed(0)}</strong></span>
                <span className="tel-stat">Avg <strong style={{color:'#ffb700'}}>{av.toFixed(0)}</strong></span></>
            })()}
          </div>
        </div>
        <ResponsiveContainer width="100%" height={100}>
          <AreaChart data={frames} margin={MARGIN}>
            <defs>
              <linearGradient id="rpmGrad" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%" stopColor="#ffb700" stopOpacity={0.25} />
                <stop offset="95%" stopColor="#ffb700" stopOpacity={0} />
              </linearGradient>
            </defs>
            <CartesianGrid {...GRID_STYLE} />
            <XAxis dataKey="distance" tick={AXIS_STYLE} tickFormatter={(v) => `${(v / 1000).toFixed(1)}km`} minTickGap={80} />
            <YAxis width={36} tick={AXIS_STYLE} tickFormatter={(v) => `${(v / 1000).toFixed(0)}k`} domain={[0, 16000]} />
            <Tooltip content={<TelTip />} />
            <Area isAnimationActive={false} type="monotone" dataKey="rpm" name="RPM" stroke="#ffb700" fill="url(#rpmGrad)" strokeWidth={1.5} dot={false} connectNulls />
          </AreaChart>
        </ResponsiveContainer>
      </div>

      {/* ── Gear ── */}
      <div className="tel-chart-block">
        <div className="tel-chart-title">Gear <span className="tel-unit">1–8</span></div>
        <ResponsiveContainer width="100%" height={90}>
          <LineChart data={frames} margin={MARGIN}>
            <CartesianGrid {...GRID_STYLE} />
            <XAxis dataKey="distance" tick={AXIS_STYLE} tickFormatter={(v) => `${(v / 1000).toFixed(1)}km`} minTickGap={80} />
            <YAxis width={28} tick={AXIS_STYLE} domain={[1, 8]} ticks={[1, 2, 3, 4, 5, 6, 7, 8]} />
            <Tooltip content={<TelTip />} />
            <Line isAnimationActive={false} type="stepAfter" dataKey="n_gear" name="Gear" stroke="#b784ff" strokeWidth={1.5} dot={false} connectNulls />
          </LineChart>
        </ResponsiveContainer>
      </div>

      {/* ── DRS strip ── */}
      <DRSStrip frames={frames} />

      {/* ── Speed delta (only when comparison loaded) ── */}
      {compFrames.length > 0 && (
        <div className="tel-chart-block">
          <div className="tel-chart-title">Speed Delta <span className="tel-unit">{driverA} vs {driverB ?? 'B'} (km/h)</span></div>
          <ResponsiveContainer width="100%" height={90}>
            <AreaChart data={mergedFrames} margin={MARGIN}>
              <defs>
                <linearGradient id="deltaGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor="#b784ff" stopOpacity={0.2} />
                  <stop offset="95%" stopColor="#b784ff" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid {...GRID_STYLE} />
              <XAxis dataKey="distance" tick={AXIS_STYLE} tickFormatter={(v) => `${(v / 1000).toFixed(1)}km`} minTickGap={80} />
              <YAxis width={36} tick={AXIS_STYLE} unit="" />
              <Tooltip content={<TelTip />} />
              <ReferenceLine y={0} stroke="rgba(255,255,255,0.2)" />
              <Area isAnimationActive={false} type="monotone" dataKey="speedDelta" name="Δ Speed (km/h)" stroke="#b784ff" fill="url(#deltaGrad)" strokeWidth={1.5} dot={false} connectNulls />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      )}

      {telemetry.lap_time_seconds != null && (
        <div className="tel-meta-row">
          <span className="tel-meta-item">
            Lap time: <strong>{(() => {
              const s = telemetry.lap_time_seconds!
              const m = Math.floor(s / 60)
              return m > 0 ? `${m}:${(s % 60).toFixed(3).padStart(6, '0')}` : `${s.toFixed(3)}s`
            })()}</strong>
          </span>
          {telemetry.driver_code && (
            <span className="tel-meta-item">Driver: <strong>{telemetry.driver_code}</strong></span>
          )}
          {telemetry.lap_number && (
            <span className="tel-meta-item">Lap: <strong>{telemetry.lap_number}</strong></span>
          )}
        </div>
      )}
    </div>
  )
}
