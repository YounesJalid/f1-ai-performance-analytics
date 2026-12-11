import { useEffect, useMemo, useRef, useState } from 'react'
import './App.css'
import {
  api,
  type CategoryPrediction,
  type CircuitInfo,
  type CircuitMapResponse,
  type DatasetId,
  type Driver,
  type DriverProfile,
  type LapHeatmapResponse,
  type Lap,
  type PitStopPrediction,
  type PredictionPayload,
  type RaceAnalysis,
  type RaceOption,
  type RaceSequenceResponse,
  type Recommendation,
  type SeasonOption,
  type SessionOption,
  type TelemetryFrame,
  type TelemetryResponse,
  type WeatherPoint,
  type WeatherPrediction,
  type GapChartResponse,
  type PitProbabilityResponse,
  type SectorDeltaResponse,
  type SeasonComparisonResponse,
  type RacePredictorResponse,
  type BiometricTimelineResponse,
  type FatigueHeatmapResponse,
} from './api'
import { CircuitMap } from './components/CircuitMap'
import { DriverGrid } from './components/DriverCard'
import { HistoricalReplay } from './components/HistoricalReplay'
import { LapHeatmap } from './components/LapHeatmap'
import { PitstopCard, TyreCard, FatigueCard, WeatherCard, RecommendationsPanel } from './components/PredictionPanel'
import { RaceSequencePanel } from './components/RaceSequencePanel'
import { RaceTrace } from './components/RaceTrace'
import { TelemetryCharts } from './components/TelemetryCharts'
import { MetricCard, Panel, SkeletonBlock } from './components/ui'
import { GapChart } from './components/GapChart'
import { TyreStrategyChart } from './components/TyreStrategyChart'
import { SectorDeltaChart, SingleDriverSectors } from './components/SectorDelta'
import { CalendarView } from './components/CalendarView'
import { DriverComparison } from './components/DriverComparison'
import { LiveTiming } from './components/LiveTiming'
import { RacePredictor } from './components/RacePredictor'
import { StrategySimulator } from './components/StrategySimulator'
import { BiometricsPanel } from './components/BiometricsPanel'
import { BiometricTimeline } from './components/BiometricTimeline'
import { FatigueHeatmap } from './components/FatigueHeatmap'
import { datasetForRace, raceMenuOptions } from './raceMenu'

// ─── types ───────────────────────────────────────────────────────────────────

type View = 'dashboard' | 'telemetry' | 'presentation'

type PredictionState = {
  pitstop?: PitStopPrediction
  tyre?: CategoryPrediction
  fatigue?: CategoryPrediction
  weather?: WeatherPrediction
  recommendations: Recommendation[]
  raceAnalysis?: RaceAnalysis
}

type LoadingState = {
  meta: boolean
  data: boolean
  prediction: string | null
}

// ─── helpers ─────────────────────────────────────────────────────────────────

function nof(v: number | null | undefined, fb: number) {
  return typeof v === 'number' && Number.isFinite(v) ? v : fb
}

function avg(arr: (number | null | undefined)[], fb = 0) {
  const v = arr.filter((x): x is number => typeof x === 'number' && Number.isFinite(x))
  return v.length ? v.reduce((s, x) => s + x, 0) / v.length : fb
}

function cleanMsg(e: unknown, fallback: string) {
  return typeof e === 'string' && e.trim() ? e : fallback
}

function driverLabel(d: Driver) {
  return d.full_name ? `${d.code} — ${d.full_name}` : d.code
}

function buildPayload(
  dataset: DatasetId,
  driverCode: string,
  laps: Lap[],
  weather: WeatherPoint[],
  sequence: RaceSequenceResponse | null,
): PredictionPayload | null {
  if (!laps.length) return null
  const last = laps.at(-1)!
  const recent = laps.slice(-8)
  const recentTimes = recent.map((l) => l.lap_time_seconds)
  const first = nof(recentTimes[0], 0)
  const lastT = nof(recentTimes.at(-1), first)
  const avgLap = avg(recentTimes, 92)
  const w = {
    track: avg(weather.map((p) => p.track_temp), 35),
    air: avg(weather.map((p) => p.air_temp), 25),
    humidity: avg(weather.map((p) => p.humidity), 50),
    wind: avg(weather.map((p) => p.wind_speed), 3),
    rainfall: weather.some((p) => Boolean(p.rainfall)),
  }
  const inconsistency =
    recentTimes.length > 1
      ? avg(recentTimes.map((t) => Math.abs(nof(t, avgLap) - avgLap)), 0)
      : 0

  return {
    dataset,
    driver_code: driverCode,
    current_lap: Math.max(1, Math.round(nof(last.lap_number, 1))),
    tyre_age: Math.max(0, nof(last.tyre_age, 0)),
    lap_time_delta: Math.max(0, lastT - first),
    average_sector_time: avgLap / 3,
    tyre_compound: last.compound ?? 'UNKNOWN',
    track_temperature: w.track,
    air_temperature: w.air,
    humidity: w.humidity,
    wind_speed: w.wind,
    rainfall: w.rainfall,
    gap_to_driver_ahead: 0,
    gap_to_driver_behind: 0,
    speed_loss: Math.max(0, lastT - avgLap),
    braking_intensity: 0.55,
    high_speed_exposure: 0.72,
    race_duration: Math.max(1, nof(last.lap_number, 1) * avgLap),
    lap_inconsistency: Math.max(0, inconsistency),
    stint_length: Math.max(0, nof(last.tyre_age, 0)),
    total_laps: raceLength(laps, sequence),
  }
}

