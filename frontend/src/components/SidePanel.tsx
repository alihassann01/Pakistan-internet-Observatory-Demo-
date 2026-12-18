import type { RegionStatus } from '../types'
import { StatusBadge } from './StatusBadge'
import {
  CONFIDENCE_LABEL,
  formatFreshness, formatLatency, formatPct
} from '../utils/status'

interface Props {
  status: RegionStatus | null
  onClose: () => void
}

export function SidePanel({ status, onClose }: Props) {
  if (!status) {
    return (
      <div className="region-details">
        <p className="text-gray-400 text-sm">Select a region on the map to see details.</p>
      </div>
    )
  }

  const { overall_status, domestic_status, foreign_status, coverage, confidence,
          last_updated, mean_latency_ms, mean_loss_pct, dns_success_rate, evidence,
          region, isp } = status

  return (
    <div className="region-details">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="region-details-title">{region}</h2>
          <span className="muted">{isp}</span>
        </div>
        <button type="button" aria-label="Close region details" onClick={onClose} className="button button-secondary detail-close">×</button>
      </div>

      <div className="flex items-center gap-2">
        <span className="muted">Status</span>
        <StatusBadge status={overall_status} />
      </div>

      {/* Scope breakdown */}
      {domestic_status && (
        <div className="data-block">
          <div className="flex justify-between">
            <span className="muted">Domestic</span>
            <StatusBadge status={domestic_status.status} />
          </div>
          {foreign_status && (
            <div className="flex justify-between">
              <span className="muted">Foreign/international</span>
              <StatusBadge status={foreign_status.status} />
            </div>
          )}
        </div>
      )}

      {/* Metrics */}
      <div className="data-block">
        <MetricRow label="Mean latency" value={formatLatency(mean_latency_ms)} />
        <MetricRow label="Packet loss" value={formatPct(mean_loss_pct)} />
        <MetricRow
          label="DNS success"
          value={dns_success_rate !== null ? `${(dns_success_rate * 100).toFixed(0)}%` : '—'}
        />
      </div>

      {/* Coverage + confidence — shown SEPARATELY per proposal */}
      <div className="data-block">
        <div className="block-title">Coverage</div>
        <MetricRow label="Samples" value={String(coverage.sample_count)} />
        <MetricRow label="Probe types" value={String(coverage.probe_count)} />
        <MetricRow label="Freshness" value={formatFreshness(coverage.freshness_seconds)} />
        <div className="block-title">Confidence</div>
        <span className="metric-value">{CONFIDENCE_LABEL[confidence]}</span>
      </div>

      {/* Evidence */}
      {evidence.length > 0 && (
        <div className="data-block">
          <div className="block-title">Evidence</div>
          <ul className="evidence-list">
            {evidence.map((e, i) => <li key={i}>{e}</li>)}
          </ul>
        </div>
      )}

      {/* Last updated + honesty note */}
      {last_updated && (
        <p className="muted">
          Last updated: {new Date(last_updated).toLocaleString()}
        </p>
      )}
      <p className="muted">
        Status is based on measured evidence only. Missing data is shown as grey, not disrupted.
        Accuracy is limited to region/province level.
      </p>
    </div>
  )
}

function MetricRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex justify-between">
      <span className="muted">{label}</span>
      <span className="metric-value">{value}</span>
    </div>
  )
}
