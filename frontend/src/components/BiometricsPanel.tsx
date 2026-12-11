import type { CategoryPrediction, PredictionPayload, RaceAnalysis } from '../api'

// ─── Gauge ────────────────────────────────────────────────────────────────────
function Gauge({ label, value, min = 0, max = 100, unit = '', color, danger, warn }:
  { label: string; value: number; min?: number; max?: number; unit?: string
    color: string; danger?: number; warn?: number }) {
  const pct = Math.max(0, Math.min(1, (value - min) / (max - min)))
  const isRed = danger != null && value >= danger
  const isYellow = !isRed && warn != null && value >= warn
  const arcColor = isRed ? '#e10600' : isYellow ? '#ffd700' : color

  // SVG arc
  const r = 38
  const cx = 50, cy = 52
  const toXY = (deg: number) => {
    const rad = (deg - 90) * Math.PI / 180
    return { x: cx + r * Math.cos(rad), y: cy + r * Math.sin(rad) }
  }
  const start = toXY(-135)
  const end   = toXY(135)
  const active = toXY(-135 + pct * 270)
  const lg = pct * 270 > 180 ? 1 : 0

  return (
    <div className="gauge-wrap">
      <svg viewBox="0 0 100 80" className="gauge-svg">
        {/* track */}
        <path d={`M${start.x},${start.y} A${r},${r} 0 1 1 ${end.x},${end.y}`}
          fill="none" stroke="rgba(255,255,255,0.08)" strokeWidth="7" strokeLinecap="round" />
        {/* fill */}
        {pct > 0 && (
          <path d={`M${start.x},${start.y} A${r},${r} 0 ${lg} 1 ${active.x},${active.y}`}
            fill="none" stroke={arcColor} strokeWidth="7" strokeLinecap="round" />
        )}
        {/* value */}
        <text x={cx} y={cy - 2} textAnchor="middle" fontSize="13" fontWeight="800" fill={arcColor}>
          {typeof value === 'number' ? (Number.isInteger(value) ? value : value.toFixed(1)) : '—'}
        </text>
        <text x={cx} y={cy + 10} textAnchor="middle" fontSize="6.5" fill="#6b7280">{unit}</text>
      </svg>
      <div className="gauge-label">{label}</div>
    </div>
  )
}

// ─── Horizontal bar metric ────────────────────────────────────────────────────
function RiskBar({ label, value, max = 1, color, fmt }:
  { label: string; value: number; max?: number; color: string; fmt?: (v: number) => string }) {
  const pct = Math.max(0, Math.min(1, value / max)) * 100
  return (
    <div className="riskbar-row">
      <span className="riskbar-label">{label}</span>
      <div className="riskbar-track">
        <div className="riskbar-fill" style={{ width: `${pct}%`, background: color }} />
      </div>
      <span className="riskbar-value" style={{ color }}>
        {fmt ? fmt(value) : value.toFixed(3)}
      </span>
    </div>
  )
}

// ─── G-Force simulation from braking/speed data ──────────────────────────────
function calcGForces(payload: Pick<PredictionPayload, 'braking_intensity' | 'high_speed_exposure'>) {
  const braking = payload.braking_intensity ?? 0.55
  const highSpd = payload.high_speed_exposure ?? 0.72
  // Deterministic estimates from telemetry proxies (no random noise)
  // Typical F1: lateral 3-5G in fast corners, braking 4-6G, longitudinal 1-3G
  const latG  = 2.5 + highSpd * 2.2
  const brakG = 3.0 + braking * 3.0
  const longG = 1.0 + highSpd * 1.5
  return { latG, brakG, longG }
}

