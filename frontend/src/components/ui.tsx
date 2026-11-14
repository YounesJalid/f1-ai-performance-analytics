import type { ReactNode } from 'react'

export function Panel({
  title,
  kicker,
  children,
  className = '',
  action,
}: {
  title: string
  kicker?: string
  children: ReactNode
  className?: string
  action?: ReactNode
}) {
  return (
    <article className={`panel ${className}`}>
      <div className="panel-heading">
        <div>
          {kicker ? <span className="panel-kicker">{kicker}</span> : null}
          <h2>{title}</h2>
        </div>
        {action}
      </div>
      {children}
    </article>
  )
}

export function MetricCard({
  label,
  value,
  detail,
  accent,
}: {
  label: string
  value: string
  detail?: string
  accent?: string
}) {
  return (
    <article className="metric-card" style={accent ? { borderTopColor: accent } : undefined}>
      <span>{label}</span>
      <strong style={accent ? { color: accent } : undefined}>{value}</strong>
      {detail ? <small>{detail}</small> : null}
    </article>
  )
}

export function EmptyState({ title, detail }: { title: string; detail: string }) {
  return (
    <div className="empty-state">
      <strong>{title}</strong>
      <span>{detail}</span>
    </div>
  )
}

export function SkeletonBlock({ rows = 3 }: { rows?: number }) {
  return (
    <div className="skeleton-stack" aria-label="Loading">
      {Array.from({ length: rows }).map((_, i) => (
        <span key={i} style={{ width: `${70 + (i % 3) * 10}%` }} />
      ))}
    </div>
  )
}

export function RiskBadge({ level }: { level?: string }) {
  const cls = level?.toLowerCase().replace(/\s+/g, '_') || 'neutral'
  return <span className={`risk-badge risk-${cls}`}>{level || '—'}</span>
}

export function CompoundBadge({ compound }: { compound?: string | null }) {
  const c = (compound || 'UNKNOWN').toUpperCase()
  return <span className={`compound-badge compound-${c.toLowerCase()}`}>{c}</span>
}
