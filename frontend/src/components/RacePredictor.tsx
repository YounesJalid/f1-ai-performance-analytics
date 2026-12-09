import type { RacePredictorResponse } from '../api'

export function RacePredictor({ data }: { data: RacePredictorResponse | null }) {
  if (!data?.predictions.length) return <div className="chart-empty">No lap data available for this race</div>

  const predictions = data.predictions

  return (
    <div className="race-predictor-wrap">
      <div className="rp-disclaimer">
        📊 Ranked by average lap, best lap &amp; consistency over the whole race: a descriptive comparison, not a forecast
      </div>
      <div className="rp-table">
        <div className="rp-header">
          <span>Rank</span><span>Driver</span><span>Avg Lap</span><span>Best Lap</span><span>Consistency</span><span>Actual</span>
        </div>
        {predictions.map(p => {
          const correct = p.predicted_position === p.actual_finish
          const close = Math.abs(p.predicted_position - p.actual_finish) <= 2
          return (
            <div key={p.driver} className={`rp-row ${correct ? 'correct' : close ? 'close' : ''}`}>
              <span className="rp-pred-pos">P{p.predicted_position}</span>
              <span className="rp-driver">{p.driver}</span>
              <span className="rp-lap">{p.avg_lap_time.toFixed(3)}s</span>
              <span className="rp-best">{p.best_lap_time.toFixed(3)}s</span>
              <span className="rp-cons" style={{ color: p.consistency_std < 1 ? '#00ff88' : p.consistency_std < 2 ? '#ffd700' : '#e10600' }}>
                ±{p.consistency_std.toFixed(3)}s
              </span>
              <span className="rp-actual" style={{ color: correct ? '#00ff88' : close ? '#ffd700' : '#6b7280' }}>
                P{p.actual_finish}
              </span>
            </div>
          )
        })}
      </div>
    </div>
  )
}
