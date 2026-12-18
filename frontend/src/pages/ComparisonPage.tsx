import { useEffect, useState } from 'react'
import { api } from '../api'
import type { RegionStatus } from '../types'
import { StatusBadge } from '../components/StatusBadge'
import { HistoryChart } from '../components/HistoryChart'
import { formatLatency, formatPct, formatFreshness, CONFIDENCE_LABEL, scenarioLabel } from '../utils/status'

const REGIONS = ['Karachi', 'Lahore', 'Islamabad']
const ISPS = ['ISP-A', 'ISP-B']

export function ComparisonPage() {
  const [regionA, setRegionA] = useState('Karachi')
  const [ispA, setIspA] = useState('ISP-A')
  const [regionB, setRegionB] = useState('Lahore')
  const [ispB, setIspB] = useState('ISP-A')
  const [scenario, setScenario] = useState('baseline')
  const [scenarios, setScenarios] = useState<string[]>(['baseline'])
  const [scenarioError, setScenarioError] = useState(false)
  const [result, setResult] = useState<{ a: RegionStatus; b: RegionStatus; scenario: string } | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    api.getScenarios().then(data => setScenarios(data.scenarios)).catch(() => setScenarioError(true))
  }, [])

  function compare() {
    setLoading(true)
    setError('')
    setResult(null)
    api.getComparison({
      region_a: regionA, isp_a: ispA,
      region_b: regionB, isp_b: ispB,
      scenario: scenario || undefined,
      since_minutes: 20,
    })
      .then(data => setResult({ ...data, scenario }))
      .catch(e => setError(String(e)))
      .finally(() => setLoading(false))
  }

  return (
    <div className="p-4 max-w-5xl mx-auto">
      <h1 className="text-xl font-bold mb-3">Comparison Mode</h1>
      <p className="text-sm text-gray-400 mb-4">
        Compare two (region, ISP) pairs side by side.
      </p>

      <div className="flex flex-wrap gap-3 mb-4 items-end">
        <SideSelector label="A" region={regionA} isp={ispA}
          onRegion={setRegionA} onIsp={setIspA} />
        <div className="text-gray-500 self-center">vs</div>
        <SideSelector label="B" region={regionB} isp={ispB}
          onRegion={setRegionB} onIsp={setIspB} />

        <label className="text-xs text-gray-400 flex flex-col gap-1">
          Scenario
          <select value={scenario} onChange={e => setScenario(e.target.value)}
            className="bg-gray-800 text-gray-200 text-xs px-2 py-1 rounded border border-gray-600 w-44">
            <option value="">Recent measurements</option>
            {scenarios.map(name => <option key={name} value={name}>{scenarioLabel(name)}</option>)}
          </select>
        </label>

        <button
          onClick={compare}
          disabled={loading}
          className="bg-blue-600 hover:bg-blue-500 text-white text-sm px-4 py-2 rounded self-end"
        >
          {loading ? 'Comparing…' : 'Compare'}
        </button>
      </div>

      {(error || scenarioError) && <p role="alert" className="text-red-400 text-sm mb-3">{error || "Could not load the full scenario list."}</p>}

      {result && (
        <section aria-label="Comparison results">
          <h2 className="mb-2 font-semibold">{result.scenario ? scenarioLabel(result.scenario) : 'Recent measurements'}</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div className="min-w-0">
              <RegionCard label="A" status={result.a} />
              <HistoryChart region={result.a.region} isp={result.a.isp} scenario={result.scenario || undefined} />
            </div>
            <div className="min-w-0">
              <RegionCard label="B" status={result.b} />
              <HistoryChart region={result.b.region} isp={result.b.isp} scenario={result.scenario || undefined} />
            </div>
          </div>
        </section>
      )}
    </div>
  )
}

function SideSelector({
  label, region, isp, onRegion, onIsp
}: {
  label: string
  region: string; isp: string
  onRegion: (s: string) => void
  onIsp: (s: string) => void
}) {
  return (
    <div className="bg-gray-800 rounded p-2 text-xs flex flex-col gap-1">
      <span className="text-gray-400 font-semibold">Side {label}</span>
      <select aria-label={`Side ${label} region`} value={region} onChange={e => onRegion(e.target.value)}
        className="bg-gray-700 text-gray-200 px-2 py-1 rounded">
        {REGIONS.map(r => <option key={r}>{r}</option>)}
      </select>
      <select aria-label={`Side ${label} ISP`} value={isp} onChange={e => onIsp(e.target.value)}
        className="bg-gray-700 text-gray-200 px-2 py-1 rounded">
        {ISPS.map(i => <option key={i}>{i}</option>)}
      </select>
    </div>
  )
}

function RegionCard({ label, status: s }: { label: string; status: RegionStatus }) {
  return (
    <div className="bg-gray-900 rounded p-3 text-xs space-y-2">
      <div className="flex items-center gap-2">
        <span className="text-gray-400">Side {label}: {s.region} / {s.isp}</span>
        <StatusBadge status={s.overall_status} />
      </div>
      <div className="grid grid-cols-2 gap-1">
        <MetricRow label="Latency" value={formatLatency(s.mean_latency_ms)} />
        <MetricRow label="Loss" value={formatPct(s.mean_loss_pct)} />
        <MetricRow label="Samples" value={String(s.coverage.sample_count)} />
        <MetricRow label="Freshness" value={formatFreshness(s.coverage.freshness_seconds)} />
        <MetricRow label="Confidence" value={CONFIDENCE_LABEL[s.confidence]} />
      </div>
      {s.domestic_status && (
        <div className="flex gap-2">
          <span className="text-gray-400">Domestic</span>
          <StatusBadge status={s.domestic_status.status} />
        </div>
      )}
      {s.foreign_status && (
        <div className="flex gap-2">
          <span className="text-gray-400">Foreign</span>
          <StatusBadge status={s.foreign_status.status} />
        </div>
      )}
      {s.evidence.length > 0 && (
        <ul className="list-disc list-inside text-gray-400 space-y-0.5">
          {s.evidence.slice(0, 3).map((e, i) => <li key={i}>{e}</li>)}
        </ul>
      )}
    </div>
  )
}

function MetricRow({ label, value }: { label: string; value: string }) {
  return (
    <>
      <span className="text-gray-500">{label}</span>
      <span className="text-gray-200">{value}</span>
    </>
  )
}
