export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, '') || 'http://127.0.0.1:8000'

export type DatasetId = string

export type SeasonOption = {
  season: number
  available: boolean
  message?: string | null
}

export type RaceOption = {
  dataset: DatasetId
  season: number
  grand_prix: string
  race_slug: string
  session: string
  session_name: string
  available: boolean
  circuit_name?: string | null
  country?: string | null
  location?: string | null
  circuit_length_km?: number | null
  laps?: number | null
}

export type SessionOption = {
  id: string
  label: string
  available: boolean
  dataset?: DatasetId | null
}

export type CircuitCorner = {
  X?: number | null
  Y?: number | null
  Number?: number | null
  Letter?: string | null
  Angle?: number | null
  Distance?: number | null
}

export type CircuitInfo = {
  dataset: DatasetId
  season?: number | null
  grand_prix?: string | null
  session?: string | null
  session_name?: string | null
  circuit_name?: string | null
  country?: string | null
  location?: string | null
  circuit_length_km?: number | null
  laps?: number | null
  corners?: number | null
  map_available: boolean
  source: string
}

export type CircuitMapResponse = {
  dataset: DatasetId
  map_available: boolean
  message?: string | null
  source: string
  corners: CircuitCorner[]
  marshal_lights: CircuitCorner[]
  rotation?: number | null
}

export type Driver = {
  code: string
  driver_number?: number | null
  full_name?: string | null
  team?: string | null
}

export type DriverProfile = Driver & {
  nationality?: string | null
  seasons_available: number[]
  championships?: number | null
  profile_note?: string | null
}

export type Lap = {
  driver_code: string
  lap_number: number
  lap_time_seconds?: number | null
  compound?: string | null
  tyre_age?: number | null
  position?: number | null
}

export type WeatherPoint = {
  air_temp?: number | null
  track_temp?: number | null
  humidity?: number | null
  wind_speed?: number | null
  rainfall?: boolean | null
}

export type TelemetryFrame = {
  t: number
  distance?: number | null
  distance_fraction?: number | null
  distance_total?: number | null
  speed?: number | null
  throttle?: number | null
  brake?: boolean | null
  brake_pct?: number | null
  rpm?: number | null
  drs?: number | null
  gear?: number | null
  n_gear?: number | null
}

export type TelemetryResponse = {
  telemetry_available?: boolean
  dataset?: string
  driver_code?: string
  lap_number?: number | null
  lap_time_seconds?: number | null
  message?: string | null
  reason?: string
  available_drivers?: string[]
  summary: {
    frame_count?: number
    duration_ms?: number
    max_speed?: number
  }
  frames: TelemetryFrame[]
}

export type TelemetryDriversResponse = {
  dataset: DatasetId
  drivers: string[]
}

export type PredictionPayload = {
  dataset: DatasetId
  driver_code: string
  current_lap: number
  tyre_age: number
  lap_time_delta: number
  average_sector_time: number
  tyre_compound: string
  track_temperature: number
  air_temperature: number
  humidity: number
  wind_speed: number
  rainfall: boolean
  gap_to_driver_ahead: number
  gap_to_driver_behind: number
  speed_loss: number
  braking_intensity: number
  high_speed_exposure: number
  race_duration: number
  lap_inconsistency: number
  stint_length: number
  total_laps?: number
}

export type PitStopPrediction = {
  action: 'PIT_NOW' | 'STAY_OUT'
  best_pit_stop_lap: number
  estimated_performance_gain: number
  confidence: number
  pit_next_lap_probability?: number | null
  decision_threshold?: number | null
  model_source?: string | null
  estimate_method?: string | null
}

export type CategoryPrediction = {
  category: 'LOW' | 'MEDIUM' | 'HIGH'
  score: number
  factors: Record<string, number | string | boolean>
  method?: string | null
}

export type WeatherPrediction = {
  weather_strategy_risk_score: number
  recommended_tyre_strategy: string
  factors: Record<string, number | string | boolean>
  method?: string | null
}

export type Recommendation = {
  message: string
  priority: 'LOW' | 'MEDIUM' | 'HIGH'
  type: string
  timing_urgency: 'NOW' | 'SOON' | 'MONITOR'
  details: Record<string, unknown>
}

export type RaceAnalysis = {
  driver_code: string
  current_lap: number
  pitstop: PitStopPrediction
  tyre_degradation: CategoryPrediction
  fatigue_risk: CategoryPrediction
  weather_impact: WeatherPrediction
  recommendations: Recommendation[]
}

