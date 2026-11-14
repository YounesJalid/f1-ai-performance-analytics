import { useEffect, useState, useCallback } from 'react'
import { api } from '../api'
import type { LiveTimingResponse } from '../api'

const COMPOUND_COLORS: Record<string, string> = {
  SOFT: '#e8002d', MEDIUM: '#ffd700', HARD: '#e8e8e8', INTER: '#43b02a', WET: '#0067ff',
}

export function LiveTiming() {
  const [data, setData] = useState<LiveTimingResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [lastUpdate, setLastUpdate] = useState<Date | null>(null)
  const [autoRefresh, setAutoRefresh] = useState(false)

  const refresh = useCallback(async () => {
    setLoading(true)
    try {
      const res = await api.liveTiming()
      setData(res)
      setLastUpdate(new Date())
    } catch {
      // silent
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { refresh() }, [refresh])

  useEffect(() => {
    if (!autoRefresh) return
    const id = setInterval(refresh, 15000)
    return () => clearInterval(id)
  }, [autoRefresh, refresh])

  return (
    <div className="live-timing-root">
      <div className="lt-header">
        <div className="lt-status">
          <span className={`lt-dot ${data?.live ? 'live' : 'offline'}`} />
          {data?.live ? 'LIVE' : 'NOT LIVE'}
          {data?.session && (
            <span className="lt-session-name">
              · {data.session.circuit} · {data.session.name}
            </span>
          )}
        </div>
        <div className="lt-controls">
          <label className="lt-auto-label">
            <input type="checkbox" checked={autoRefresh} onChange={e => setAutoRefresh(e.target.checked)} />
            Auto-refresh (15s)
          </label>
          <button className="ctrl-btn ghost" onClick={refresh} disabled={loading}>
            {loading ? '⟳ Loading…' : '⟳ Refresh'}
          </button>
        </div>
      </div>

      {lastUpdate && (
        <div className="lt-updated">Updated {lastUpdate.toLocaleTimeString()}</div>
      )}

      {!data?.drivers.length ? (
        <div className="lt-empty">
          <div className="lt-empty-icon">🏁</div>
          <p>No live session detected.</p>
          <p className="lt-empty-sub">Live timing shows real-time data during active F1 sessions via OpenF1.</p>
        </div>
      ) : (
        <div className="lt-table-wrap">
          <table className="lt-table">
            <thead>
              <tr>
                <th>POS</th><th>DRIVER</th><th>GAP</th><th>INT</th>
                <th>TYRE</th><th>AGE</th><th>PITS</th>
              </tr>
            </thead>
            <tbody>
              {[...data.drivers].sort((a,b) => (a.position??99)-(b.position??99)).map(d => {
                const compColor = COMPOUND_COLORS[d.compound ?? ''] ?? '#6b7280'
                return (
                  <tr key={d.driver_number}>
                    <td className="lt-pos">P{d.position ?? '?'}</td>
                    <td className="lt-drv"># {d.driver_number}</td>
                    <td className="lt-gap">{d.gap_to_leader ?? '—'}</td>
                    <td className="lt-int">{d.interval ?? '—'}</td>
                    <td>
                      {d.compound && (
                        <span className="lt-compound" style={{ background: compColor, color: d.compound === 'HARD' || d.compound === 'MEDIUM' ? '#111' : '#fff' }}>
                          {d.compound[0]}
                        </span>
                      )}
                    </td>
                    <td className="lt-age">{d.tyre_age != null ? `${d.tyre_age}L` : '—'}</td>
                    <td className="lt-pits">{d.pit_stops > 0 ? d.pit_stops : '—'}</td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
