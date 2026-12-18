export type StatusValue = 'operational' | 'degraded' | 'disrupted' | 'insufficient_data'
export type ConfidenceValue = 'low' | 'medium' | 'high'
export type SourceType = 'packet_tracer' | 'local_probe' | 'ioda' | 'quick_test'

export interface ScopeStatus {
  scope: string
  status: StatusValue
  evidence: string[]
}

export interface Coverage {
  sample_count: number
  probe_count: number
  freshness_seconds: number | null
}

export interface RegionStatus {
  region: string
  isp: string
  overall_status: StatusValue
  domestic_status: ScopeStatus | null
  foreign_status: ScopeStatus | null
  coverage: Coverage
  confidence: ConfidenceValue
  last_updated: string | null
  mean_latency_ms: number | null
  mean_loss_pct: number | null
  dns_success_rate: number | null
  evidence: string[]
}

export interface StatusResponse {
  status: RegionStatus[]
  as_of: string
}

export interface HistoryPoint {
  timestamp: string
  value: number
  test_type: string
  result: string
  source: string
  scenario: string | null
}

export interface HistoryResponse {
  region: string
  isp: string
  metric: string
  points: HistoryPoint[]
}

export interface Incident {
  scenario: string | null
  started: string | null
  ended: string | null
  record_count: number
}

export interface EvalRow {
  region: string
  isp: string
  ground_truth: string | null
  computed_status: StatusValue
  expected_status: StatusValue | null
  pass: boolean
  evidence: string[]
}

export interface EvalScenario {
  scenario: string
  overall_pass: boolean
  rows: EvalRow[]
}
