const API = "http://127.0.0.1:8000";

const els = {
  apiDot: document.getElementById("apiDot"),
  apiStatus: document.getElementById("apiStatus"),
  dataset: document.getElementById("dataset"),
  driver: document.getElementById("driver"),
  currentLap: document.getElementById("currentLap"),
  tyreAge: document.getElementById("tyreAge"),
  lapDelta: document.getElementById("lapDelta"),
  speedLoss: document.getElementById("speedLoss"),
  compound: document.getElementById("compound"),
  refreshBtn: document.getElementById("refreshBtn"),
  analyzeBtn: document.getElementById("analyzeBtn"),
  canvas: document.getElementById("telemetryCanvas"),
  playPauseBtn: document.getElementById("playPauseBtn"),
  playbackSpeed: document.getElementById("playbackSpeed"),
  telemetryProgress: document.getElementById("telemetryProgress"),
  frameCount: document.getElementById("frameCount"),
  speedValue: document.getElementById("speedValue"),
  throttleValue: document.getElementById("throttleValue"),
  brakeValue: document.getElementById("brakeValue"),
  rpmValue: document.getElementById("rpmValue"),
  engineerMessage: document.getElementById("engineerMessage"),
  priorityBadge: document.getElementById("priorityBadge"),
  recommendationList: document.getElementById("recommendationList"),
  pitAction: document.getElementById("pitAction"),
  pitDetail: document.getElementById("pitDetail"),
  tyreRisk: document.getElementById("tyreRisk"),
  tyreDetail: document.getElementById("tyreDetail"),
  fatigueRisk: document.getElementById("fatigueRisk"),
  fatigueDetail: document.getElementById("fatigueDetail"),
  weatherRisk: document.getElementById("weatherRisk"),
  weatherDetail: document.getElementById("weatherDetail"),
  lapsTable: document.getElementById("lapsTable"),
  weatherTable: document.getElementById("weatherTable"),
};

let telemetryFrames = [];
let animationIndex = 0;
let animationHandle = null;
let isPlaying = true;
let lastFrameTime = 0;
let latestWeather = { air_temp: 25, track_temp: 35, humidity: 50, wind_speed: 3, rainfall: false };

async function api(path, options = {}) {
  const response = await fetch(`${API}${path}`, options);
  if (!response.ok) {
    throw new Error(`${response.status} ${response.statusText}`);
  }
  return response.json();
}

function setStatus(ok, text) {
  els.apiDot.classList.toggle("ok", ok);
  els.apiDot.classList.toggle("fail", !ok);
  els.apiStatus.textContent = text;
}

function numberValue(element, fallback) {
  const value = Number(element.value);
  return Number.isFinite(value) ? value : fallback;
}

function payload() {
  return {
    dataset: els.dataset.value,
    driver_code: els.driver.value,
    current_lap: numberValue(els.currentLap, 24),
    tyre_age: numberValue(els.tyreAge, 21),
    stint_length: numberValue(els.tyreAge, 21),
    lap_time_delta: numberValue(els.lapDelta, 1.4),
    average_sector_time: 31.2,
    tyre_compound: els.compound.value,
    track_temperature: latestWeather.track_temp ?? 35,
    air_temperature: latestWeather.air_temp ?? 25,
    humidity: latestWeather.humidity ?? 50,
    wind_speed: latestWeather.wind_speed ?? 3,
    rainfall: Boolean(latestWeather.rainfall),
    gap_to_driver_ahead: 2.1,
    gap_to_driver_behind: 4.0,
    speed_loss: numberValue(els.speedLoss, 4.0),
    braking_intensity: 0.5,
    high_speed_exposure: 0.7,
    race_duration: numberValue(els.currentLap, 24) * 90,
    lap_inconsistency: 0.45,
  };
}

