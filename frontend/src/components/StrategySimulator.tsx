import { useState, useCallback } from 'react'
import { api } from '../api'
import type { DatasetId, PredictionPayload, RaceAnalysis } from '../api'

const COMPOUNDS = ['SOFT', 'MEDIUM', 'HARD', 'INTER', 'WET']

interface Props {
  dataset: DatasetId
  driverCode: string
  basePayload: PredictionPayload | null
}

export function StrategySimulator({ basePayload }: Props) {
  const [pitLap, setPitLap] = useState(25)
  const [compound, setCompound] = useState('MEDIUM')
  const [rainfall, setRainfall] = useState(false)
  const [trackTemp, setTrackTemp] = useState(35)
  const [tyreAge, setTyreAge] = useState(10)
  const [result, setResult] = useState<RaceAnalysis | null>(null)
  const [loading, setLoading] = useState(false)

  const runSim = useCallback(async () => {
    if (!basePayload) return
    setLoading(true)
    try {
      const payload: PredictionPayload = {
        ...basePayload,
        current_lap: pitLap,
        tyre_compound: compound,
        rainfall,
        track_temperature: trackTemp,
        tyre_age: tyreAge,
        stint_length: tyreAge,
      }
      const res = await api.raceAnalysis(payload)
      setResult(res)
    } catch { /* silent */ }
    finally { setLoading(false) }
  }, [basePayload, pitLap, compound, rainfall, trackTemp, tyreAge])

  return (
    <div className="strategy-sim-wrap">
      <div className="ss-controls">
        <div className="ss-control">
          <label>Pit on Lap</label>
          <div className="ss-slider-row">
            <input type="range" min={1} max={60} value={pitLap} onChange={e => setPitLap(+e.target.value)} />
            <span className="ss-value">Lap {pitLap}</span>
          </div>
        </div>
        <div className="ss-control">
          <label>Next Compound</label>
          <div className="ss-compound-row">
            {COMPOUNDS.map(c => (
              <button key={c} className={`ss-compound-btn ${compound === c ? 'active' : ''}`}
                style={compound === c ? { background: { SOFT: '#e8002d', MEDIUM: '#ffd700', HARD: '#444', INTER: '#43b02a', WET: '#0067ff' }[c] ?? '#444' } : {}}
                onClick={() => setCompound(c)}>{c[0]}</button>
            ))}
          </div>
        </div>
        <div className="ss-control">
          <label>Tyre Age (laps)</label>
          <div className="ss-slider-row">
            <input type="range" min={1} max={40} value={tyreAge} onChange={e => setTyreAge(+e.target.value)} />
            <span className="ss-value">{tyreAge} laps</span>
          </div>
        </div>
        <div className="ss-control">
          <label>Track Temp (°C)</label>
          <div className="ss-slider-row">
            <input type="range" min={10} max={60} value={trackTemp} onChange={e => setTrackTemp(+e.target.value)} />
            <span className="ss-value">{trackTemp}°C</span>
          </div>
        </div>
        <div className="ss-control ss-rain">
          <label>
            <input type="checkbox" checked={rainfall} onChange={e => setRainfall(e.target.checked)} />
            Rain / Wet conditions
          </label>
        </div>
        <button className="ctrl-btn" onClick={runSim} disabled={loading || !basePayload}>
          {loading ? '⟳ Simulating…' : '▶ Run Simulation'}
        </button>
        {!basePayload && <p className="ss-hint">Select a race and run AI analysis first</p>}
      </div>

      {result && (
        <div className="ss-results">
          <div className={`ss-action ${result.pitstop.action}`}>
            {result.pitstop.action === 'PIT_NOW' ? '🔴 PIT NOW' : '🟢 STAY OUT'}
            <span className="ss-conf">
              {result.pitstop.pit_next_lap_probability != null
                ? `Pit probability (next lap): ${(result.pitstop.pit_next_lap_probability * 100).toFixed(0)}%`
                : 'Tyre-age rule (no model loaded)'}
            </span>
          </div>
          <div className="ss-metrics">
            <div className="ss-metric">
              <span className="ss-metric-label">Pit Lap (est.)</span>
              <span className="ss-metric-value">{result.pitstop.best_pit_stop_lap}</span>
            </div>
            <div className="ss-metric">
              <span className="ss-metric-label">Perf. Gain (est.)</span>
              <span className="ss-metric-value">+{result.pitstop.estimated_performance_gain.toFixed(2)}s</span>
            </div>
            <div className="ss-metric">
              <span className="ss-metric-label">Tyre Risk</span>
              <span className="ss-metric-value" style={{ color: { LOW: '#00ff88', MEDIUM: '#ffd700', HIGH: '#e10600' }[result.tyre_degradation.category] }}>
                {result.tyre_degradation.category}
              </span>
            </div>
            <div className="ss-metric">
              <span className="ss-metric-label">Weather</span>
              <span className="ss-metric-value">{result.weather_impact.recommended_tyre_strategy}</span>
            </div>
          </div>
          {result.recommendations.length > 0 && (
            <div className="ss-recs">
              {result.recommendations.slice(0, 3).map((r, i) => (
                <div key={i} className={`ss-rec priority-${r.priority.toLowerCase()}`}>
                  <span className={`rec-badge ${r.priority.toLowerCase()}`}>{r.priority}</span>
                  {r.message}
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  )
}
