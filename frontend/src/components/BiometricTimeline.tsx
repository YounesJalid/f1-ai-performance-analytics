import { useMemo } from 'react'
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, ReferenceLine, Legend,
} from 'recharts'
import type { DotItemDotProps } from 'recharts'
import type { BiometricTimelineResponse } from '../api'

const COMPOUND_COLORS: Record<string, string> = {
  SOFT: '#e8002d', MEDIUM: '#ffd700', HARD: '#e8e8e8', INTER: '#43b02a', WET: '#0067ff',
}

function ChartBlock({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="blt-block">
      <div className="blt-block-title">{title}</div>
      {children}
    </div>
  )
}

export function BiometricTimeline({ data }: { data: BiometricTimelineResponse | null }) {
  const { laps, pitLaps, stats } = useMemo(() => {
    if (!data?.laps.length) return { laps: [], pitLaps: [], stats: null }
    const laps = data.laps
    const pitLaps = laps.filter(l => l.pit_in).map(l => l.lap)
    const hrVals = laps.map(l => l.heart_rate)
    const olVals = laps.map(l => l.overload_score)
    const gVals  = laps.map(l => l.g_total_max ?? 0).filter(Boolean)
    const stats = {
      hr_max:  Math.max(...hrVals).toFixed(0),
      hr_avg:  (hrVals.reduce((a,b)=>a+b,0)/hrVals.length).toFixed(0),
      ol_max:  Math.max(...olVals).toFixed(2),
      g_max:   gVals.length ? Math.max(...gVals).toFixed(2) : '—',
    }
    return { laps, pitLaps, stats }
  }, [data])

  if (!laps.length) return (
    <div className="chart-empty">Run AI Analysis then select a driver to see biometric trends</div>
  )

  const MARGIN = { top: 4, right: 20, bottom: 4, left: 52 }
  const AXIS = { fill: '#6b7280', fontSize: 10 }
  const GRID = { strokeDasharray: '3 3', stroke: 'rgba(255,255,255,0.06)' }

  const pitLines = pitLaps.map(lap => (
    <ReferenceLine key={lap} x={lap} stroke="#ffd700" strokeDasharray="4 2" strokeWidth={1}
      label={{ value: 'PIT', position: 'top', fill: '#ffd700', fontSize: 7 }} />
  ))

  return (
    <div className="blt-wrap">
      {/* Summary strip */}
      <div className="blt-summary">
        {[
          { label: 'Peak HR',     val: `${stats!.hr_max} bpm`, color: '#ff4fbf' },
          { label: 'Avg HR',      val: `${stats!.hr_avg} bpm`, color: '#ff4fbf' },
          { label: 'Peak Overload', val: `${(+stats!.ol_max*100).toFixed(0)}%`, color: '#b784ff' },
          { label: 'Peak G-Force',  val: `${stats!.g_max}G`,   color: '#e10600' },
          { label: 'Pit Stops',   val: String(pitLaps.length), color: '#ffd700' },
        ].map(({ label, val, color }) => (
          <div key={label} className="blt-sum-item">
            <span className="blt-sum-label">{label}</span>
            <span className="blt-sum-val" style={{ color }}>{val}</span>
          </div>
        ))}
      </div>

      {/* ── Heart Rate ── */}
      <ChartBlock title="❤ Heart Rate (estimated BPM)">
        <ResponsiveContainer width="100%" height={130}>
          <LineChart data={laps} margin={MARGIN}>
            <CartesianGrid {...GRID} />
            <XAxis dataKey="lap" tick={AXIS} />
            <YAxis tick={AXIS} domain={[100, 200]} unit=" bpm" width={50} />
            <Tooltip contentStyle={{ background:'#13131f', border:'1px solid rgba(255,255,255,0.1)', borderRadius:8, fontSize:11 }}
              formatter={(v:unknown) => [`${(v as number).toFixed(0)} bpm`, 'Heart Rate']} labelFormatter={l=>`Lap ${l}`} />
            {pitLines}
            <ReferenceLine y={170} stroke="#e10600" strokeDasharray="4 2" strokeWidth={1}
              label={{ value: 'High Risk', position: 'right', fill: '#e10600', fontSize: 8 }} />
            <ReferenceLine y={155} stroke="#ffd700" strokeDasharray="4 2" strokeWidth={1}
              label={{ value: 'Moderate', position: 'right', fill: '#ffd700', fontSize: 8 }} />
            <Line isAnimationActive={false} type="monotone" dataKey="heart_rate" stroke="#ff4fbf" strokeWidth={2} dot={false} connectNulls />
          </LineChart>
        </ResponsiveContainer>
      </ChartBlock>

      {/* ── Overload Score ── */}
      <ChartBlock title="⚡ Driver Overload Score">
        <ResponsiveContainer width="100%" height={130}>
          <LineChart data={laps} margin={MARGIN}>
            <CartesianGrid {...GRID} />
            <XAxis dataKey="lap" tick={AXIS} />
            <YAxis tick={AXIS} domain={[0, 1]} tickFormatter={v=>`${(v*100).toFixed(0)}%`} width={50} />
            <Tooltip contentStyle={{ background:'#13131f', border:'1px solid rgba(255,255,255,0.1)', borderRadius:8, fontSize:11 }}
              formatter={(v:unknown) => [`${((v as number)*100).toFixed(1)}%`, 'Overload']} labelFormatter={l=>`Lap ${l}`} />
            {pitLines}
            <ReferenceLine y={0.7} stroke="#e10600" strokeDasharray="4 2" strokeWidth={1}
              label={{ value: 'High Risk', position: 'right', fill: '#e10600', fontSize: 8 }} />
            <ReferenceLine y={0.4} stroke="#ffd700" strokeDasharray="4 2" strokeWidth={1}
              label={{ value: 'Moderate', position: 'right', fill: '#ffd700', fontSize: 8 }} />
            <Line isAnimationActive={false} type="monotone" dataKey="overload_score" stroke="#b784ff" strokeWidth={2} dot={false} connectNulls />
          </LineChart>
        </ResponsiveContainer>
      </ChartBlock>

      {/* ── G-Force ── */}
      <ChartBlock title="🔄 G-Force (max per lap)">
        <ResponsiveContainer width="100%" height={130}>
          <LineChart data={laps} margin={MARGIN}>
            <CartesianGrid {...GRID} />
            <XAxis dataKey="lap" tick={AXIS} />
            <YAxis tick={AXIS} domain={[0, 8]} unit="G" width={50} />
            <Tooltip contentStyle={{ background:'#13131f', border:'1px solid rgba(255,255,255,0.1)', borderRadius:8, fontSize:11 }}
              formatter={(v:unknown, name?:string|number) => [`${(v as number).toFixed(2)}G`, String(name ?? '')]} labelFormatter={l=>`Lap ${l}`} />
            <Legend wrapperStyle={{ fontSize:9 }} />
            {pitLines}
            <ReferenceLine y={5.5} stroke="#e10600" strokeDasharray="4 2" strokeWidth={1}
              label={{ value: 'Braking limit', position: 'right', fill: '#e10600', fontSize: 8 }} />
            <Line isAnimationActive={false} type="monotone" dataKey="g_total_max" name="G Total (max)" stroke="#e10600" strokeWidth={2} dot={false} connectNulls />
            <Line isAnimationActive={false} type="monotone" dataKey="lon_g_max"   name="Longitudinal G" stroke="#ff8800" strokeWidth={1.5} dot={false} strokeDasharray="4 2" connectNulls />
            <Line isAnimationActive={false} type="monotone" dataKey="lat_g_max"   name="Lateral G" stroke="#00d2ff" strokeWidth={1.5} dot={false} strokeDasharray="4 2" connectNulls />
          </LineChart>
        </ResponsiveContainer>
      </ChartBlock>

      {/* ── Lap time + tyre age ── */}
      <ChartBlock title="🏎 Lap Time & Tyre Age">
        <ResponsiveContainer width="100%" height={130}>
          <LineChart data={laps} margin={MARGIN}>
            <CartesianGrid {...GRID} />
            <XAxis dataKey="lap" tick={AXIS} />
            <YAxis yAxisId="lt" tick={AXIS} unit="s" width={50} domain={['auto','auto']} />
            <YAxis yAxisId="ta" orientation="right" tick={AXIS} unit=" lps" width={40} />
            <Tooltip contentStyle={{ background:'#13131f', border:'1px solid rgba(255,255,255,0.1)', borderRadius:8, fontSize:11 }}
              labelFormatter={l=>`Lap ${l}`}
              formatter={(v:unknown, name?:string|number) => name === 'Lap Time' ? [`${(v as number).toFixed(3)}s`, name] : [`${v} laps`, String(name ?? '')]} />
            <Legend wrapperStyle={{ fontSize:9 }} />
            {pitLines}
            <Line isAnimationActive={false} yAxisId="lt" type="monotone" dataKey="lap_time" name="Lap Time" stroke="#00ff88" strokeWidth={1.5} dot={(p: DotItemDotProps) => {
              const cmpd = laps[p.index]?.compound ?? ''
              const col = COMPOUND_COLORS[cmpd] ?? '#6b7280'
              return <circle key={`lap-dot-${p.index}`} cx={p.cx} cy={p.cy} r={3} fill={col} stroke="none" />
            }} connectNulls />
            <Line isAnimationActive={false} yAxisId="ta" type="stepAfter" dataKey="tyre_age" name="Tyre Age" stroke="#6b7280" strokeWidth={1} dot={false} strokeDasharray="3 3" connectNulls />
          </LineChart>
        </ResponsiveContainer>
      </ChartBlock>
    </div>
  )
}
