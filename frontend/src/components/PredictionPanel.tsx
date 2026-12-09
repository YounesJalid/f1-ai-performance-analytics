import { useCallback, useRef, useState } from 'react'
import type { CategoryPrediction, PitStopPrediction, Recommendation, WeatherPrediction } from '../api'
import { MetricCard, RiskBadge } from './ui'

// ─── TTS helper ───────────────────────────────────────────────────────────────
function useTTS() {
  const utterRef = useRef<SpeechSynthesisUtterance | null>(null)

  const speak = useCallback((text: string) => {
    if (!window.speechSynthesis) return
    window.speechSynthesis.cancel()
    const u = new SpeechSynthesisUtterance(text)
    u.rate = 0.95
    u.pitch = 0.9
    u.volume = 1
    // Try to pick a deeper voice if available
    const voices = window.speechSynthesis.getVoices()
    const preferred = voices.find((v) => /male|deep|man|david|james/i.test(v.name))
      ?? voices.find((v) => v.lang.startsWith('en'))
      ?? voices[0]
    if (preferred) u.voice = preferred
    utterRef.current = u
    window.speechSynthesis.speak(u)
  }, [])

  const stop = useCallback(() => {
    window.speechSynthesis?.cancel()
  }, [])

  return { speak, stop }
}

function SpeakButton({ text, label = '🔊' }: { text: string; label?: string }) {
  const { speak, stop: _stop } = useTTS()
  const [active, setActive] = useState(false)
  const handleClick = () => {
    if (active) { stop(); setActive(false); return }
    speak(text)
    setActive(true)
    // Reset after estimated duration
    const duration = Math.max(2000, text.length * 60)
    setTimeout(() => setActive(false), duration)
  }
  return (
    <button
      className={`speak-btn${active ? ' speak-active' : ''}`}
      onClick={handleClick}
      title={active ? 'Stop' : `Speak: ${text}`}
    >
      {active ? '⏹' : label}
    </button>
  )
}

// ─── shared ───────────────────────────────────────────────────────────────────
function ConfidenceBar({ value, color = '#e10600' }: { value: number; color?: string }) {
  return (
    <div className="conf-bar-wrap">
      <div className="conf-bar-track">
        <div className="conf-bar-fill" style={{ width: `${Math.round(value * 100)}%`, background: color }} />
      </div>
      <span className="conf-value">{Math.round(value * 100)}%</span>
    </div>
  )
}

// ─── cards ────────────────────────────────────────────────────────────────────
export function PitstopCard({ prediction }: { prediction?: PitStopPrediction }) {
  if (!prediction) return (
    <div className="prediction-empty">Run analysis to get pit stop prediction</div>
  )
  const isPit = prediction.action === 'PIT_NOW'
  const voiceMsg = isPit
    ? `Box this lap. Pit stop recommended at lap ${prediction.best_pit_stop_lap}. Estimated gain: ${prediction.estimated_performance_gain.toFixed(1)} seconds.`
    : `Stay out. Estimated pit window around lap ${prediction.best_pit_stop_lap}.`
  return (
    <div className={`pitstop-card ${isPit ? 'pit-now' : 'stay-out'}`}>
      <div className="pit-action">
        <span className={`pit-action-badge ${isPit ? 'action-pit' : 'action-stay'}`}>
          {isPit ? '🔴 BOX THIS LAP' : '🟢 STAY OUT'}
        </span>
        <SpeakButton text={voiceMsg} />
        <span className="weather-label">
          {prediction.pit_next_lap_probability != null ? 'Pit probability (next lap)' : 'Tyre-age rule (no model loaded)'}
        </span>
        <ConfidenceBar value={prediction.pit_next_lap_probability ?? prediction.confidence} color={isPit ? '#e10600' : '#00ff88'} />
      </div>
      <div className="pit-metrics">
        <MetricCard label="Pit Lap" value={`Lap ${prediction.best_pit_stop_lap}`} detail="Rule-based estimate" />
        <MetricCard label="Est. Gain" value={`+${prediction.estimated_performance_gain.toFixed(2)}s`} detail="Rule-based estimate" accent="#00d2ff" />
      </div>
    </div>
  )
}

export function TyreCard({ prediction }: { prediction?: CategoryPrediction }) {
  if (!prediction) return (
    <div className="prediction-empty">Run analysis to get tyre degradation data</div>
  )
  const colors = { LOW: '#00ff88', MEDIUM: '#ffb700', HIGH: '#e10600' }
  const color = colors[prediction.category as keyof typeof colors] ?? '#c9ced6'
  const voiceMsg = {
    LOW: 'Tyre condition is good. No immediate concern.',
    MEDIUM: 'Tyre degradation is moderate. Monitor closely.',
    HIGH: 'Warning. Tyre degradation is critical. Consider pitting soon.',
  }[prediction.category] ?? 'Tyre status updated.'
  return (
    <div className="tyre-card">
      <div className="tyre-status">
        <RiskBadge level={prediction.category} />
        <SpeakButton text={voiceMsg} />
        <ConfidenceBar value={prediction.score} color={color} />
      </div>
      <div className="tyre-factors">
        {Object.entries(prediction.factors).slice(0, 4).map(([k, v]) => (
          <div key={k} className="factor-row">
            <span>{k.replace(/_/g, ' ')}</span>
            <strong>{typeof v === 'number' ? v.toFixed(3) : String(v)}</strong>
          </div>
        ))}
      </div>
    </div>
  )
}

