import { useMemo } from 'react'
import type { PitProbabilityResponse, PitProbabilityRow } from '../api'

const pct = (v: number) => `${(v * 100).toFixed(v < 0.1 ? 1 : 0)}%`

/**
 * Next-lap pit probability for each driver at the replay's current lap.
 *
 * A driver on lap L has completed lap L-1, so the row shown is lap_number = L-1:
 * the probability of entering the pits at the end of lap L. Probabilities are
 * out of sample (the race was not in the training folds of its model).
 */
export function PitProbabilityPanel({
  data,
  currentLaps,
  colors,
  maxRows = 8,
}: {
  data: PitProbabilityResponse | null
  currentLaps: Record<string, number>
  colors: Record<string, string>
  maxRows?: number
}) {
  const byKey = useMemo(() => {
    const map = new Map<string, PitProbabilityRow>()
    for (const r of data?.rows ?? []) map.set(`${r.driver_code}|${r.lap_number}`, r)
    return map
  }, [data])

  if (!data) return null
  if (!data.available || !data.race_metrics) {
    return (
      <div className="pitp-root">
        <div className="pitp-title">Pit probability · next lap</div>
        <p className="pitp-note">
          Not generated for this session. Out-of-sample probabilities exist for 2024 races only
          (backend/scripts/export_pit_probabilities.py).
        </p>
      </div>
    )
  }

  const m = data.race_metrics
  const cv = data.cv_reference
  const current = Object.entries(currentLaps)
    .map(([driver, lap]) => byKey.get(`${driver}|${lap - 1}`))
    .filter((r): r is PitProbabilityRow => r != null)
    .sort((a, b) => b.pit_next_lap_probability - a.pit_next_lap_probability)
    .slice(0, maxRows)

  return (
    <div className="pitp-root">
      <div className="pitp-title">
        Pit probability · next lap <span className="pitp-badge">OUT-OF-SAMPLE</span>
      </div>
      <p className="pitp-note">
        Each race is scored by a model trained without it (5-fold CV by Grand Prix).
        {cv && <> Modest model: PR-AUC {cv.pr_auc.toFixed(2)} for a base rate of {pct(cv.prevalence)}.</>}
      </p>
      <p className="pitp-race">
        This race: {m.pit_stops} pit entries, {m.alerts} alerts above {pct(m.threshold)},{' '}
        {m.true_alerts} correct · precision {pct(m.precision)} · recall {pct(m.recall)}
      </p>
      <div className="pitp-list">
        {current.length === 0 && <div className="pitp-empty">No scored lap at this point of the race.</div>}
        {current.map((r) => (
          <div key={r.driver_code} className={`pitp-row${r.alert ? ' is-alert' : ''}`}>
            <span className="pitp-dot" style={{ background: colors[r.driver_code] ?? '#6b7280' }} />
            <span className="pitp-code">{r.driver_code}</span>
            <div className="pitp-bar" title={`Threshold ${pct(m.threshold)}`}>
              <div className="pitp-fill" style={{ width: `${Math.min(100, r.pit_next_lap_probability * 100)}%` }} />
              <div className="pitp-threshold" style={{ left: `${Math.min(100, m.threshold * 100)}%` }} />
            </div>
            <span className="pitp-value">{pct(r.pit_next_lap_probability)}</span>
            {r.actual_pit_next_lap === 1 && <span className="pitp-actual" title="The driver really entered the pits at the end of this lap">PITTED</span>}
          </div>
        ))}
      </div>
    </div>
  )
}