// Laps in the race: the leader's last lap, not the selected driver's (a retired driver stops early).
function raceLength(laps: Lap[], sequence: RaceSequenceResponse | null): number {
  const lapNumbers = [...(sequence?.rows ?? []), ...laps]
    .map((r) => r.lap_number)
    .filter((n): n is number => n != null && Number.isFinite(n))
  return Math.max(1, ...lapNumbers.map(Math.round))
}

// ─── sub-components ───────────────────────────────────────────────────────────

function Hero({ race, session, driverCode, drivers, weather, laps }: {
  race?: RaceOption | null
  session?: SessionOption | null
  driverCode: string
  drivers: Driver[]
  weather: WeatherPoint[]
  laps: Lap[]
}) {
  const trackTemp = avg(weather.map((p) => p.track_temp), 0)
  const airTemp = avg(weather.map((p) => p.air_temp), 0)
  const rainfall = weather.some((p) => p.rainfall)
  const lastLap = laps.at(-1)
  const compound = lastLap?.compound ?? '—'
  const driver = drivers.find((d) => d.code === driverCode)

  return (
    <header className="hero">
      <div className="hero-grid">
        <div className="hero-left">
          <span className="eyebrow">F1 AI ANALYTICS</span>
          <h1>{race?.grand_prix ?? 'Select a Race'}</h1>
          <div className="hero-meta">
            {session && <span className="hero-tag">{session.label}</span>}
            {race?.circuit_name && <span className="hero-tag">{race.circuit_name}</span>}
            {race?.country && <span className="hero-tag">{race.country}</span>}
          </div>
          {driver && (
            <div className="hero-driver">
              <span className="hero-driver-code">{driver.code}</span>
              {driver.full_name && <span className="hero-driver-name">{driver.full_name}</span>}
              {driver.team && <span className="hero-driver-team">{driver.team}</span>}
            </div>
          )}
        </div>
        <div className="hero-stats">
          <MetricCard label="Track Temp" value={trackTemp ? `${trackTemp.toFixed(1)} °C` : '—'} detail="Live weather" />
          <MetricCard label="Air Temp" value={airTemp ? `${airTemp.toFixed(1)} °C` : '—'} detail="Ambient" />
          <MetricCard label="Conditions" value={rainfall ? 'WET' : 'DRY'} detail="Weather" accent={rainfall ? '#00d2ff' : '#00ff88'} />
          <MetricCard label="Compound" value={compound} detail="Last lap" />
        </div>
      </div>
    </header>
  )
}