export type RaceSequenceRow = {
  driver_code: string
  lap_number: number | null
  position?: number | null
  lap_time_seconds?: number | null
  gap_to_leader?: number | null
  compound?: string | null
  tyre_age?: number | null
  pit_in?: boolean | null
  pit_out?: boolean | null
  sector1_seconds?: number | null
  sector2_seconds?: number | null
  sector3_seconds?: number | null
}

export type RaceSequenceResponse = {
  dataset: DatasetId
  source: string
  rows: RaceSequenceRow[]
}

export type LapHeatmapResponse = {
  dataset: DatasetId
  source: string
  laps: number[]
  drivers: string[]
  rows: {
    driver_code: string
    cells: { lap_number: number; lap_time_seconds?: number | null; delta?: number | null }[]
  }[]
}

export type DataAvailabilityResponse = {
  seasons: { season: number; available: boolean; message?: string | null }[]
  index_available: boolean
  index_path: string
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      headers: {
        'Content-Type': 'application/json',
        ...options?.headers,
      },
      ...options,
    })
  } catch {
    throw new Error('Race data service is unavailable. Showing demo-grade fallback data where possible.')
  }

  if (!response.ok) {
    const detail = await response.text().catch(() => '')
    let message = `Request failed with ${response.status}`
    try {
      const parsed = JSON.parse(detail) as { detail?: string; message?: string }
      message = parsed.message || parsed.detail || message
    } catch {
      message = detail || message
    }
    throw new Error(message.length > 180 ? 'The race data service returned an error. Please retry or use fallback demo data.' : message)
  }

  return response.json() as Promise<T>
}

