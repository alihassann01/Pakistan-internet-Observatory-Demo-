import { useEffect, useState } from 'react'
import { useParams, useSearchParams, Link } from 'react-router-dom'
import { api } from '../api'
import type { RegionStatus } from '../types'
import { StatusBadge } from '../components/StatusBadge'
import { HistoryChart } from '../components/HistoryChart'
import { scenarioLabel } from '../utils/status'

export function IncidentPage() {
  const { scenario } = useParams<{ scenario: string }>()
  const [searchParams] = useSearchParams()
  const regionParam = searchParams.get('region') || ''
  const ispParam = searchParams.get('isp') || ''

  const [statuses, setStatuses] = useState<RegionStatus[]>([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    if (!scenario) return
    api.getStatus({ scenario, since_minutes: 60 })
      .then(d => setStatuses(d.status))
      .catch(console.error)
      .finally(() => setLoading(false))
  }, [scenario])

  const shareUrl = window.location.href

  return (
    <div className="p-4 max-w-4xl mx-auto">
      <div className="flex items-center gap-3 mb-4">
        <Link to="/" className="text-blue-400 text-sm hover:underline">← Dashboard</Link>
        <h1 className="text-xl font-bold">{scenario ? scenarioLabel(scenario) : 'Incident'}</h1>
      </div>

      {/* Shareable URL */}
      <div className="bg-gray-800 rounded p-2 text-xs text-gray-400 mb-4 flex items-center gap-2">
        <span>Shareable link:</span>
        <code className="text-blue-300 break-all">{shareUrl}</code>
        <button
          onClick={() => navigator.clipboard.writeText(shareUrl)}
          className="ml-auto text-gray-500 hover:text-white"
        >Copy</button>
      </div>

      {/* Methodology */}
      <div className="bg-gray-900 rounded p-3 text-xs text-gray-400 mb-4 space-y-1">
        <p className="font-semibold text-gray-300">Methodology and sources</p>
        <p>
          Status is computed from probe measurements ingested into the PIO database.
          Records for this scenario are sourced from the Cisco Packet Tracer emulated network
          (source: <code>packet_tracer</code>) unless labelled otherwise.
        </p>
        <p>
          The status engine aggregates measurements over a rolling window and compares them
          against configured thresholds (<code>thresholds.yaml</code>). It requires
          corroboration from at least two independent signal types (ping, DNS, HTTP) to
          classify a region as disrupted. Missing data is always shown as "insufficient data",
          never as disrupted or offline.
        </p>
        <p>
          Accuracy is limited to region/province level. The emulated network is a simplified
          model and does not represent Pakistan's real infrastructure.
        </p>
      </div>

      {loading ? (
        <p className="text-gray-400">Loading…</p>
      ) : (
        <>
          <div className="overflow-x-auto mb-4">
            <table className="text-xs w-full">
              <thead>
                <tr className="text-gray-500 border-b border-gray-700">
                  <th className="text-left pb-1 pr-3">Region</th>
                  <th className="text-left pb-1 pr-3">ISP</th>
                  <th className="text-left pb-1 pr-3">Status</th>
                  <th className="text-left pb-1 pr-3">Domestic</th>
                  <th className="text-left pb-1 pr-3">Foreign</th>
                  <th className="text-left pb-1">Evidence</th>
                </tr>
              </thead>
              <tbody>
                {statuses.map((s, i) => (
                  <tr key={i} className="border-b border-gray-800">
                    <td className="py-1 pr-3">{s.region}</td>
                    <td className="py-1 pr-3 text-gray-400">{s.isp}</td>
                    <td className="py-1 pr-3"><StatusBadge status={s.overall_status} /></td>
                    <td className="py-1 pr-3">
                      {s.domestic_status
                        ? <StatusBadge status={s.domestic_status.status} />
                        : '—'}
                    </td>
                    <td className="py-1 pr-3">
                      {s.foreign_status
                        ? <StatusBadge status={s.foreign_status.status} />
                        : '—'}
                    </td>
                    <td className="py-1 text-gray-500 max-w-xs">
                      {s.evidence.slice(0, 2).join(' · ')}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {regionParam && ispParam && (
            <HistoryChart region={regionParam} isp={ispParam} scenario={scenario} />
          )}
        </>
      )}
    </div>
  )
}