function ControlStrip({
  seasons,
  season,
  races,
  dataset,
  sessions,
  drivers,
  driverCode,
  comparisonDriver,
  loading,
  payload,
  onSeason,
  onDataset,
  onDriver,
  onComparisonDriver,
  onRunAnalysis,
  onPresentation,
  onTelemetry,
  onCollect,
  collectionMessage,
}: {
  seasons: SeasonOption[]
  season: number
  races: RaceOption[]
  dataset: DatasetId
  sessions: SessionOption[]
  drivers: Driver[]
  driverCode: string
  comparisonDriver: string
  loading: LoadingState
  payload: PredictionPayload | null
  onSeason: (s: number) => void
  onDataset: (d: DatasetId) => void
  onDriver: (d: string) => void
  onComparisonDriver: (d: string) => void
  onRunAnalysis: () => void
  onPresentation: () => void
  onTelemetry: () => void
  onCollect: () => void
  collectionMessage: string | null
}) {
  const selectedSession = sessions.find((s) => s.dataset === dataset)
  const selectedRace = races.find((r) => r.dataset === dataset)
  const raceMenu = useMemo(() => raceMenuOptions(races), [races])

  return (
    <nav className="control-strip">
      <div className="control-row">
        <label className="ctrl-field">
          <span>Season</span>
          <select value={seasons.length ? season : ''} onChange={(e) => onSeason(Number(e.target.value))} disabled={!seasons.length}>
            {seasons.length
              ? seasons.map((s) => <option key={s.season} value={s.season}>{s.season}{s.available ? '' : ' ✗'}</option>)
              : <option value="">—</option>}
          </select>
        </label>

        <label className="ctrl-field ctrl-wide">
          <span>Race</span>
          <select value={selectedRace?.race_slug ?? ''} disabled={!raceMenu.length}
            onChange={(e) => {
              const next = datasetForRace(races, e.target.value, selectedRace?.session)
              if (next) onDataset(next)
            }}>
            {raceMenu.map((r) => <option key={r.race_slug} value={r.race_slug}>{r.grand_prix}</option>)}
          </select>
        </label>

        <label className="ctrl-field">
          <span>Session</span>
          <select value={selectedSession?.id ?? 'R'} disabled={!sessions.length}
            onChange={(e) => {
              const s = sessions.find((x) => x.id === e.target.value)
              if (s?.dataset) onDataset(s.dataset)
            }}>
            {sessions.map((s) => <option key={s.id} value={s.id}>{s.label}</option>)}
          </select>
        </label>

        <label className="ctrl-field ctrl-wide">
          <span>Driver</span>
          <select value={driverCode} onChange={(e) => onDriver(e.target.value)} disabled={!drivers.length}>
            {drivers.map((d) => <option key={d.code} value={d.code}>{driverLabel(d)}</option>)}
          </select>
        </label>

        <label className="ctrl-field ctrl-wide">
          <span>Compare</span>
          <select value={comparisonDriver} onChange={(e) => onComparisonDriver(e.target.value)} disabled={!drivers.length}>
            <option value="">— no comparison —</option>
            {drivers.filter((d) => d.code !== driverCode).map((d) => (
              <option key={d.code} value={d.code}>{driverLabel(d)}</option>
            ))}
          </select>
        </label>
      </div>

      <div className="control-actions">
        <button
          className="btn-primary"
          onClick={onRunAnalysis}
          disabled={Boolean(loading.prediction) || !payload}
        >
          {loading.prediction === 'analysis' ? '⟳ Analyzing…' : '▶ Run AI Analysis'}
        </button>
        <button className="btn-ghost" onClick={onTelemetry}>Telemetry Replay</button>
        <button className="btn-ghost" onClick={onPresentation}>Presentation Mode</button>
        <button className="btn-ghost btn-sm" onClick={onCollect} title="Collect / refresh this session from FastF1">
          ⬇ Collect Session
        </button>
      </div>

      {collectionMessage && <div className="notice-banner">{collectionMessage}</div>}
    </nav>
  )
}

// ─── main App ────────────────────────────────────────────────────────────────

