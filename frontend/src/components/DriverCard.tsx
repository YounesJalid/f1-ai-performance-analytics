import { useState } from 'react'
import type { DriverProfile } from '../api'
import { EmptyState } from './ui'

// ─── team colors ──────────────────────────────────────────────────────────────
const TEAM_COLORS: Record<string, string> = {
  'Red Bull':     '#3671C6',
  'Mercedes':     '#27F4D2',
  'Ferrari':      '#E8002D',
  'McLaren':      '#FF8000',
  'Aston Martin': '#358C75',
  'Alpine':       '#FF87BC',
  'Williams':     '#64C4FF',
  'RB':           '#6692FF',
  'Racing Bulls': '#6692FF',
  'Audi':         '#52E252',
  'Sauber':       '#52E252',
  'Haas':         '#B6BABD',
  'Cadillac':     '#CC0000',
}

function teamColor(team?: string | null): string {
  if (!team) return '#6b7280'
  for (const [k, v] of Object.entries(TEAM_COLORS)) {
    if (team.toLowerCase().includes(k.toLowerCase())) return v
  }
  return '#6b7280'
}

// ─── nationality ──────────────────────────────────────────────────────────────
const NATIONALITY: Record<string, { flag: string; country: string }> = {
  GBR: { flag: '🇬🇧', country: 'British' },
  NLD: { flag: '🇳🇱', country: 'Dutch' },
  ESP: { flag: '🇪🇸', country: 'Spanish' },
  MON: { flag: '🇲🇨', country: 'Monégasque' },
  FIN: { flag: '🇫🇮', country: 'Finnish' },
  GER: { flag: '🇩🇪', country: 'German' },
  FRA: { flag: '🇫🇷', country: 'French' },
  AUS: { flag: '🇦🇺', country: 'Australian' },
  MEX: { flag: '🇲🇽', country: 'Mexican' },
  CAN: { flag: '🇨🇦', country: 'Canadian' },
  JPN: { flag: '🇯🇵', country: 'Japanese' },
  CHN: { flag: '🇨🇳', country: 'Chinese' },
  THA: { flag: '🇹🇭', country: 'Thai' },
  DEN: { flag: '🇩🇰', country: 'Danish' },
  BEL: { flag: '🇧🇪', country: 'Belgian' },
  ITA: { flag: '🇮🇹', country: 'Italian' },
  USA: { flag: '🇺🇸', country: 'American' },
  BRA: { flag: '🇧🇷', country: 'Brazilian' },
  NZL: { flag: '🇳🇿', country: 'New Zealander' },
  AUT: { flag: '🇦🇹', country: 'Austrian' },
  ARG: { flag: '🇦🇷', country: 'Argentinian' },
  POL: { flag: '🇵🇱', country: 'Polish' },
}

// ─── Official F1 driver portrait URLs (media.formula1.com Cloudinary CDN) ────
// Source: formula1.com/en/drivers (live site, verified June 2026)
// Pattern: /image/upload/c_lfill,w_512/q_auto/d_{fallback}/v.../common/f1/{yr}/{team}/{id}/{yr}{team}{id}right.webp
// w_512 = high-res (site nav uses w_64); fallback shows generic silhouette if driver not found.
const FALLBACK = 'd_common:f1:2026:fallback:driver:2026fallbackdriverright.webp'
const VER = 'v1740000001'

function f1img(year: number, team: string, id: string): string {
  const path = `common/f1/${year}/${team}/${id}/${year}${team}${id}right.webp`
  return `https://media.formula1.com/image/upload/c_fill,g_face,w_512,h_640/q_auto/${FALLBACK}/${VER}/${path}`
}