// ─── Main panel ───────────────────────────────────────────────────────────────
export function BiometricsPanel({
  fatigue,
  raceAnalysis: _raceAnalysis,
  payload,
}: {
  fatigue?: CategoryPrediction
  raceAnalysis?: RaceAnalysis
  payload: PredictionPayload | null
}) {
  if (!fatigue || !payload) {
    return (
      <div className="bio-empty">
        <div className="bio-empty-icon">🫀</div>
        <p>Run AI Analysis to generate driver biometric estimates</p>
        <p className="bio-empty-sub">Estimates are derived from lap telemetry, race duration, braking intensity,<br/>
        thermal stress and stint data — as real driver biometrics are not in public F1 data.</p>
      </div>
    )
  }

  const f = fatigue.factors as Record<string, number>
  const numPayload = payload

  // ── Biometrics (from simulate_biometrics output stored in factors) ──
  const hr       = f.heart_rate_estimate   ?? 145
  const heatIdx  = f.heat_stress_index     ?? 0.3
  const physLoad = f.physical_load_score   ?? 0.5
  const recovery = f.recovery_need_score   ?? 0.4

  // ── Fatigue features ──
  const overload     = f.overload_score          ?? fatigue.score
  const brakingInt   = f.braking_intensity       ?? 0.55
  const lapIncon     = f.lap_inconsistency       ?? 0
  const highSpeed    = f.high_speed_exposure     ?? 0.72
  const tempStress   = f.temperature_stress      ?? 0
  const humidStress  = f.humidity_stress         ?? 0
  const perfDeg      = f.performance_degradation ?? 0
  const stint        = f.stint_length            ?? numPayload.tyre_age ?? 0

  // ── G-Forces (simulated from braking/speed) ──
  const { latG, brakG, longG } = calcGForces(numPayload)

  // ── Cognitive load proxy ──
  const cogLoad = Math.min(1, brakingInt * 0.35 + lapIncon * 0.35 + highSpeed * 0.3)
  // ── Neck load from G ──
  const neckLoad = Math.min(1, latG / 6)
  // ── Dehydration risk (heat + duration) ──
  const raceDurH = (numPayload.race_duration ?? 3600) / 3600
  const dehydration = Math.min(1, heatIdx * 0.5 + raceDurH * 0.3 + humidStress * 0.2)
  // ── Injury risk composite ──
  const injuryRisk = Math.min(1,
    overload * 0.3 + neckLoad * 0.25 + dehydration * 0.2 + physLoad * 0.15 + cogLoad * 0.1
  )

  const riskColor = (v: number, lo = 0.35, hi = 0.65) =>
    v >= hi ? '#e10600' : v >= lo ? '#ffd700' : '#00ff88'

  const injColor = riskColor(injuryRisk, 0.3, 0.6)

  // ── Export analysis as JSON + CSV ──
  function exportAnalysis() {
    if (!fatigue || !payload) return
    const f = fatigue.factors as Record<string, number>
    const data = {
      driver: 'selected',
      timestamp: new Date().toISOString(),
      injury_risk_index: injuryRisk,
      fatigue_category: fatigue.category,
      fatigue_score: fatigue.score,
      heart_rate_estimate: f.heart_rate_estimate,
      physical_load: f.physical_load_score,
      heat_stress: f.heat_stress_index,
      recovery_need: f.recovery_need_score,
      overload_score: overload,
      cognitive_load: cogLoad,
      dehydration_risk: dehydration,
      neck_load: neckLoad,
      braking_g: brakG,
      lateral_g: latG,
      longitudinal_g: longG,
    }
    // JSON export
    const jsonBlob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })
    const jsonLink = document.createElement('a')
    jsonLink.href = URL.createObjectURL(jsonBlob)
    jsonLink.download = `biometrics_analysis_${Date.now()}.json`
    jsonLink.click()

    // CSV export
    const headers = Object.keys(data).join(',')
    const values  = Object.values(data).join(',')
    const csvBlob = new Blob([headers + '\n' + values], { type: 'text/csv' })
    const csvLink = document.createElement('a')
    csvLink.href = URL.createObjectURL(csvBlob)
    csvLink.download = `biometrics_analysis_${Date.now()}.csv`
    setTimeout(() => csvLink.click(), 300)
  }

  return (
    <div className="bio-panel">
      <div className="bio-export-bar">
        <button className="btn-ghost btn-sm" onClick={exportAnalysis}>
          ⬇ Export JSON + CSV
        </button>
      </div>

      {/* ── Banner: Injury risk ── */}
      <div className="bio-injury-banner" style={{ borderColor: injColor }}>
        <div className="bio-injury-left">
          <span className="bio-injury-label">INJURY RISK INDEX</span>
          <span className="bio-injury-score" style={{ color: injColor }}>
            {(injuryRisk * 100).toFixed(0)}%
          </span>
          <span className={`bio-risk-badge ${injuryRisk >= 0.6 ? 'high' : injuryRisk >= 0.3 ? 'medium' : 'low'}`}>
            {injuryRisk >= 0.6 ? '⚠ HIGH RISK' : injuryRisk >= 0.3 ? '⚡ MODERATE' : '✓ LOW RISK'}
          </span>
        </div>
        <div className="bio-injury-right">
          <div className="bio-bar-track" style={{ width: '100%' }}>
            <div className="bio-bar-fill" style={{ width: `${injuryRisk * 100}%`, background: injColor }} />
          </div>
          <p className="bio-injury-sub">
            Composite of overload · neck G-load · dehydration · cognitive stress · physical output
          </p>
        </div>
      </div>

      {/* ── Gauges row ── */}
      <div className="bio-gauges">
        <Gauge label="Heart Rate"     value={hr}            min={60}  max={220} unit="BPM"   color="#ff4fbf" warn={155} danger={175} />
        <Gauge label="Overload Score" value={overload*100}  min={0}   max={100} unit="%"     color="#b784ff" warn={40}  danger={65}  />
        <Gauge label="Braking G"      value={brakG}         min={0}   max={6.5} unit="G"     color="#e10600" warn={4.5} danger={5.5} />
        <Gauge label="Lateral G"      value={latG}          min={0}   max={6.0} unit="G"     color="#ff8800" warn={3.5} danger={5.0} />
        <Gauge label="Long. G"        value={longG}         min={0}   max={4.0} unit="G"     color="#00d2ff" warn={2.0} danger={3.0} />
        <Gauge label="Heat Stress"    value={heatIdx*100}   min={0}   max={100} unit="%"     color="#ffb700" warn={40}  danger={65}  />
        <Gauge label="Physical Load"  value={physLoad*100}  min={0}   max={100} unit="%"     color="#f97316" warn={55}  danger={75}  />
        <Gauge label="Recovery Need"  value={recovery*100}  min={0}   max={100} unit="%"     color="#a78bfa" warn={50}  danger={70}  />
      </div>

      {/* ── Two column grid ── */}
      <div className="bio-grid">

        {/* Mental / Cognitive column */}
        <div className="bio-col">
          <div className="bio-col-title">🧠 Mental / Cognitive Load</div>
          <RiskBar label="Cognitive Load"      value={cogLoad}     color={riskColor(cogLoad)}       fmt={v => `${(v*100).toFixed(0)}%`} />
          <RiskBar label="Lap Inconsistency"   value={lapIncon}    color={riskColor(lapIncon)}       fmt={v => `${v.toFixed(3)}s`} />
          <RiskBar label="High-Speed Exposure" value={highSpeed}   color={riskColor(highSpeed)}      fmt={v => `${(v*100).toFixed(0)}%`} />
          <RiskBar label="Braking Intensity"   value={brakingInt}  color={riskColor(brakingInt)}     fmt={v => `${(v*100).toFixed(0)}%`} />
          <RiskBar label="Perf. Degradation"   value={Math.min(1, perfDeg/3)} max={1} color={riskColor(Math.min(1,perfDeg/3))} fmt={_ => perfDeg.toFixed(3)+'s'} />
        </div>

        {/* Physical / Body column */}
        <div className="bio-col">
          <div className="bio-col-title">💪 Physical / Body State</div>
          <RiskBar label="Dehydration Risk"    value={dehydration} color={riskColor(dehydration)}    fmt={v => `${(v*100).toFixed(0)}%`} />
          <RiskBar label="Neck Load (lateral)" value={neckLoad}    color={riskColor(neckLoad)}        fmt={v => `${(v*100).toFixed(0)}%`} />
          <RiskBar label="Temperature Stress"  value={tempStress}  color={riskColor(tempStress)}      fmt={v => `${(v*100).toFixed(0)}%`} />
          <RiskBar label="Humidity Stress"     value={humidStress} color={riskColor(humidStress)}     fmt={v => `${(v*100).toFixed(0)}%`} />
          <RiskBar label="Stint Length"        value={Math.min(1,stint/40)} max={1} color={riskColor(Math.min(1,stint/40))} fmt={_ => `${stint.toFixed(0)} laps`} />
        </div>

      </div>

      {/* ── Injury risk breakdown ── */}
      <div className="bio-injury-breakdown">
        <div className="bio-col-title">🏥 Injury Risk Breakdown</div>
        <div className="bio-breakdown-grid">
          {[
            { label: 'Overload Index',    value: overload,              weight: 0.30, icon: '⚡' },
            { label: 'Neck / G-Load',     value: neckLoad,              weight: 0.25, icon: '🔄' },
            { label: 'Dehydration',       value: dehydration,           weight: 0.20, icon: '💧' },
            { label: 'Physical Output',   value: physLoad,              weight: 0.15, icon: '💪' },
            { label: 'Cognitive Stress',  value: cogLoad,               weight: 0.10, icon: '🧠' },
          ].map(({ label, value, weight, icon }) => {
            const c = riskColor(value)
            const contribution = value * weight
            return (
              <div key={label} className="bio-breakdown-row">
                <span className="bio-breakdown-icon">{icon}</span>
                <span className="bio-breakdown-label">{label}</span>
                <div className="bio-breakdown-bar">
                  <div className="bio-breakdown-fill" style={{ width: `${value*100}%`, background: c }} />
                </div>
                <span className="bio-breakdown-pct" style={{ color: c }}>{(value*100).toFixed(0)}%</span>
                <span className="bio-breakdown-contrib">×{(weight*100).toFixed(0)}% = {(contribution*100).toFixed(1)}pts</span>
              </div>
            )
          })}
        </div>
      </div>

      <p className="bio-disclaimer">
        ⚠ Biometric values (heart rate, G-forces, dehydration) are <strong>estimated from telemetry proxies</strong>.
        Real driver biometrics are not publicly available in FastF1 / OpenF1 data.
        This panel is intended for research and simulation purposes only — not clinical diagnosis.
      </p>
    </div>
  )
}