async function loadDrivers() {
  const drivers = await api(`/drivers?dataset=${encodeURIComponent(els.dataset.value)}`);
  els.driver.innerHTML = "";
  drivers.forEach((driver) => {
    const option = document.createElement("option");
    option.value = driver.code;
    option.textContent = driver.code;
    els.driver.appendChild(option);
  });
  if ([...els.driver.options].some((option) => option.value === "VER")) {
    els.driver.value = "VER";
  }
}

async function loadLaps() {
  const rows = await api(`/laps?dataset=${encodeURIComponent(els.dataset.value)}&driver_code=${encodeURIComponent(els.driver.value)}&limit=8`);
  els.lapsTable.innerHTML = rows.map((row) => (
    `<tr><td>${row.lap_number}</td><td>${format(row.lap_time_seconds, 3)}</td><td>${row.compound ?? "--"}</td><td>${format(row.tyre_age, 0)}</td></tr>`
  )).join("");
  const latest = rows[rows.length - 1];
  if (latest) {
    els.currentLap.value = latest.lap_number;
    els.tyreAge.value = Math.round(latest.tyre_age ?? numberValue(els.tyreAge, 1));
    if (latest.compound) els.compound.value = latest.compound;
  }
}

async function loadWeather() {
  const rows = await api(`/weather?dataset=${encodeURIComponent(els.dataset.value)}&limit=5`);
  latestWeather = rows[0] ?? latestWeather;
  els.weatherTable.innerHTML = rows.map((row) => (
    `<tr><td>${format(row.air_temp, 1)}</td><td>${format(row.track_temp, 1)}</td><td>${format(row.humidity, 0)}%</td><td>${row.rainfall ? "Yes" : "No"}</td></tr>`
  )).join("");
}

async function loadTelemetry() {
  const data = await api(`/telemetry?dataset=${encodeURIComponent(els.dataset.value)}&driver_code=${encodeURIComponent(els.driver.value)}&limit=1200`);
  telemetryFrames = data.frames ?? [];
  els.frameCount.textContent = `${telemetryFrames.length} frames`;
  els.telemetryProgress.max = Math.max(telemetryFrames.length - 1, 0);
  animationIndex = 0;
  els.telemetryProgress.value = "0";
  startAnimation();
}

function startAnimation() {
  if (animationHandle) cancelAnimationFrame(animationHandle);
  lastFrameTime = 0;
  const draw = (timestamp) => {
    drawTelemetry();
    const speed = Number(els.playbackSpeed.value) || 1;
    const frameDelayMs = 220 / speed;
    if (isPlaying && telemetryFrames.length && timestamp - lastFrameTime >= frameDelayMs) {
      animationIndex = (animationIndex + 1) % telemetryFrames.length;
      els.telemetryProgress.value = String(animationIndex);
      lastFrameTime = timestamp;
    }
    animationHandle = requestAnimationFrame(draw);
  };
  animationHandle = requestAnimationFrame(draw);
}

function drawTelemetry() {
  const ctx = els.canvas.getContext("2d");
  const width = els.canvas.width;
  const height = els.canvas.height;
  ctx.clearRect(0, 0, width, height);
  ctx.fillStyle = "#0f1418";
  ctx.fillRect(0, 0, width, height);

  ctx.strokeStyle = "#344047";
  ctx.lineWidth = 1;
  for (let i = 0; i < 6; i += 1) {
    const y = 32 + i * 50;
    ctx.beginPath();
    ctx.moveTo(36, y);
    ctx.lineTo(width - 24, y);
    ctx.stroke();
  }

  if (!telemetryFrames.length) {
    ctx.fillStyle = "#9aa6ad";
    ctx.font = "16px Arial";
    ctx.fillText("No telemetry frames loaded", 36, 60);
    return;
  }

  drawLine(ctx, "speed", "#e33b3b", 360);
  drawLine(ctx, "throttle", "#20b486", 100);
  drawLine(ctx, "rpm", "#e7a23b", 12500);

  const frame = telemetryFrames[animationIndex];
  const x = 36 + (animationIndex / Math.max(telemetryFrames.length - 1, 1)) * (width - 60);
  ctx.strokeStyle = "#f4f7f8";
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.moveTo(x, 22);
  ctx.lineTo(x, height - 28);
  ctx.stroke();

  els.speedValue.textContent = `${Math.round(frame.speed ?? 0)} km/h`;
  els.throttleValue.textContent = `${Math.round(frame.throttle ?? 0)}%`;
  els.brakeValue.textContent = frame.brake ? "On" : "Off";
  els.rpmValue.textContent = `${Math.round(frame.rpm ?? 0)}`;
}

