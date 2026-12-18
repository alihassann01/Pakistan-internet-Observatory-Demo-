import axios from 'axios'
import type {
  StatusResponse, HistoryResponse, EvalScenario, Incident, RegionStatus
} from './types'

const BASE = '/api'

export const api = {
  getStatus: (params: {
    scenario?: string
    region?: string
    isp?: string
    since_minutes?: number
    at?: string
    test_type?: string
  } = {}) =>
    axios.get<StatusResponse>(`${BASE}/status`, { params }).then(r => r.data),

  getHistory: (params: {
    region: string
    isp: string
    metric?: string
    scenario?: string
    hours?: number
    at?: string
  }) =>
    axios.get<HistoryResponse>(`${BASE}/history`, { params }).then(r => r.data),

  getIncidents: (scenario?: string) =>
    axios.get<{ incidents: Incident[] }>(`${BASE}/incidents`, {
      params: scenario ? { scenario } : {}
    }).then(r => r.data),

  getScenarioTimeline: (scenario: string) =>
    axios.get<{ timestamps: string[] }>(`${BASE}/scenario-timeline`, { params: { scenario } }).then(r => r.data),

  getScenarios: () =>
    axios.get<{ scenarios: string[] }>(`${BASE}/scenarios`).then(r => r.data),

  getEvaluation: (scenario?: string) =>
    axios.get<{ evaluation: EvalScenario[] }>(`${BASE}/evaluation`, {
      params: scenario ? { scenario } : {}
    }).then(r => r.data),

  getComparison: (params: {
    region_a: string; isp_a: string
    region_b: string; isp_b: string
    scenario?: string
    since_minutes?: number
  }) =>
    axios.get<{ a: RegionStatus; b: RegionStatus }>(`${BASE}/comparison`, { params }).then(r => r.data),

  getIoda: (refresh = false) =>
    axios.get(`${BASE}/ioda`, { params: { refresh } }).then(r => r.data),

  submitQuickTest: (payload: {
    latency_ms?: number
    http_ok: boolean
    coarse_area: string
    isp_hint?: string
    consent: boolean
  }) =>
    axios.post(`${BASE}/quick-test`, payload).then(r => r.data),
}
