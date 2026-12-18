import { useEffect, useState } from 'react'
import { api } from '../api'

export function IodaPage() {
  const [data, setData]       = useState<any>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError]     = useState('')

  const [refresh, setRefresh] = useState(0)

  useEffect(() => {
    let active = true
    api.getIoda(refresh > 0)
      .then(result => { if (active) setData(result) })
      .catch(() => { if (active) setError('Could not reach the observatory backend.') })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [refresh])

  function load() {
    setLoading(true)
    setError('')
    setRefresh(count => count + 1)
  }

  const meta = data?._meta ?? {}
  const signals = data?.signals ?? []
  const isLive = meta.source === 'ioda_live'
  const source = isLive ? 'Live IODA feed'
    : meta.source === 'ioda_cached_snapshot' ? 'Last fetched snapshot'
    : meta.source === 'ioda_reference_snapshot' ? 'Bundled reference data'
    : 'IODA unavailable'

  return (
    <div className="p-4 max-w-4xl mx-auto">
      <div className="flex items-center justify-between mb-2">
        <h1 className="text-xl font-bold">IODA — Pakistan Outage Signals</h1>
        <button onClick={load} disabled={loading}
          className="text-xs text-blue-400 hover:text-blue-300 border border-blue-800 px-3 py-1 rounded">
          ↻ Refresh
        </button>
      </div>
      <p className="text-sm text-gray-400 mb-3">
        Signals from the Internet Outage Detection and Analysis project (CAIDA / Georgia Tech),
        fetched via their public API for the last 24 hours.
      </p>

      {loading && <p role="status" className="mb-4 text-sm text-gray-500">Fetching IODA data...</p>}
      {error && <p role="alert" className="mb-4 text-sm text-red-400">{error}</p>}
      {data && (
        <div className={`rounded p-3 text-xs mb-4 border ${
          isLive
            ? 'bg-green-900 bg-opacity-20 border-green-700 text-green-300'
            : 'bg-amber-900 bg-opacity-20 border-amber-700 text-amber-300'
        }`}>
          <strong>{source}</strong>
          {meta.fetched_at && (
            <span className="ml-3 text-gray-500">Fetched {new Date(meta.fetched_at).toLocaleString()}</span>
          )}
          {meta.warning && <p className="mt-1">{meta.warning}</p>}
        </div>
      )}

      {!loading && data && signals.length === 0 && (
        <p className="bg-gray-900 rounded p-4 text-sm text-gray-500">
          {isLive ? 'IODA returned no signal series for this time window.' : 'No saved signal series are available.'}{' '}
          <a href="https://ioda.inetintel.cc.gatech.edu/country/PK"
            target="_blank" rel="noreferrer" className="text-blue-400 hover:underline">Open IODA Pakistan</a>
        </p>
      )}
      {signals.length > 0 && (
        <div className="space-y-3">
          {signals.map((sig: any, i: number) => (
            <div key={i} className="bg-gray-900 rounded p-3 text-xs border border-gray-700">
              <div className="flex flex-wrap gap-4 mb-2">
                <span>
                  <span className="text-gray-500">Entity: </span>
                  <strong>{sig.entity_name || sig.entity_code}</strong>
                  <span className="text-gray-600 ml-1">({sig.entity_type})</span>
                </span>
                <span>
                  <span className="text-gray-500">Datasource: </span>
                  <strong>{sig.datasource}</strong>{sig.subtype && sig.subtype !== sig.datasource && <span className="text-gray-500"> ({sig.subtype})</span>}
                </span>
                <span className="text-gray-500">
                  {sig.from ? new Date(sig.from * 1000).toLocaleString() : ''}
                  {' → '}
                  {sig.until ? new Date(sig.until * 1000).toLocaleString() : ''}
                </span>
              </div>

              {/* Scores */}
              <div className="flex flex-wrap gap-4">
                {sig.alert_score !== null && sig.alert_score !== undefined && (
                  <Score label="Alert score" value={sig.alert_score} />
                )}
                {sig.bgp_score !== null && sig.bgp_score !== undefined && (
                  <Score label="BGP score" value={sig.bgp_score} />
                )}
                {sig.ping_score !== null && sig.ping_score !== undefined && (
                  <Score label="Ping score" value={sig.ping_score} />
                )}
                {sig.ucsd_score !== null && sig.ucsd_score !== undefined && (
                  <Score label="UCSD-NT score" value={sig.ucsd_score} />
                )}
                {sig.native_score !== null && sig.native_score !== undefined && (
                  <Score label="Native score" value={sig.native_score} />
                )}
              </div>

              {sig.values?.length > 0 && (
                <p className="text-gray-600 mt-1">{sig.values.filter((value: unknown) => typeof value === 'number').length} observed samples</p>
              )}
            </div>
          ))}
        </div>
      )}

      <div className="mt-4 text-xs text-gray-600 space-y-1">
        <p>
          IODA data used under their public access terms. See{' '}
          <a href="https://www.caida.org/projects/ioda/"
             className="text-blue-400 hover:underline" target="_blank" rel="noreferrer">
            caida.org/projects/ioda
          </a>.
        </p>
        <p>OONI, RIPE Atlas and Cloudflare Radar integration are listed as future work.</p>
      </div>
    </div>
  )
}

function Score({ label, value }: { label: string; value: number }) {
  const isAlert = value > 0
  return (
    <div className={`flex gap-1 items-center px-2 py-0.5 rounded ${
      isAlert ? 'bg-red-900 bg-opacity-40 text-red-300' : 'bg-gray-800 text-gray-400'
    }`}>
      <span>{label}:</span>
      <span className="font-mono font-semibold">{value.toFixed ? value.toFixed(1) : value}</span>
    </div>
  )
}
