import { useMemo } from 'react'
import type { FatigueHeatmapResponse } from '../api'

function overloadColor(v: number): string {
  // 0 = dark, 0.4 = yellow, 0.7 = red
  if (v >= 0.7) {
    const t = Math.min(1, (v - 0.7) / 0.3)
    const r = Math.round(225 + t * 30)
    return `rgb(${r},${Math.round(6*(1-t))},0)`
  }
  if (v >= 0.4) {
    const t = (v - 0.4) / 0.3
    const r = Math.round(100 + t * 125)
    const g = Math.round(215 - t * 115)
    return `rgb(${r},${g},0)`
  }
  const t = v / 0.4
  return `rgb(${Math.round(t*100)},${Math.round(50+t*165)},${Math.round(20*t)})`
}

export function FatigueHeatmap({ data }: { data: FatigueHeatmapResponse | null }) {
  const { drivers, lapBuckets, matrix } = useMemo(() => {
    if (!data?.drivers.length) return { drivers: [], lapBuckets: [], matrix: {} }
    // Group every 3 laps into buckets for readability
    const step = 3
    const allLaps = data.laps
    const buckets: number[] = []
    for (let i = 0; i < allLaps.length; i += step) buckets.push(allLaps[i])
    return { drivers: data.drivers, lapBuckets: buckets, matrix: data.matrix }
  }, [data])

  if (!drivers.length) return <div className="chart-empty">No fatigue data available</div>

  return (
    <div className="fhm-wrap">
      <div className="fhm-legend">
        <div className="fhm-grad" />
        <div className="fhm-grad-labels">
          <span>Low (0%)</span>
          <span>Moderate (40%)</span>
          <span>High Risk (70%+)</span>
        </div>
      </div>

      <div className="fhm-table-wrap">
        <table className="fhm-table">
          <thead>
            <tr>
              <th className="fhm-th-drv">Driver</th>
              {lapBuckets.map(lap => (
                <th key={lap} className="fhm-th-lap">L{lap}</th>
              ))}
              <th className="fhm-th-drv">Peak</th>
            </tr>
          </thead>
          <tbody>
            {drivers.map(drv => {
              const drvMatrix = matrix[drv] ?? {}
              const allVals = Object.values(drvMatrix).map(Number)
              const peak = allVals.length ? Math.max(...allVals) : 0
              return (
                <tr key={drv}>
                  <td className="fhm-drv">{drv}</td>
                  {lapBuckets.map(lap => {
                    // avg over step laps around this bucket
                    const vals: number[] = []
                    for (let i = lap; i < lap + 3; i++) {
                      const v = drvMatrix[String(i)]
                      if (v != null) vals.push(Number(v))
                    }
                    const avg = vals.length ? vals.reduce((a,b)=>a+b,0)/vals.length : 0
                    return (
                      <td key={lap} className="fhm-cell"
                        style={{ background: overloadColor(avg) }}
                        title={`${drv} L${lap}: ${(avg*100).toFixed(0)}%`}>
                      </td>
                    )
                  })}
                  <td className="fhm-peak" style={{ color: overloadColor(peak) }}>
                    {(peak*100).toFixed(0)}%
                  </td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>

      <p className="fhm-note">
        Each cell = avg overload score over 3 laps. Yellow pit lines = pit stops.
        Overload is computed from race duration, braking, tyre age and performance degradation.
      </p>
    </div>
  )
}
