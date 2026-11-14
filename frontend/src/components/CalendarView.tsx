import type { RaceOption } from '../api'

const COUNTRY_FLAGS: Record<string, string> = {
  'Bahrain': '🇧🇭', 'Saudi Arabia': '🇸🇦', 'Australia': '🇦🇺', 'Japan': '🇯🇵',
  'China': '🇨🇳', 'United States': '🇺🇸', 'Miami': '🇺🇸', 'Italy': '🇮🇹',
  'Monaco': '🇲🇨', 'Canada': '🇨🇦', 'Spain': '🇪🇸', 'Austria': '🇦🇹',
  'United Kingdom': '🇬🇧', 'Hungary': '🇭🇺', 'Belgium': '🇧🇪',
  'Netherlands': '🇳🇱', 'Singapore': '🇸🇬', 'Azerbaijan': '🇦🇿',
  'Mexico': '🇲🇽', 'Brazil': '🇧🇷', 'Las Vegas': '🇺🇸', 'Qatar': '🇶🇦',
  'Abu Dhabi': '🇦🇪', 'Emilia Romagna': '🇮🇹', 'Great Britain': '🇬🇧',
}

function getFlag(race: RaceOption) {
  if (race.country) {
    for (const [k, v] of Object.entries(COUNTRY_FLAGS)) {
      if (race.country.toLowerCase().includes(k.toLowerCase())) return v
    }
  }
  for (const [k, v] of Object.entries(COUNTRY_FLAGS)) {
    if (race.grand_prix.toLowerCase().includes(k.toLowerCase())) return v
  }
  return '🏁'
}

export function CalendarView({
  races, onSelect, selectedDataset,
}: {
  races: RaceOption[]
  onSelect: (r: RaceOption) => void
  selectedDataset: string | null
}) {

  const byRound = races.reduce<Record<string, RaceOption[]>>((acc, r) => {
    const key = r.race_slug
    if (!acc[key]) acc[key] = []
    acc[key].push(r)
    return acc
  }, {})

  const rounds = Object.entries(byRound)

  return (
    <div className="calendar-grid">
      {rounds.map(([slug, sessions]) => {
        const first = sessions[0]
        const flag = getFlag(first)
        const hasData = sessions.some(s => s.available)
        const isSelected = sessions.some(s => s.dataset === selectedDataset)
        const raceSession = sessions.find(s => s.session === 'R') ?? sessions[0]

        return (
          <div
            key={slug}
            className={`cal-card ${hasData ? 'has-data' : ''} ${isSelected ? 'selected' : ''}`}
                        onClick={() => onSelect(raceSession)}
          >
            <div className="cal-flag">{flag}</div>
            <div className="cal-name">{first.grand_prix}</div>
            {first.location && <div className="cal-location">{first.location}</div>}
            <div className="cal-sessions">
              {sessions.map(s => (
                <span
                  key={s.session}
                  className={`cal-session-dot ${s.available ? 'avail' : ''} ${s.dataset === selectedDataset ? 'active' : ''}`}
                  title={`${s.session_name} — ${s.available ? 'Data collected' : 'Not collected'}`}
                  onClick={e => { e.stopPropagation(); onSelect(s) }}
                >
                  {s.session}
                </span>
              ))}
            </div>
            {hasData && <div className="cal-data-badge">DATA</div>}
          </div>
        )
      })}
    </div>
  )
}
