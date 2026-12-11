import { useState, useMemo } from 'react'
import {
  LineChart, Line, AreaChart, Area, XAxis, YAxis, CartesianGrid,
  Tooltip, Legend, ResponsiveContainer, ReferenceLine,
} from 'recharts'
import type { Lap, RaceSequenceResponse } from '../api'
import { EmptyState } from './ui'
import { TyreStrategy } from './TyreStrategy'

// ─── Color palette for up to 20 drivers ──────────────────────────────────────
const DRIVER_COLORS: string[] = [
  '#e10600','#00d2ff','#ffb700','#00ff88','#b784ff',
  '#ff6b35','#56f0ff','#ff4fbf','#a3e635','#f59e0b',
  '#818cf8','#34d399','#fb7185','#38bdf8','#a78bfa',
  '#fbbf24','#f87171','#4ade80','#60a5fa','#e879f9',
]


const VIEWS = [
  'position evolution',
  'all drivers positions',
  'gap to leader',
  'lap times',
  'tyre stints',
  'pit stops',
  'sector comparison',
] as const
type SeqView = (typeof VIEWS)[number]


const SEQ_TOOLTIP = ({
  active, payload, label,
}: {
  active?: boolean
  payload?: { color: string; name: string; value: number | null }[]
  label?: string | number
}) => {
  if (!active || !payload?.length) return null
  const valid = payload.filter((p) => p.value != null)
  return (
    <div className="chart-tooltip">
      <span className="tooltip-label">Lap {label}</span>
      {valid.map((p) => (
        <div key={p.name} className="tooltip-row">
          <span className="tooltip-dot" style={{ background: p.color }} />
          <span>{p.name}</span>
          <strong>{typeof p.value === 'number' ? p.value.toFixed(2) : '—'}</strong>
        </div>
      ))}
    </div>
  )
}