function drawLine(ctx, key, color, maxValue) {
  const width = els.canvas.width;
  const height = els.canvas.height;
  ctx.strokeStyle = color;
  ctx.lineWidth = 2;
  ctx.beginPath();
  telemetryFrames.forEach((frame, index) => {
    const x = 36 + (index / Math.max(telemetryFrames.length - 1, 1)) * (width - 60);
    const value = Math.max(0, Math.min(Number(frame[key] ?? 0), maxValue));
    const y = height - 34 - (value / maxValue) * (height - 70);
    if (index === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  });
  ctx.stroke();
}

async function runAnalysis() {
  els.analyzeBtn.disabled = true;
  els.analyzeBtn.textContent = "Running...";
  try {
    const result = await api("/race-analysis", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload()),
    });
    renderAnalysis(result);
  } finally {
    els.analyzeBtn.disabled = false;
    els.analyzeBtn.textContent = "Run Analysis";
  }
}

function renderAnalysis(result) {
  els.pitAction.textContent = result.pitstop.action.replace("_", " ");
  els.pitDetail.textContent = `Lap ${result.pitstop.best_pit_stop_lap} | gain ${format(result.pitstop.estimated_performance_gain, 2)}s`;
  els.tyreRisk.textContent = result.tyre_degradation.category;
  els.tyreDetail.textContent = `score ${format(result.tyre_degradation.score, 2)}`;
  els.fatigueRisk.textContent = result.fatigue_risk.category;
  els.fatigueDetail.textContent = `overload ${format(result.fatigue_risk.score, 2)}`;
  els.weatherRisk.textContent = format(result.weather_impact.weather_strategy_risk_score, 2);
  els.weatherDetail.textContent = result.weather_impact.recommended_tyre_strategy;

  const first = result.recommendations[0];
  els.engineerMessage.textContent = first ? first.message : "No recommendation.";
  els.priorityBadge.textContent = first ? first.priority : "LOW";
  els.recommendationList.innerHTML = result.recommendations.map((item) => (
    `<div class="listItem"><span>${item.type}</span><strong>${item.message}</strong><span>${item.timing_urgency}</span></div>`
  )).join("");
}

function format(value, digits) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "--";
  return number.toFixed(digits);
}

async function refreshAll() {
  try {
    await api("/health");
    setStatus(true, "API online");
    await loadDrivers();
    await Promise.all([loadWeather(), loadLaps()]);
    await loadTelemetry();
    await runAnalysis();
  } catch (error) {
    setStatus(false, `API error: ${error.message}`);
  }
}

els.refreshBtn.addEventListener("click", refreshAll);
els.analyzeBtn.addEventListener("click", runAnalysis);
els.playPauseBtn.addEventListener("click", () => {
  isPlaying = !isPlaying;
  els.playPauseBtn.textContent = isPlaying ? "Pause" : "Play";
});
els.telemetryProgress.addEventListener("input", () => {
  animationIndex = Number(els.telemetryProgress.value);
  drawTelemetry();
});
els.dataset.addEventListener("change", refreshAll);
els.driver.addEventListener("change", async () => {
  await Promise.all([loadLaps(), loadTelemetry()]);
  await runAnalysis();
});

refreshAll();
