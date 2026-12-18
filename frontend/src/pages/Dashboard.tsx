import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api } from '../api'
import type { RegionStatus } from '../types'
import { PakistanMap } from '../components/PakistanMap'
import { SidePanel } from '../components/SidePanel'
import { FilterBar, type Filters } from '../components/FilterBar'
import { HistoryChart } from '../components/HistoryChart'
import { StatusBadge } from '../components/StatusBadge'
import { STATUS_LABEL, formatLatency, formatPct } from '../utils/status'
import type { StatusValue } from '../types'

export function Dashboard() {
  const [searchParams, setSearchParams] = useSearchParams()
  const [statuses, setStatuses] = useState<RegionStatus[]>([])
  const [scenarios, setScenarios] = useState<string[]>([])
  const [selection, setSelection] = useState<{ region: string; isp: string } | null>(null)
  const [asOf, setAsOf] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [scenarioError, setScenarioError] = useState(false)
  const [refresh, setRefresh] = useState(0)
  const [timeline, setTimeline] = useState<{ scenario: string; timestamps: string[] } | null>(null)
  const [playback, setPlayback] = useState<{ scenario: string; index: number; playing: boolean } | null>(null)

  const scenario = searchParams.get('scenario') ?? 'baseline'
  const isp = searchParams.get('isp') ?? ''
  const region = searchParams.get('region') ?? ''
  const confidence = searchParams.get('confidence') ?? ''
  const testType = searchParams.get('testType') ?? ''
  const filters = { scenario, isp, region, confidence, testType }
  const frames = timeline?.scenario === scenario ? timeline.timestamps : []
  const currentPlayback = playback?.scenario === scenario ? playback : null
  const frameIndex = currentPlayback?.index ?? frames.length - 1
  const at = currentPlayback ? frames[frameIndex] : undefined
  const visibleStatuses = useMemo(
    () => statuses.filter(status => !confidence || status.confidence === confidence),
    [confidence, statuses],
  )
  const selected = visibleStatuses.find(
    status => status.region === selection?.region && status.isp === selection?.isp,
  ) ?? null

  function updateFilters(next: Filters) {
    if (next.scenario !== scenario) setPlayback(null)
    setSearchParams(Object.fromEntries(Object.entries(next).filter(([key, value]) => key === 'scenario' || value)))
  }

  useEffect(() => {
    let active = true
    setLoading(true)
    setError('')
    api.getStatus({
      scenario: scenario || undefined,
      isp: isp || undefined,
      region: region || undefined,
      since_minutes: 20,
      at,
      test_type: testType || undefined,
    })
      .then(data => {
        if (!active) return
        setStatuses(data.status)
        setAsOf(data.as_of)
      })
      .catch(() => {
        if (!active) return
        setStatuses([])
        setAsOf('')
        setError('Could not load network status. Check that the backend is running, then refresh.')
      })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [scenario, isp, region, at, testType, refresh])

  useEffect(() => {
    let active = true
    api.getScenarios()
      .then(data => { if (active) { setScenarios(data.scenarios); setScenarioError(false) } })
      .catch(() => { if (active) setScenarioError(true) })
    return () => { active = false }
  }, [refresh])

  useEffect(() => {
    if (!scenario) return
    let active = true
    api.getScenarioTimeline(scenario)
      .then(data => { if (active) setTimeline({ scenario, timestamps: data.timestamps }) })
      .catch(() => { if (active) setTimeline(null) })
    return () => { active = false }
  }, [scenario, refresh])

  const lastFrame = frames.length - 1
  useEffect(() => {
    if (!currentPlayback?.playing || loading) return
    const timer = window.setTimeout(() => {
      const nextIndex = Math.min(frameIndex + 1, lastFrame)
      setPlayback({ scenario, index: nextIndex, playing: nextIndex < lastFrame })
    }, 850)
    return () => window.clearTimeout(timer)
  }, [currentPlayback?.playing, frameIndex, lastFrame, loading, scenario])

  const handleSelect = useCallback((region: string, isp: string) => {
    setSelection({ region, isp })
  }, [])

  const statusCounts: Record<StatusValue, number> = {
    operational: 0, degraded: 0, disrupted: 0, insufficient_data: 0,
  }
  for (const status of visibleStatuses) statusCounts[status.overall_status]++

  return (
    <div className="dashboard">
      <header className="dashboard-heading">
        <div>
          <h1>Network overview</h1>
          <p>Connectivity by region and internet provider</p>
        </div>
        <div className="dashboard-actions">
          {scenario && <Link className="button button-secondary" to={`/incident/${encodeURIComponent(scenario)}`}>View incident</Link>}
          <button className="button button-primary" onClick={() => setRefresh(count => count + 1)}>Refresh</button>
        </div>
      </header>

      <div className="status-overview" aria-label="Status counts for the selected filters">
        {Object.entries(statusCounts).map(([status, count]) => (
          <div className="status-tile" data-status={status} key={status}>
            <span className="status-dot" />
            <div>
              <span className="status-tile-label">{STATUS_LABEL[status as StatusValue]}</span>
              <strong>{loading ? '—' : count}</strong>
            </div>
          </div>
        ))}
      </div>

      <section className="panel filter-panel" aria-label="Dashboard filters">
        <FilterBar filters={filters} scenarios={scenarios} onChange={updateFilters} />
        {(scenario || testType) && (
          <div className="filter-context">
            {scenario && <span>Historical snapshot: may include modeled measurements</span>}
            {asOf && frames.length <= 1 && <time dateTime={asOf}>{new Date(asOf).toLocaleString()}</time>}
            {testType && <span>Some statuses require multiple signal types.</span>}
          </div>
        )}
        {frames.length > 1 && (
          <div className="playback-controls">
            <button type="button" className="button button-secondary"
              onClick={() => setPlayback({
                scenario,
                index: frameIndex === lastFrame ? 0 : frameIndex,
                playing: !currentPlayback?.playing,
              })}>
              {currentPlayback?.playing ? 'Pause' : 'Play'}
            </button>
            <label>
              <span>Scenario time</span>
              <input type="range" min={0} max={lastFrame} value={frameIndex}
                onChange={event => setPlayback({ scenario, index: Number(event.target.value), playing: false })} />
            </label>
            <time dateTime={frames[frameIndex]}>{new Date(frames[frameIndex]).toLocaleString()}</time>
            {currentPlayback && <button type="button" className="button button-secondary" onClick={() => setPlayback(null)}>Latest</button>}
          </div>
        )}
      </section>

      {(error || scenarioError) && (
        <p role="alert" className="dashboard-error">
          {error || 'Could not load the scenario list. Check the backend, then refresh.'}
        </p>
      )}

      <div className="dashboard-grid">
        <section className="panel map-panel" aria-labelledby="map-title">
          <header className="panel-heading">
            <div>
              <h2 id="map-title">Connectivity map</h2>
              <p>Pakistan</p>
            </div>
            {loading && <span className="muted" role="status">Updating map</span>}
          </header>
          <PakistanMap
            statuses={visibleStatuses}
            selectedRegion={selected?.region || null}
            selectedIsp={filters.isp}
            onSelect={handleSelect}
          />
        </section>

        <aside className="panel detail-panel" aria-label="Region details">
          {selected ? (
            <>
              <SidePanel status={selected} onClose={() => setSelection(null)} />
              <HistoryChart
                region={selected.region}
                isp={selected.isp}
                scenario={filters.scenario || undefined}
                at={at}
              />
            </>
          ) : (
            <>
              <header className="panel-heading">
                <div>
                  <h2>Region details</h2>
                  <p>Select a region and provider to inspect its measurements.</p>
                </div>
              </header>
              <div className="region-list">
                {visibleStatuses.map(status => (
                  <button type="button" className="region-option" key={`${status.region}-${status.isp}`}
                    onClick={() => setSelection(status)}>
                    <span><strong>{status.region}</strong><small>{status.isp}</small></span>
                    <StatusBadge status={status.overall_status} />
                  </button>
                ))}
                {!visibleStatuses.length && <p className="muted">{loading ? 'Loading regions' : 'No matching regions'}</p>}
              </div>
            </>
          )}
        </aside>
      </div>

      <section className="panel measurements-panel">
        <header className="panel-heading">
          <div>
            <h2>Regional measurements</h2>
            <p>{visibleStatuses.length} region and provider pairs</p>
          </div>
          {!scenario && asOf && <time className="muted" dateTime={asOf}>{new Date(asOf).toLocaleString()}</time>}
        </header>
        <div className="table-scroll">
          <table className="measurement-table">
            <thead>
              <tr>
                {['Region', 'ISP', 'Status', 'Domestic', 'Foreign', 'Latency', 'Loss', 'Confidence', 'Samples'].map(label => (
                  <th key={label} scope="col">{label}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {visibleStatuses.map(status => (
                <tr key={`${status.region}-${status.isp}`}
                  className={selected === status ? 'selected-row' : undefined}
                  onClick={() => setSelection(status)}>
                  <th scope="row">
                    <button className="table-region" type="button" onClick={() => setSelection(status)}>
                      {status.region}<span className="sr-only"> {status.isp} details</span>
                    </button>
                  </th>
                  <td>{status.isp}</td>
                  <td><StatusBadge status={status.overall_status} /></td>
                  <td>{status.domestic_status ? <StatusBadge status={status.domestic_status.status} /> : '—'}</td>
                  <td>{status.foreign_status ? <StatusBadge status={status.foreign_status.status} /> : '—'}</td>
                  <td>{formatLatency(status.mean_latency_ms)}</td>
                  <td>{formatPct(status.mean_loss_pct)}</td>
                  <td className="capitalize">{status.confidence}</td>
                  <td>{status.coverage.sample_count}</td>
                </tr>
              ))}
              {visibleStatuses.length === 0 && !loading && !error && (
                <tr><td colSpan={9}>No data for the selected filters.</td></tr>
              )}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  )
}