export function RaceSequencePanel({
  sequence,
  laps,
  driverCode,
}: {
  sequence: RaceSequenceResponse | null
  laps: Lap[]
  driverCode: string
}) {
  const [view, setView] = useState<SeqView>('position evolution')
  const rows = useMemo(() => sequence?.rows ?? [], [sequence])

  // All unique drivers in this dataset
  const allDrivers = useMemo(
    () => [...new Set(rows.map((r) => r.driver_code).filter(Boolean))].sort(),
    [rows],
  )

  const colorMap = useMemo(() => {
    const map: Record<string, string> = {}
    allDrivers.forEach((d, i) => { map[d] = DRIVER_COLORS[i % DRIVER_COLORS.length] })
    return map
  }, [allDrivers])

  const driverRows = rows.filter((r) => r.driver_code === driverCode && r.lap_number != null)
  const pitRows = driverRows.filter((r) => r.pit_in || r.pit_out)
  const pitLaps = pitRows.map((r) => r.lap_number).filter((l): l is number => l != null)

  // Per-driver chart data map for multi-driver view
  const byDriver = useMemo(() => {
    const map: Record<string, Record<number, { position: number | null; gap: number | null; lapTime: number | null; compound: string | null }>> = {}
    for (const r of rows) {
      if (!r.driver_code || r.lap_number == null) continue
      if (!map[r.driver_code]) map[r.driver_code] = {}
      map[r.driver_code][r.lap_number] = {
        position: r.position ?? null,
        gap: typeof r.gap_to_leader === 'number' ? r.gap_to_leader : null,
        lapTime: r.lap_time_seconds ?? null,
        compound: r.compound ?? null,
      }
    }
    return map
  }, [rows])

  const maxLap = useMemo(() => {
    const laps = rows.map((r) => r.lap_number).filter((l): l is number => l != null)
    return laps.length ? Math.max(...laps) : 0
  }, [rows])

  const allLaps = useMemo(() => Array.from({ length: maxLap }, (_, i) => i + 1), [maxLap])

  // Flat chart data per lap for single driver
  const singleDriverData = driverRows.map((r) => ({
    lap: r.lap_number,
    position: r.position ?? null,
    gap: typeof r.gap_to_leader === 'number' ? r.gap_to_leader : null,
    lapTime: r.lap_time_seconds ?? null,
    s1: r.sector1_seconds ?? null,
    s2: r.sector2_seconds ?? null,
    s3: r.sector3_seconds ?? null,
  }))

  // Multi-driver position data: array of { lap, DRV: pos, ... }
  const multiPosData = useMemo(() => {
    return allLaps.map((lap) => {
      const point: Record<string, number | null> = { lap }
      for (const drv of allDrivers) {
        point[drv] = byDriver[drv]?.[lap]?.position ?? null
      }
      return point
    })
  }, [allLaps, allDrivers, byDriver])

  return (
    <div className="sequence-wrap">
      {/* Tab bar */}
      <div className="sequence-tabs">
        {VIEWS.map((v) => (
          <button
            key={v}
            className={`seq-tab${view === v ? ' active' : ''}`}
            onClick={() => setView(v)}
          >
            {v}
          </button>
        ))}
      </div>

      {/* ── Position Evolution (single driver) ── */}
      {view === 'position evolution' && (
        <div className="chart-block">
          <div className="chart-row-header">
            <span className="chart-title">Position per Lap — <strong>{driverCode}</strong></span>
            <div className="chart-pit-legend">
              <span className="pit-legend-dot" />
              <span>Pit stop</span>
            </div>
          </div>
          {singleDriverData.length ? (
            <ResponsiveContainer width="100%" height={220}>
              <LineChart data={singleDriverData} margin={{ top: 8, right: 12, bottom: 20, left: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.04)" />
                <XAxis dataKey="lap" tick={{ fill: '#6b7280', fontSize: 10 }} label={{ value: 'Lap', position: 'insideBottom', fill: '#6b7280', fontSize: 10, dy: 12 }} />
                <YAxis reversed domain={[1, 20]} width={28} tick={{ fill: '#6b7280', fontSize: 10 }} label={{ value: 'P', angle: -90, position: 'insideLeft', fill: '#6b7280', fontSize: 10 }} />
                <Tooltip content={<SEQ_TOOLTIP />} />
                {pitLaps.map((l) => (
                  <ReferenceLine key={l} x={l} stroke="#ffb700" strokeWidth={1.5} strokeDasharray="3 3"
                    label={{ value: 'PIT', fill: '#ffb700', fontSize: 8, position: 'top' }} />
                ))}
                <Line isAnimationActive={false} type="monotone" dataKey="position" name="Position" stroke={colorMap[driverCode] ?? '#e10600'}
                  strokeWidth={2.5} dot={false} activeDot={{ r: 4 }} connectNulls />
              </LineChart>
            </ResponsiveContainer>
          ) : <EmptyState title="No position data" detail="Position data unavailable for this driver." />}
        </div>
      )}

      {/* ── All Drivers Position Evolution ── */}
      {view === 'all drivers positions' && (
        <div className="chart-block">
          <div className="chart-title">Position Evolution — All Drivers</div>
          {multiPosData.length ? (
            <>
              <ResponsiveContainer width="100%" height={300}>
                <LineChart data={multiPosData} margin={{ top: 8, right: 12, bottom: 20, left: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.04)" />
                  <XAxis dataKey="lap" tick={{ fill: '#6b7280', fontSize: 10 }} label={{ value: 'Lap', position: 'insideBottom', fill: '#6b7280', fontSize: 10, dy: 12 }} />
                  <YAxis reversed domain={[1, 20]} width={28} tick={{ fill: '#6b7280', fontSize: 10 }} />
                  <Tooltip content={<SEQ_TOOLTIP />} />
                  {allDrivers.map((drv) => (
                    <Line isAnimationActive={false}
                      key={drv}
                      type="monotone"
                      dataKey={drv}
                      name={drv}
                      stroke={colorMap[drv]}
                      strokeWidth={drv === driverCode ? 3 : 1.5}
                      dot={false}
                      connectNulls
                      opacity={drv === driverCode ? 1 : 0.55}
                    />
                  ))}
                </LineChart>
              </ResponsiveContainer>
              {/* Driver legend strip */}
              <div className="driver-color-legend">
                {allDrivers.map((drv) => (
                  <span key={drv} className="dcl-item">
                    <span className="dcl-dot" style={{ background: colorMap[drv] }} />
                    <span className={drv === driverCode ? 'dcl-name active' : 'dcl-name'}>{drv}</span>
                  </span>
                ))}
              </div>
            </>
          ) : <EmptyState title="No data" detail="Race sequence not loaded." />}
        </div>
      )}

      {/* ── Gap to Leader ── */}
      {view === 'gap to leader' && (
        <div className="chart-block">
          <div className="chart-title">Gap to Leader (s) — cumulative real race time delta</div>
          {singleDriverData.length ? (
            <ResponsiveContainer width="100%" height={220}>
              <AreaChart data={singleDriverData} margin={{ top: 8, right: 12, bottom: 20, left: 0 }}>
                <defs>
                  <linearGradient id="gapGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#b784ff" stopOpacity={0.3} />
                    <stop offset="95%" stopColor="#b784ff" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.04)" />
                <XAxis dataKey="lap" tick={{ fill: '#6b7280', fontSize: 10 }} label={{ value: 'Lap', position: 'insideBottom', fill: '#6b7280', fontSize: 10, dy: 12 }} />
                <YAxis width={44} tick={{ fill: '#6b7280', fontSize: 10 }} unit="s" />
                <Tooltip content={<SEQ_TOOLTIP />} />
                {pitLaps.map((l) => (
                  <ReferenceLine key={l} x={l} stroke="#ffb700" strokeDasharray="3 3"
                    label={{ value: 'PIT', fill: '#ffb700', fontSize: 8, position: 'top' }} />
                ))}
                <Area isAnimationActive={false} type="monotone" dataKey="gap" name="Gap (s)" stroke="#b784ff"
                  fill="url(#gapGrad)" strokeWidth={2} dot={false} connectNulls />
              </AreaChart>
            </ResponsiveContainer>
          ) : <EmptyState title="No gap data" detail="Gap to leader unavailable." />}
          <p className="source-note">Gap = cumulative lap-time delta vs leader. Real cumulative race gap (not per-lap).</p>
        </div>
      )}

      {/* ── Lap Times ── */}
      {view === 'lap times' && (
        <div className="chart-block">
          <div className="chart-title">Lap Times (s) — {driverCode}</div>
          {singleDriverData.length ? (
            <ResponsiveContainer width="100%" height={220}>
              <LineChart data={singleDriverData} margin={{ top: 8, right: 12, bottom: 20, left: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.04)" />
                <XAxis dataKey="lap" tick={{ fill: '#6b7280', fontSize: 10 }} label={{ value: 'Lap', position: 'insideBottom', fill: '#6b7280', fontSize: 10, dy: 12 }} />
                <YAxis width={44} domain={['auto', 'auto']} tick={{ fill: '#6b7280', fontSize: 10 }} unit="s" />
                <Tooltip content={<SEQ_TOOLTIP />} />
                {pitLaps.map((l) => (
                  <ReferenceLine key={l} x={l} stroke="#ffb700" strokeDasharray="3 3"
                    label={{ value: 'PIT', fill: '#ffb700', fontSize: 8, position: 'top' }} />
                ))}
                <Line isAnimationActive={false} type="monotone" dataKey="lapTime" name="Lap Time (s)" stroke="#00d2ff"
                  strokeWidth={2} dot={false} connectNulls activeDot={{ r: 4 }} />
              </LineChart>
            </ResponsiveContainer>
          ) : <EmptyState title="No lap time data" detail="Lap time data unavailable." />}
        </div>
      )}

      {/* ── Tyre Stints ── */}
      {view === 'tyre stints' && <TyreStrategy laps={laps} />}

      {/* ── Pit Stops ── */}
      {view === 'pit stops' && (
        pitRows.length ? (
          <div className="pit-list">
            {pitRows.map((r, i) => (
              <div key={`${r.driver_code}-${r.lap_number}-${i}`} className="pit-row">
                <span className="pit-lap">Lap {r.lap_number}</span>
                <span className={`pit-action ${r.pit_in ? 'pit-in' : 'pit-out'}`}>
                  {r.pit_in ? '⬇ PIT IN' : '⬆ PIT OUT'}
                </span>
                {r.compound ? (
                  <span className={`compound-badge compound-${r.compound.toLowerCase()}`}>{r.compound}</span>
                ) : null}
              </div>
            ))}
          </div>
        ) : <EmptyState title="No pit stop markers" detail="No pit in/out markers available for this driver." />
      )}

      {/* ── Sector Comparison ── */}
      {view === 'sector comparison' && (
        <div className="chart-block">
          <div className="chart-title">Sector Times (s) — {driverCode}</div>
          {singleDriverData.some((d) => d.s1 || d.s2 || d.s3) ? (
            <>
              <ResponsiveContainer width="100%" height={220}>
                <LineChart data={singleDriverData} margin={{ top: 8, right: 12, bottom: 20, left: 0 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.04)" />
                  <XAxis dataKey="lap" tick={{ fill: '#6b7280', fontSize: 10 }} label={{ value: 'Lap', position: 'insideBottom', fill: '#6b7280', fontSize: 10, dy: 12 }} />
                  <YAxis width={44} domain={['auto', 'auto']} tick={{ fill: '#6b7280', fontSize: 10 }} unit="s" />
                  <Tooltip content={<SEQ_TOOLTIP />} />
                  {pitLaps.map((l) => (
                    <ReferenceLine key={l} x={l} stroke="#ffb700" strokeDasharray="3 3" />
                  ))}
                  <Legend wrapperStyle={{ fontSize: 11, color: '#8b9bb4' }} />
                  <Line isAnimationActive={false} type="monotone" dataKey="s1" name="S1" stroke="#e10600" strokeWidth={1.5} dot={false} connectNulls />
                  <Line isAnimationActive={false} type="monotone" dataKey="s2" name="S2" stroke="#ffb700" strokeWidth={1.5} dot={false} connectNulls />
                  <Line isAnimationActive={false} type="monotone" dataKey="s3" name="S3" stroke="#00d2ff" strokeWidth={1.5} dot={false} connectNulls />
                </LineChart>
              </ResponsiveContainer>
              <div className="sector-legend">
                <span><span style={{ background: '#e10600', width: 12, height: 3, display: 'inline-block', verticalAlign: 'middle', borderRadius: 2, marginRight: 4 }} />S1</span>
                <span><span style={{ background: '#ffb700', width: 12, height: 3, display: 'inline-block', verticalAlign: 'middle', borderRadius: 2, marginRight: 4 }} />S2</span>
                <span><span style={{ background: '#00d2ff', width: 12, height: 3, display: 'inline-block', verticalAlign: 'middle', borderRadius: 2, marginRight: 4 }} />S3</span>
              </div>
            </>
          ) : <EmptyState title="No sector data" detail="Sector times unavailable for this driver." />}
        </div>
      )}

      {sequence?.source && <p className="source-note">{sequence.source}</p>}
    </div>
  )
}