export const api = {
  seasons: () => request<SeasonOption[]>('/seasons'),
  datasets: () => request<unknown>('/datasets'),
  dataAvailability: () => request<DataAvailabilityResponse>('/data-availability'),
  collectSession: (season: number, race: string, session = 'R') =>
    request<{ status: string; message: string }>(`/collect-session?season=${season}&race=${encodeURIComponent(race)}&session=${session}`, {
      method: 'POST',
    }),
  races: (season: number) => request<RaceOption[]>(`/races?season=${season}`),
  sessions: (dataset: DatasetId) => request<SessionOption[]>(`/sessions?dataset=${dataset}`),
  driverProfiles: (dataset: DatasetId) => request<DriverProfile[]>(`/driver-profiles?dataset=${dataset}`),
  driverProfile: (dataset: DatasetId, driverCode: string) =>
    request<DriverProfile>(`/driver-profile?dataset=${dataset}&driver_code=${driverCode}`),
  circuit: (dataset: DatasetId) => request<CircuitInfo>(`/circuit?dataset=${dataset}`),
  circuitMap: (dataset: DatasetId) => request<CircuitMapResponse>(`/circuit-map?dataset=${dataset}`),
  raceSequence: (dataset: DatasetId) => request<RaceSequenceResponse>(`/race-sequence?dataset=${dataset}`),
  raceTrace: (dataset: DatasetId) => request<RaceSequenceResponse>(`/race-trace?dataset=${dataset}`),
  lapHeatmap: (dataset: DatasetId) => request<LapHeatmapResponse>(`/lap-heatmap?dataset=${dataset}`),
  replay: (dataset: DatasetId) => request<RaceSequenceResponse>(`/replay?dataset=${dataset}`),
  drivers: (dataset: DatasetId) => request<Driver[]>(`/drivers?dataset=${dataset}`),
  telemetryDrivers: (dataset: DatasetId) => request<TelemetryDriversResponse>(`/telemetry-drivers?dataset=${dataset}`),
  laps: (dataset: DatasetId, driverCode: string) =>
    request<Lap[]>(`/laps?dataset=${dataset}&driver_code=${driverCode}&limit=120`),
  weather: (dataset: DatasetId) => request<WeatherPoint[]>(`/weather?dataset=${dataset}&limit=120`),
  telemetry: (dataset: DatasetId, driverCode: string) =>
    request<TelemetryResponse>(`/telemetry?dataset=${dataset}&driver_code=${driverCode}&limit=900`),
  telemetryComparison: (dataset: DatasetId, driverA: string, driverB: string) =>
    request<unknown>(`/telemetry-comparison?dataset=${dataset}&driver_a=${driverA}&driver_b=${driverB}&limit=900`),
  pitstop: (payload: PredictionPayload) =>
    request<PitStopPrediction>('/pitstop-prediction', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  tyre: (payload: PredictionPayload) =>
    request<CategoryPrediction>('/tyre-degradation', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  fatigue: (payload: PredictionPayload) =>
    request<CategoryPrediction>('/fatigue-risk', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  weatherImpact: (payload: PredictionPayload) =>
    request<WeatherPrediction>('/weather-impact', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  recommendations: (payload: PredictionPayload) =>
    request<Recommendation[]>('/recommendations', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  gapChart: (dataset: DatasetId) => request<GapChartResponse>(`/gap-chart?dataset=${dataset}`),
  sectorDelta: (dataset: DatasetId, driverA: string, driverB: string) =>
    request<SectorDeltaResponse>(`/sector-delta?dataset=${dataset}&driver_a=${driverA}&driver_b=${driverB}`),
  seasonComparison: (season: number, driverA: string, driverB: string) =>
    request<SeasonComparisonResponse>(`/season-comparison?season=${season}&driver_a=${driverA}&driver_b=${driverB}`),
  liveTiming: () => request<LiveTimingResponse>('/live-timing'),
  racePredictor: (dataset: DatasetId) => request<RacePredictorResponse>(`/race-predictor?dataset=${dataset}`),
  pitProbabilities: (dataset: DatasetId) => request<PitProbabilityResponse>(`/pit-probabilities?dataset=${dataset}`),
  biometricTimeline: (dataset: DatasetId, driver: string) =>
    request<BiometricTimelineResponse>(`/biometric-timeline?dataset=${dataset}&driver=${driver}`),
  fatigueHeatmap: (dataset: DatasetId) =>
    request<FatigueHeatmapResponse>(`/fatigue-heatmap?dataset=${dataset}`),
  raceAnalysis: (payload: PredictionPayload) =>
    request<RaceAnalysis>('/race-analysis', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
}

export type GapChartRow = { driver: string; lap: number; gap: number; race_time: number }
export type GapChartResponse = { dataset: string; rows: GapChartRow[] }

export type SectorDeltaRow = {
  lap: number
  s1_a?: number | null; s1_b?: number | null; s1_delta?: number | null
  s2_a?: number | null; s2_b?: number | null; s2_delta?: number | null
  s3_a?: number | null; s3_b?: number | null; s3_delta?: number | null
}
export type SectorDeltaResponse = { dataset: string; driver_a: string; driver_b: string; rows: SectorDeltaRow[] }

export type SeasonRace = {
  dataset: string; grand_prix: string
  driver_a: { position: number | null; fastest_lap: number | null; laps: number }
  driver_b: { position: number | null; fastest_lap: number | null; laps: number }
}
export type SeasonComparisonResponse = { season: number; driver_a: string; driver_b: string; races: SeasonRace[] }

export type LiveDriver = {
  driver_number: number; position: number | null; gap_to_leader: string | null
  interval: string | null; compound: string | null; tyre_age: number | null; pit_stops: number
}
export type LiveTimingResponse = {
  live: boolean
  session: { name: string; circuit: string; country: string; date: string; key: number } | null
  drivers: LiveDriver[]
  error?: string
}

export type RacePrediction = {
  driver: string; predicted_position: number; score: number
  avg_lap_time: number; best_lap_time: number; consistency_std: number; actual_finish: number
}
export type RacePredictorResponse = { dataset: string; predictions: RacePrediction[]; message?: string }

export type BiometricLap = {
  lap: number; lap_time: number; heart_rate: number; overload_score: number
  physical_load: number; heat_stress: number; race_duration_s: number
  tyre_age: number; compound: string; pit_in: boolean
  lon_g_max?: number; lat_g_max?: number; g_total_max?: number; g_total_avg?: number
}
export type BiometricTimelineResponse = { dataset: string; driver: string; laps: BiometricLap[] }

export type FatigueHeatmapResponse = {
  dataset: string; drivers: string[]; laps: number[]
  matrix: Record<string, Record<string, number>>
}

export type PitProbabilityRow = {
  driver_code: string
  lap_number: number
  pit_next_lap_probability: number
  alert: number
  actual_pit_next_lap: number
}
export type PitProbabilityResponse = {
  dataset: string
  available: boolean
  source: string | null
  target: string
  race_metrics: {
    rows: number; pit_stops: number; alerts: number; true_alerts: number
    precision: number; recall: number; pr_auc: number | null; prevalence: number; threshold: number
  } | null
  cv_reference: { pr_auc: number; prevalence: number; precision: number; recall: number } | null
  rows: PitProbabilityRow[]
}