export default function App() {
  const [view, setView] = useState<View>('dashboard')
  const [seasons, setSeasons] = useState<SeasonOption[]>([])
  const [season, setSeason] = useState(2024)
  const [races, setRaces] = useState<RaceOption[]>([])
  const [dataset, setDataset] = useState<DatasetId>('')
  const [sessions, setSessions] = useState<SessionOption[]>([])
  const [drivers, setDrivers] = useState<Driver[]>([])
  const [profiles, setProfiles] = useState<DriverProfile[]>([])
  const [driverCode, setDriverCode] = useState('')
  // Latest selection, read when a new race loads to keep the same driver; not a reason to reload the race.
  const driverCodeRef = useRef(driverCode)
  useEffect(() => { driverCodeRef.current = driverCode }, [driverCode])
  const [comparisonDriver, setComparisonDriver] = useState('')
  const [circuit, setCircuit] = useState<CircuitInfo | null>(null)
  const [circuitMap, setCircuitMap] = useState<CircuitMapResponse | null>(null)
  const [laps, setLaps] = useState<Lap[]>([])
  const [weather, setWeather] = useState<WeatherPoint[]>([])
  const [telemetry, setTelemetry] = useState<TelemetryResponse | null>(null)
  const [comparisonTelemetry, setComparisonTelemetry] = useState<TelemetryResponse | null>(null)
  const [sequence, setSequence] = useState<RaceSequenceResponse | null>(null)
  const [heatmap, setHeatmap] = useState<LapHeatmapResponse | null>(null)
  const [playbackIndex, setPlaybackIndex] = useState(0)
  const [replayTick, setReplayTick] = useState(0)
  const [replaySpeed, setReplaySpeed] = useState(1)
  const [isPlaying, setIsPlaying] = useState(true)
  const telemetryClock = useRef<number | null>(null)
  const replayClock = useRef<number | null>(null)
  const [loading, setLoading] = useState<LoadingState>({ meta: true, data: false, prediction: null })
  const [error, setError] = useState<string | null>(null)
  const [collectionMessage, setCollectionMessage] = useState<string | null>(null)
  const [predictions, setPredictions] = useState<PredictionState>({ recommendations: [] })
  const [gapChart, setGapChart] = useState<GapChartResponse | null>(null)
  const [pitProbabilities, setPitProbabilities] = useState<PitProbabilityResponse | null>(null)
  const [sectorDelta, setSectorDelta] = useState<SectorDeltaResponse | null>(null)
  const [seasonComparison, setSeasonComparison] = useState<SeasonComparisonResponse | null>(null)
  const [racePredictorData, setRacePredictorData] = useState<RacePredictorResponse | null>(null)
  const [bioTimeline, setBioTimeline] = useState<BiometricTimelineResponse | null>(null)
  const [fatigueHeatmap, setFatigueHeatmap] = useState<FatigueHeatmapResponse | null>(null)
  const [activeTab, setActiveTab] = useState<'biometrics' | 'timeline' | 'heatmap' | 'replay' | 'gap' | 'tyres' | 'sector' | 'calendar' | 'comparison' | 'live' | 'predictor' | 'strategy'>('biometrics')

  // ── season init ──
  useEffect(() => {
    async function load() {
      setLoading((s) => ({ ...s, meta: true }))
      try {
        const data = await api.seasons()
        setSeasons(data)
        setSeason((cur) => data.length && !data.some((d) => d.season === cur) ? data.find((d) => d.available)?.season ?? data[0].season : cur)
      } catch (e) {
        setError(cleanMsg(e instanceof Error ? e.message : null, 'Season metadata unavailable.'))
      } finally {
        setLoading((s) => ({ ...s, meta: false }))
      }
    }
    load()
  }, [])

  // ── races on season change ──
  useEffect(() => {
    let live = true
    async function load() {
      setLoading((s) => ({ ...s, meta: true }))
      setError(null)
      try {
        const data = (await api.races(season)).filter((r) => ['R', 'Q', 'S'].includes(String(r.session).toUpperCase()))
        if (!live) return
        setRaces(data)
        setDataset((cur) => data.some((r) => r.dataset === cur) ? cur : raceMenuOptions(data)[0]?.dataset ?? '')
      } catch (e) {
        if (!live) return
        setRaces([]); setDataset('')
        setError(cleanMsg(e instanceof Error ? e.message : null, 'Race metadata unavailable.'))
      } finally {
        if (live) setLoading((s) => ({ ...s, meta: false }))
      }
    }
    load()
    return () => { live = false }
  }, [season])

  // ── race data on dataset change ──
  useEffect(() => {
    let live = true
    async function load() {
      if (!dataset) { setDrivers([]); setDriverCode(''); setLaps([]); setTelemetry(null); setSequence(null); return }
      setLoading((s) => ({ ...s, data: true }))
      setError(null)
      try {
        const [sessionData, driverData, telDrvData, profileData, seqData, hmData, circData, mapData] = await Promise.all([
          api.sessions(dataset),
          api.drivers(dataset),
          api.telemetryDrivers(dataset),
          api.driverProfiles(dataset),
          api.raceSequence(dataset),
          api.lapHeatmap(dataset),
          api.circuit(dataset),
          api.circuitMap(dataset),
        ])
        if (!live) return
        const telCodes = new Set(telDrvData.drivers)
        setSessions(sessionData.filter((s) => ['R', 'Q', 'S'].includes(String(s.id).toUpperCase())))
        setDrivers(driverData)
        setProfiles(profileData)
        setSequence(seqData)
        setHeatmap(hmData)
        setCircuit(circData)
        setCircuitMap(mapData)
        // fetch gap chart and race predictor in background
        api.gapChart(dataset).then(setGapChart).catch(() => setGapChart(null))
        api.pitProbabilities(dataset).then(setPitProbabilities).catch(() => setPitProbabilities(null))
        api.racePredictor(dataset).then(setRacePredictorData).catch(() => setRacePredictorData(null))
        const current = driverCodeRef.current
        const nextDrv = driverData.some((d) => d.code === current) ? current : driverData[0]?.code ?? ''
        setDriverCode(nextDrv)
        setComparisonDriver((cur) => cur && cur !== nextDrv && telCodes.has(cur) ? cur : '')
      } catch (e) {
        if (!live) return
        setError(cleanMsg(e instanceof Error ? e.message : null, 'Race data unavailable for this selection.'))
      } finally {
        if (live) setLoading((s) => ({ ...s, data: false }))
      }
    }
    load()
    return () => { live = false }
  }, [dataset])

  // ── driver laps + telemetry ──
  useEffect(() => {
    let live = true
    async function load() {
      if (!dataset || !driverCode) return
      setLoading((s) => ({ ...s, data: true }))
      setError(null)
      try {
        const [lapData, weatherData, telData] = await Promise.all([
          api.laps(dataset, driverCode),
          api.weather(dataset),
          api.telemetry(dataset, driverCode),
        ])
        if (!live) return
        setLaps(lapData); setWeather(weatherData); setTelemetry(telData); setPlaybackIndex(0)
      } catch (e) {
        if (!live) return
        setLaps([]); setWeather([]); setTelemetry(null)
        setError(cleanMsg(e instanceof Error ? e.message : null, 'Data unavailable for this driver.'))
      } finally {
        if (live) setLoading((s) => ({ ...s, data: false }))
      }
    }
    load()
    return () => { live = false }
  }, [dataset, driverCode])

  // ── biometric timeline on driver/dataset change ──
  useEffect(() => {
    if (!dataset || !driverCode) { setBioTimeline(null); return }
    api.biometricTimeline(dataset, driverCode).then(setBioTimeline).catch(() => setBioTimeline(null))
  }, [dataset, driverCode])

  // ── fatigue heatmap on dataset change ──
  useEffect(() => {
    if (!dataset) { setFatigueHeatmap(null); return }
    api.fatigueHeatmap(dataset).then(setFatigueHeatmap).catch(() => setFatigueHeatmap(null))
  }, [dataset])

  // ── comparison telemetry ──
  useEffect(() => {
    let live = true
    async function load() {
      if (!dataset || !comparisonDriver) { setComparisonTelemetry(null); return }
      try {
        const data = await api.telemetry(dataset, comparisonDriver)
        if (live) setComparisonTelemetry(data)
      } catch { if (live) setComparisonTelemetry(null) }
    }
    load()
    return () => { live = false }
  }, [dataset, comparisonDriver])

  // ── sector delta + season comparison on driver pair change ──
  useEffect(() => {
    if (!dataset || !driverCode || !comparisonDriver) { setSectorDelta(null); return }
    api.sectorDelta(dataset, driverCode, comparisonDriver).then(setSectorDelta).catch(() => setSectorDelta(null))
    api.seasonComparison(season, driverCode, comparisonDriver).then(setSeasonComparison).catch(() => setSeasonComparison(null))
  }, [dataset, driverCode, comparisonDriver, season])

  // ── telemetry playback clock ──
  useEffect(() => {
    if (!isPlaying || !telemetry?.frames.length || (view !== 'telemetry' && view !== 'presentation')) return
    const count = telemetry.frames.length
    let raf = 0
    const animate = (now: number) => {
      const prev = telemetryClock.current ?? now
      telemetryClock.current = now
      setPlaybackIndex((i) => (i + Math.max(1, Math.round(((now - prev) / 90) * replaySpeed))) % count)
      raf = requestAnimationFrame(animate)
    }
    raf = requestAnimationFrame(animate)
    return () => { telemetryClock.current = null; cancelAnimationFrame(raf) }
  }, [isPlaying, telemetry, view, replaySpeed])

  // ── replay tick clock ──
  useEffect(() => {
    if (!isPlaying || !sequence?.rows.length || (view !== 'dashboard' && view !== 'presentation')) return
    let raf = 0
    const animate = (now: number) => {
      const prev = replayClock.current ?? now
      replayClock.current = now
      setReplayTick((t) => t + ((now - prev) / 850) * replaySpeed)
      raf = requestAnimationFrame(animate)
    }
    raf = requestAnimationFrame(animate)
    return () => { replayClock.current = null; cancelAnimationFrame(raf) }
  }, [isPlaying, sequence, view, replaySpeed])

  // ── keyboard shortcuts ──
  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && view !== 'dashboard') setView('dashboard')
      if (e.key === ' ') setIsPlaying((p) => !p)
    }
    window.addEventListener('keydown', handler)
    return () => window.removeEventListener('keydown', handler)
  }, [view])

  // ── derived values ──
  const selectedRace = races.find((r) => r.dataset === dataset) ?? null
  const selectedSession = sessions.find((s) => s.dataset === dataset)
  const currentFrame: TelemetryFrame | undefined = telemetry?.frames[playbackIndex]
  const telemetryAvailable = telemetry?.telemetry_available !== false && Boolean(telemetry?.frames.length)
  const currentLap = laps.at(Math.min(laps.length - 1, Math.max(0, Math.floor((playbackIndex / Math.max(1, telemetry?.frames.length ?? 1)) * laps.length))))
  const payload = useMemo(() => buildPayload(dataset, driverCode, laps, weather, sequence), [dataset, driverCode, laps, weather, sequence])

  // ── actions ──
  async function runAnalysis() {
    if (!payload) { setError('Data unavailable — prediction inputs cannot be built.'); return }
    setLoading((s) => ({ ...s, prediction: 'analysis' }))
    setError(null)
    try {
      const result = await api.raceAnalysis(payload)
      setPredictions({
        pitstop: result.pitstop,
        tyre: result.tyre_degradation,
        fatigue: result.fatigue_risk,
        weather: result.weather_impact,
        recommendations: result.recommendations,
        raceAnalysis: result,
      })
    } catch (e) {
      setError(cleanMsg(e instanceof Error ? e.message : null, 'Analysis unavailable.'))
    } finally {
      setLoading((s) => ({ ...s, prediction: null }))
    }
  }

  async function collectCurrentSession() {
    const raceName = selectedRace?.race_slug?.replace(/_/g, ' ') ?? selectedRace?.grand_prix?.replace(/ GP$/, '') ?? 'Monaco'
    const sessionCode = selectedSession?.id ?? 'R'
    setCollectionMessage(null); setError(null)
    try {
      const result = await api.collectSession(season, raceName, sessionCode)
      setCollectionMessage(result.message ?? 'Data collection queued. Refresh after the task completes.')
    } catch (e) {
      setError(cleanMsg(e instanceof Error ? e.message : null, 'Unable to queue data collection.'))
    }
  }

  // ────────────────────────────────────────────────────────────────────────────
  // RENDER
  // ────────────────────────────────────────────────────────────────────────────

  if (view === 'telemetry') {
    return (
      <div className="app-shell">
        <nav className="breadcrumb">
          <button className="text-btn" onClick={() => setView('dashboard')}>← Dashboard</button>
          <span>/</span>
          <span>Telemetry Replay</span>
          {selectedRace && <span className="bc-race">{selectedRace.grand_prix}</span>}
        </nav>

        <div className="telemetry-layout">
          <div className="telemetry-main">
            <Panel title={`Telemetry — ${driverCode}${comparisonDriver ? ` vs ${comparisonDriver}` : ''}`} kicker="FASTEST LAP REPLAY">
              <div className="tel-controls">
                <button className="ctrl-btn" onClick={() => setIsPlaying((p) => !p)}>
                  {isPlaying ? '⏸ Pause' : '▶ Play'}
                </button>
                <label className="ctrl-label">
                  Speed
                  <select value={replaySpeed} onChange={(e) => setReplaySpeed(Number(e.target.value))} className="ctrl-select">
                    {[0.25, 0.5, 1, 2, 4].map((s) => <option key={s} value={s}>×{s}</option>)}
                  </select>
                </label>
                <button className="ctrl-btn ghost" onClick={() => setPlaybackIndex(0)}>↺ Reset</button>
                <span className="tel-progress">
                  Frame {playbackIndex + 1} / {telemetry?.frames.length ?? 0}
                </span>
              </div>
              <TelemetryCharts
                telemetry={telemetry}
                comparison={comparisonTelemetry}
                driverA={driverCode}
                driverB={comparisonDriver}
              />
            </Panel>
          </div>
          <div className="telemetry-side">
            <Panel title="Circuit Map" kicker="LIVE POSITION">
              <CircuitMap
                circuit={circuit}
                circuitMap={circuitMap}
                frame={currentFrame}
                telemetryAvailable={telemetryAvailable}
                lapTime={currentLap?.lap_time_seconds}
              />
            </Panel>
          </div>
        </div>
      </div>
    )
  }

  if (view === 'presentation') {
    return (
      <div className="presentation-shell">
        <div className="pres-header">
          <span className="eyebrow">F1 AI ANALYTICS</span>
          <h1 className="pres-title">{selectedRace?.grand_prix ?? '—'}</h1>
          <div className="pres-meta">
            {selectedSession?.label} · {driverCode}
          </div>
          <button className="text-btn pres-close" onClick={() => setView('dashboard')}>✕ Exit</button>
        </div>

        <div className="pres-grid">
          <div className="pres-map">
            <CircuitMap
              circuit={circuit}
              circuitMap={circuitMap}
              frame={currentFrame}
              telemetryAvailable={telemetryAvailable}
              lapTime={currentLap?.lap_time_seconds}
            />
          </div>

          <div className="pres-telemetry">
            <Panel title="Telemetry" kicker="FASTEST LAP">
              <TelemetryCharts telemetry={telemetry} driverA={driverCode} />
            </Panel>
          </div>

          <div className="pres-predictions">
            <Panel title="Pit Stop" kicker="ML MODEL · NEXT LAP">
              <PitstopCard prediction={predictions.pitstop} />
            </Panel>
            <Panel title="Tyre Status" kicker="RULE-BASED SCORE">
              <TyreCard prediction={predictions.tyre} />
            </Panel>
          </div>

          <div className="pres-recs">
            <Panel title="Race Engineer" kicker="AI RECOMMENDATIONS">
              <RecommendationsPanel recommendations={predictions.recommendations} />
            </Panel>
          </div>
        </div>

        <div className="pres-controls">
          <button className="ctrl-btn" onClick={() => setIsPlaying((p) => !p)}>
            {isPlaying ? '⏸' : '▶'}
          </button>
          <select value={replaySpeed} onChange={(e) => setReplaySpeed(Number(e.target.value))} className="ctrl-select">
            {[0.5, 1, 2, 4].map((s) => <option key={s} value={s}>×{s}</option>)}
          </select>
          <button className="btn-primary" onClick={runAnalysis} disabled={Boolean(loading.prediction) || !payload}>
            {loading.prediction ? '⟳ Analyzing…' : '▶ Run AI Analysis'}
          </button>
        </div>
      </div>
    )
  }

  // ── Dashboard ──
  return (
    <div className="app-shell">
      <Hero
        race={selectedRace}
        session={selectedSession}
        driverCode={driverCode}
        drivers={drivers}
        weather={weather}
        laps={laps}
      />

      <ControlStrip
        seasons={seasons}
        season={season}
        races={races}
        dataset={dataset}
        sessions={sessions}
        drivers={drivers}
        driverCode={driverCode}
        comparisonDriver={comparisonDriver}
        loading={loading}
        payload={payload}
        onSeason={setSeason}
        onDataset={setDataset}
        onDriver={setDriverCode}
        onComparisonDriver={setComparisonDriver}
        onRunAnalysis={runAnalysis}
        onPresentation={() => setView('presentation')}
        onTelemetry={() => setView('telemetry')}
        onCollect={collectCurrentSession}
        collectionMessage={collectionMessage}
      />

      {error && <div className="error-banner">{error}</div>}
      {(loading.meta || loading.data) && !error && (
        <div className="loading-strip">
          <span className="spinner" /> Loading race data…
        </div>
      )}

      {/* ── Tab nav ── */}
      <div className="tab-nav">
        {([
          ['biometrics', '🫀 Biometrics'],
          ['timeline',   '📈 Bio Timeline'],
          ['heatmap',    '🌡 Fatigue Map'],
          ['replay',     '🏁 Replay'],
          ['gap',        '📊 Gap Chart'],
          ['tyres',      '🔴 Tyres'],
          ['sector',     '⏱ Sectors'],
          ['calendar',   '📅 Calendar'],
          ['comparison', '⚔ Comparison'],
          ['live',       '📡 Live'],
          ['predictor',  '📊 Pace Ranking'],
          ['strategy',   '🎮 Simulator'],
        ] as const).map(([key, label]) => (
          <button key={key} className={`tab-btn ${activeTab === key ? 'active' : ''}`} onClick={() => setActiveTab(key)}>
            {label}
          </button>
        ))}
      </div>

      {/* ── Main grid ── */}
      <div className="dashboard-grid">

        {activeTab === 'biometrics' && (
          <Panel title="Driver Biometrics & Injury Risk" kicker="SIMULATED PROXIES · NOT MEDICAL DATA" className="wide" action={
            <button className="btn-ghost btn-sm" onClick={runAnalysis} disabled={Boolean(loading.prediction) || !payload}>
              {loading.prediction === 'analysis' ? '⟳ Analysing…' : '▶ Run AI Analysis'}
            </button>
          }>
            {loading.prediction === 'analysis' ? <SkeletonBlock rows={6} /> : (
              <BiometricsPanel
                fatigue={predictions.fatigue}
                raceAnalysis={predictions.raceAnalysis}
                payload={payload}
              />
            )}
          </Panel>
        )}

        {activeTab === 'timeline' && (
          <Panel title="Biometric Timeline" kicker={`${driverCode} · LAP BY LAP`} className="wide">
            {loading.data ? <SkeletonBlock rows={6} /> : (
              <BiometricTimeline data={bioTimeline} />
            )}
          </Panel>
        )}

        {activeTab === 'heatmap' && (
          <Panel title="Driver Fatigue Heatmap" kicker="ALL DRIVERS · FULL RACE" className="wide">
            {loading.data ? <SkeletonBlock rows={5} /> : (
              <FatigueHeatmap data={fatigueHeatmap} />
            )}
          </Panel>
        )}

        {activeTab === 'replay' && <>
          <Panel title="Historical Race Replay" kicker="REAL LAP DATA" className="wide">
            {loading.data ? <SkeletonBlock rows={4} /> : (
              <HistoricalReplay sequence={sequence} circuitMap={circuitMap} tick={replayTick} pitProbabilities={pitProbabilities?.dataset === dataset ? pitProbabilities : null} />
            )}
          </Panel>
          <Panel title="Race Trace — Position Evolution" kicker="ALL DRIVERS" className="wide">
            {loading.data ? <SkeletonBlock rows={3} /> : <RaceTrace sequence={sequence} />}
          </Panel>
          <Panel title="Race Sequence Analysis" kicker={driverCode} className="wide">
            {loading.data ? <SkeletonBlock rows={3} /> : (
              <RaceSequencePanel sequence={sequence} laps={laps} driverCode={driverCode} />
            )}
          </Panel>
          <Panel title="Circuit Map" kicker="FASTEST LAP REPLAY">
            {loading.data ? <SkeletonBlock /> : (
              <CircuitMap circuit={circuit} circuitMap={circuitMap} frame={currentFrame} telemetryAvailable={telemetryAvailable} lapTime={currentLap?.lap_time_seconds} />
            )}
          </Panel>
          <Panel title="Lap Time Heatmap" kicker="ALL DRIVERS">
            {loading.data ? <SkeletonBlock rows={5} /> : <LapHeatmap heatmap={heatmap} />}
          </Panel>
          <Panel title="Driver Profiles" kicker="FIELD" className="wide">
            {loading.data ? <SkeletonBlock rows={2} /> : <DriverGrid profiles={profiles} />}
          </Panel>
        </>}

        {activeTab === 'gap' && (
          <Panel title="Gap to Leader" kicker="ALL DRIVERS · PER LAP" className="wide">
            {loading.data ? <SkeletonBlock rows={4} /> : <GapChart data={gapChart} />}
          </Panel>
        )}

        {activeTab === 'tyres' && (
          <Panel title="Tyre Strategy" kicker="STINTS PER DRIVER" className="wide">
            {loading.data ? <SkeletonBlock rows={6} /> : <TyreStrategyChart sequence={sequence} />}
          </Panel>
        )}

        {activeTab === 'sector' && (
          <Panel title="Sector Times" kicker={comparisonDriver ? `${driverCode} vs ${comparisonDriver}` : driverCode} className="wide">
            {loading.data ? <SkeletonBlock rows={5} /> : (
              comparisonDriver
                ? <SectorDeltaChart data={sectorDelta} driverA={driverCode} driverB={comparisonDriver} />
                : <SingleDriverSectors sequence={sequence} driverCode={driverCode} />
            )}
          </Panel>
        )}

        {activeTab === 'calendar' && (
          <Panel title="Race Calendar" kicker={String(season)} className="wide">
            <CalendarView races={races} onSelect={(r) => setDataset(r.dataset)} selectedDataset={dataset} />
          </Panel>
        )}

        {activeTab === 'comparison' && <>
          <Panel title="Head-to-Head Season Comparison" kicker={`${driverCode} vs ${comparisonDriver || '—'}`} className="wide">
            <DriverComparison data={seasonComparison} driverA={driverCode} driverB={comparisonDriver} />
          </Panel>
          <Panel title="Pit Stop Strategy" kicker="ML MODEL · NEXT LAP" action={
            <button className="btn-ghost btn-sm" onClick={runAnalysis} disabled={Boolean(loading.prediction) || !payload}>
              {loading.prediction === 'analysis' ? '⟳' : '▶ Run'}
            </button>
          }>
            {loading.prediction === 'analysis' ? <SkeletonBlock /> : <PitstopCard prediction={predictions.pitstop} />}
          </Panel>
          <Panel title="Tyre Degradation" kicker="RULE-BASED SCORE">
            {loading.prediction === 'analysis' ? <SkeletonBlock /> : <TyreCard prediction={predictions.tyre} />}
          </Panel>
          <Panel title="Fatigue / Overload Risk" kicker="RULE-BASED SCORE">
            {loading.prediction === 'analysis' ? <SkeletonBlock /> : <FatigueCard prediction={predictions.fatigue} />}
          </Panel>
          <Panel title="Weather Impact" kicker="RULE-BASED SCORE">
            {loading.prediction === 'analysis' ? <SkeletonBlock /> : <WeatherCard prediction={predictions.weather} />}
          </Panel>
          <Panel title="AI Race Engineer Recommendations" kicker="STRATEGY" className="wide">
            {loading.prediction === 'analysis' ? <SkeletonBlock rows={3} /> : (
              <RecommendationsPanel recommendations={predictions.recommendations} />
            )}
          </Panel>
        </>}

        {activeTab === 'live' && (
          <Panel title="Live Timing" kicker="OPENF1 · REAL-TIME" className="wide">
            <LiveTiming />
          </Panel>
        )}

        {activeTab === 'predictor' && (
          <Panel title="Pace Ranking (post-race)" kicker="FULL-RACE LAP DATA" className="wide">
            {loading.data ? <SkeletonBlock rows={5} /> : <RacePredictor data={racePredictorData} />}
          </Panel>
        )}

        {activeTab === 'strategy' && (
          <Panel title="Strategy Simulator" kicker="WHAT-IF ANALYSIS" className="wide">
            <StrategySimulator dataset={dataset} driverCode={driverCode} basePayload={payload} />
          </Panel>
        )}

      </div>

      <footer className="app-footer">
        <span>F1 AI Analytics · FastF1 + Jolpica/Ergast · Pit stop: ML model trained on real pit entries · Tyres, fatigue, weather: rule-based scores</span>
        <span className="footer-note">Biometrics: simulated. Car GPS in replay: interpolated from lap position data. All FastF1 data is real.</span>
      </footer>
    </div>
  )
}