const DRIVER_PHOTOS: Record<string, string> = {
  // ── 2026 grid ───────────────────────────────────────────────────────────────
  VER: f1img(2026, 'redbullracing', 'maxver01'),
  HAD: f1img(2026, 'redbullracing', 'isahad01'),
  NOR: f1img(2026, 'mclaren',       'lannor01'),
  PIA: f1img(2026, 'mclaren',       'oscpia01'),
  LEC: f1img(2026, 'ferrari',       'chalec01'),
  HAM: f1img(2026, 'ferrari',       'lewham01'),
  RUS: f1img(2026, 'mercedes',      'georus01'),
  ANT: f1img(2026, 'mercedes',      'andant01'),
  ALO: f1img(2026, 'astonmartin',   'feralo01'),
  STR: f1img(2026, 'astonmartin',   'lanstr01'),
  GAS: f1img(2026, 'alpine',        'piegas01'),
  COL: f1img(2026, 'alpine',        'fracol01'),
  LAW: f1img(2026, 'racingbulls',   'lialaw01'),
  LIN: f1img(2026, 'racingbulls',   'arvlin01'),
  OCO: f1img(2026, 'haasf1team',    'estoco01'),
  BEA: f1img(2026, 'haasf1team',    'olibea01'),
  SAI: f1img(2026, 'williams',      'carsai01'),
  ALB: f1img(2026, 'williams',      'alealb01'),
  HUL: f1img(2026, 'audi',          'nichul01'),
  BOR: f1img(2026, 'audi',          'gabbor01'),
  PER: f1img(2026, 'cadillac',      'serper01'),
  BOT: f1img(2026, 'cadillac',      'valbot01'),
  // ── 2025-only drivers (in many collected datasets) ──────────────────────────
  TSU: f1img(2025, 'racingbulls',   'yuktsu01'),
  DOO: f1img(2025, 'alpine',        'jacdoo01'),
  // ── 2024-only drivers ───────────────────────────────────────────────────────

  MAG: 'https://media.formula1.com/image/upload/c_fill,g_face,w_512,h_640/q_auto/v1740000001/content/dam/fom-website/drivers/K/KEVMAG01_Kevin_Magnussen/kevmag01.png',
  ZHO: 'https://media.formula1.com/image/upload/c_fill,g_face,w_512,h_640/q_auto/v1740000001/content/dam/fom-website/drivers/G/GUAZHO01_Guanyu_Zhou/guazho01.png',
  SAR: 'https://media.formula1.com/image/upload/c_fill,g_face,w_512,h_640/q_auto/v1740000001/content/dam/fom-website/drivers/L/LOGSAR01_Logan_Sargeant/logsar01.png',
  RIC: 'https://media.formula1.com/image/upload/c_fill,g_face,w_512,h_640/q_auto/v1740000001/content/dam/fom-website/drivers/D/DANRIC01_Daniel_Ricciardo/danric01.png',
}

function getInitials(name?: string | null, code?: string): string {
  if (!name) return code?.slice(0, 2) ?? '??'
  const parts = name.trim().split(/\s+/)
  if (parts.length >= 2) return (parts[0][0] + parts.at(-1)![0]).toUpperCase()
  return name.slice(0, 2).toUpperCase()
}

// ─── avatar ───────────────────────────────────────────────────────────────────
function DriverAvatar({ code, name, color }: { code: string; name?: string | null; color: string }) {
  const [failed, setFailed] = useState(false)
  const photoUrl = DRIVER_PHOTOS[code.toUpperCase()]
  const initials = getInitials(name, code)
  const showPhoto = !!photoUrl && !failed

  return (
    <div
      className="driver-avatar"
      style={{ background: showPhoto ? '#0a0a14' : `${color}22`, borderColor: `${color}55` }}
    >
      {showPhoto ? (
        <img
          src={photoUrl}
          alt={name ?? code}
          className="driver-photo"
          onError={() => setFailed(true)}
        />
      ) : (
        <span className="driver-initials" style={{ color }}>{initials}</span>
      )}
    </div>
  )
}

// ─── card ─────────────────────────────────────────────────────────────────────
function DriverCard({ profile }: { profile: DriverProfile }) {
  const color = teamColor(profile.team)
  const nat = NATIONALITY[profile.nationality ?? '']

  return (
    <div className="driver-card" style={{ '--team-color': color } as React.CSSProperties}>
      <div className="driver-card-accent" style={{ background: color }} />

      <DriverAvatar code={profile.code} name={profile.full_name} color={color} />

      <div className="driver-info">
        <div className="driver-header-row">
          {profile.driver_number != null && (
            <span className="driver-number" style={{ color }}># {profile.driver_number}</span>
          )}
          <span className="driver-code-badge">{profile.code}</span>
          {nat && <span className="driver-flag" title={nat.country}>{nat.flag}</span>}
        </div>

        <div className="driver-fullname">{profile.full_name ?? profile.code}</div>

        {profile.team && (
          <div className="driver-team" style={{ color: `${color}cc` }}>{profile.team}</div>
        )}

        {nat && <div className="driver-nationality">{nat.country}</div>}

        {profile.championships != null && profile.championships > 0 && (
          <div className="driver-titles">
            {'★'.repeat(profile.championships)}
            <span className="driver-titles-label">
              {profile.championships === 1 ? 'World Champion' : 'World Championships'}
            </span>
          </div>
        )}

        {profile.seasons_available?.length > 0 && (
          <div className="driver-seasons">
            {profile.seasons_available.map((s) => (
              <span key={s} className="driver-season-pill">{s}</span>
            ))}
          </div>
        )}
      </div>

      {profile.profile_note && (
        <div className="driver-note">{profile.profile_note}</div>
      )}
    </div>
  )
}

// ─── grid ─────────────────────────────────────────────────────────────────────
export function DriverGrid({ profiles }: { profiles: DriverProfile[] }) {
  if (!profiles.length) {
    return (
      <EmptyState
        title="No driver profiles"
        detail="Driver profiles will appear after selecting a race with collected data."
      />
    )
  }
  return (
    <div className="driver-grid">
      {profiles.map((p) => <DriverCard key={p.code} profile={p} />)}
    </div>
  )
}