export function FatigueCard({ prediction }: { prediction?: CategoryPrediction }) {
  if (!prediction) return (
    <div className="prediction-empty">Run analysis to get fatigue risk data</div>
  )
  const colors = { LOW: '#00ff88', MEDIUM: '#ffb700', HIGH: '#e10600' }
  const color = colors[prediction.category as keyof typeof colors] ?? '#c9ced6'
  const voiceMsg = {
    LOW: 'Driver fatigue risk is low. Push when safe.',
    MEDIUM: 'Fatigue risk is increasing. Manage energy.',
    HIGH: 'High fatigue risk detected. Driver overload risk is critical.',
  }[prediction.category] ?? 'Fatigue status updated.'
  return (
    <div className="fatigue-card">
      <div className="fatigue-status">
        <RiskBadge level={prediction.category} />
        <SpeakButton text={voiceMsg} />
        <ConfidenceBar value={prediction.score} color={color} />
      </div>
      <div className="fatigue-note">
        <span className="simulated-label">⚠ Biometric inputs are simulated — no real driver biometrics in public F1 data.</span>
      </div>
      <div className="tyre-factors">
        {['race_duration', 'braking_intensity', 'temperature_stress', 'overload_score'].map((k) => {
          const v = (prediction.factors as Record<string, unknown>)[k]
          return v != null ? (
            <div key={k} className="factor-row">
              <span>{k.replace(/_/g, ' ')}</span>
              <strong>{typeof v === 'number' ? v.toFixed(3) : String(v)}</strong>
            </div>
          ) : null
        })}
      </div>
    </div>
  )
}

export function WeatherCard({ prediction }: { prediction?: WeatherPrediction }) {
  if (!prediction) return (
    <div className="prediction-empty">Run analysis to get weather impact data</div>
  )
  const score = prediction.weather_strategy_risk_score
  const color = score > 0.65 ? '#e10600' : score > 0.4 ? '#ffb700' : '#00ff88'
  const voiceMsg = score > 0.65
    ? `Weather risk is high at ${(score * 100).toFixed(0)} percent. Consider intermediate or wet tyres.`
    : score > 0.4
    ? `Weather risk is moderate at ${(score * 100).toFixed(0)} percent. Monitor conditions.`
    : `Weather conditions are stable. Risk is ${(score * 100).toFixed(0)} percent.`
  return (
    <div className="weather-card">
      <div className="weather-risk">
        <span className="weather-score" style={{ color }}>{(score * 100).toFixed(0)}%</span>
        <span className="weather-label">Weather Risk</span>
        <SpeakButton text={voiceMsg} />
      </div>
      <p className="weather-strategy">{prediction.recommended_tyre_strategy}</p>
      <ConfidenceBar value={score} color={color} />
    </div>
  )
}

// ─── Recommendations panel with TTS ──────────────────────────────────────────
export function RecommendationsPanel({ recommendations }: { recommendations: Recommendation[] }) {
  const { speak, stop: _stop } = useTTS()
  const [autoSpeak, setAutoSpeak] = useState(false)

  if (!recommendations.length) return (
    <div className="prediction-empty">Run analysis to get race engineer recommendations</div>
  )

  const urgencyOrder: Record<string, number> = { NOW: 0, SOON: 1, MONITOR: 2 }
  const priorityColor: Record<string, string> = { HIGH: '#e10600', MEDIUM: '#ffb700', LOW: '#00ff88' }
  const sorted = [...recommendations].sort(
    (a, b) => (urgencyOrder[a.timing_urgency] ?? 2) - (urgencyOrder[b.timing_urgency] ?? 2)
  )

  const speakAll = () => {
    const allText = sorted.map((r) => r.message).join('. ')
    speak(allText)
  }

  return (
    <div className="recommendations-list">
      {/* Header controls */}
      <div className="rec-controls">
        <button className="speak-btn speak-all" onClick={speakAll} title="Read all recommendations">
          🔊 Speak All
        </button>
        <label className="auto-speak-label">
          <input
            type="checkbox"
            checked={autoSpeak}
            onChange={(e) => setAutoSpeak(e.target.checked)}
          />
          Auto-speak HIGH priority
        </label>
      </div>

      {sorted.map((rec, i) => (
        <div key={i} className={`rec-item rec-${rec.priority.toLowerCase()}`}>
          <div className="rec-header">
            <span className="rec-type">{rec.type}</span>
            <span className={`rec-urgency urgency-${(rec.timing_urgency ?? 'monitor').toLowerCase()}`}>
              {rec.timing_urgency}
            </span>
            <span className="rec-priority" style={{ color: priorityColor[rec.priority] ?? '#c9ced6' }}>●</span>
            <SpeakButton text={rec.message} />
          </div>
          <strong className="rec-message">{rec.message}</strong>
          {typeof rec.details?.reason === 'string' && (
            <p className="rec-detail">{rec.details.reason}</p>
          )}
        </div>
      ))}
      <p className="source-note">Race engineer messages · Pit stop from the ML model (real pit entries), tyres, fatigue and weather from rule-based scores.</p>
    </div>
  )
}
