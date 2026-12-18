import type { StatusValue, ConfidenceValue } from '../types'

export const STATUS_COLOR: Record<StatusValue, string> = {
  operational: '#22c55e',       // green-500
  degraded: '#f59e0b',          // amber-500
  disrupted: '#ef4444',         // red-500
  insufficient_data: '#6b7280', // gray-500
}

export const STATUS_LABEL: Record<StatusValue, string> = {
  operational: 'Operational',
  degraded: 'Degraded',
  disrupted: 'Disrupted',
  insufficient_data: 'Insufficient data',
}

export const CONFIDENCE_LABEL: Record<ConfidenceValue, string> = {
  low: 'Low confidence',
  medium: 'Medium confidence',
  high: 'High confidence',
}

export function formatFreshness(seconds: number | null): string {
  if (seconds === null) return 'No data'
  if (seconds < 60) return `${Math.round(seconds)}s ago`
  if (seconds < 3600) return `${Math.round(seconds / 60)}m ago`
  return `${Math.round(seconds / 3600)}h ago`
}

export function formatLatency(ms: number | null): string {
  if (ms === null) return '—'
  return `${ms.toFixed(0)} ms`
}

export function formatPct(pct: number | null): string {
  if (pct === null) return '—'
  return `${pct.toFixed(1)}%`
}

export function scenarioLabel(s: string): string {
  return s.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase())
}
