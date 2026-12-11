import type { DatasetId, RaceOption } from './api'

// /races returns one entry per session (Q, R, S). The race menu lists each Grand Prix once;
// the session menu picks between its sessions.
const SESSION_PREFERENCE = ['R', 'Q', 'S']

const sessionRank = (r: RaceOption) => {
  const rank = SESSION_PREFERENCE.indexOf(String(r.session).toUpperCase())
  return rank === -1 ? SESSION_PREFERENCE.length : rank
}

/** One option per Grand Prix, in the order the API lists them, pointing at its preferred session. */
export function raceMenuOptions(races: RaceOption[]): RaceOption[] {
  const bySlug = new Map<string, RaceOption>()
  for (const r of races) {
    const kept = bySlug.get(r.race_slug)
    if (!kept || sessionRank(r) < sessionRank(kept)) bySlug.set(r.race_slug, r)
  }
  return [...bySlug.values()]
}

/** Dataset to open for a Grand Prix: the same session type as now if it has one, else its preferred session. */
export function datasetForRace(races: RaceOption[], raceSlug: string, currentSession?: string | null): DatasetId | undefined {
  const sessions = races.filter((r) => r.race_slug === raceSlug)
  const sameSession = sessions.find((r) => currentSession != null && r.session === currentSession)
  return (sameSession ?? raceMenuOptions(sessions)[0])?.dataset
}
