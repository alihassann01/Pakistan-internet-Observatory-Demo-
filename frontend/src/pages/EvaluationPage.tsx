import { useEffect, useState } from 'react'
import { api } from '../api'
import type { EvalScenario } from '../types'
import { StatusBadge } from '../components/StatusBadge'
import { scenarioLabel } from '../utils/status'

export function EvaluationPage() {
  const [data, setData] = useState<EvalScenario[]>([])
  const [error, setError] = useState(false)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    api.getEvaluation()
      .then(d => setData(d.evaluation))
      .catch(() => setError(true))
      .finally(() => setLoading(false))
  }, [])

  if (loading) return <div className="p-4 text-gray-400">Loading evaluation…</div>

  if (error) return <p role="alert" className="p-4 text-red-300">Could not load evaluation. Check that the backend is running.</p>

  const totalRows = data.flatMap(s => s.rows).filter(r => r.expected_status !== null)
  const passedRows = totalRows.filter(r => r.pass)

  return (
    <div className="p-4 max-w-5xl mx-auto">
      <h1 className="text-xl font-bold mb-1">Evaluation</h1>
      <p className="text-sm text-gray-400 mb-3">
        For each scenario, the table shows what failure was injected (ground_truth),
        what the status engine computed, and whether it matches the expected outcome.
        The engine never reads ground_truth — it derives status from measurements only.
      </p>

      <div className="mb-4 bg-gray-800 rounded p-3 text-sm flex gap-6">
        <span>Total checks: <strong>{totalRows.length}</strong></span>
        <span className="text-green-400">Passed: <strong>{passedRows.length}</strong></span>
        <span className="text-red-400">Failed: <strong>{totalRows.length - passedRows.length}</strong></span>
      </div>

      {data.map(scenario => (
        <div key={scenario.scenario} className="mb-6">
          <div className="flex items-center gap-2 mb-2">
            <h2 className="text-base font-semibold">{scenarioLabel(scenario.scenario)}</h2>
            <span className={`text-xs px-2 py-0.5 rounded ${scenario.rows.length === 0 ? 'bg-gray-700 text-white' : scenario.overall_pass ? 'bg-green-700 text-white' : 'bg-red-700 text-white'}`}>
              {scenario.rows.length === 0 ? 'No data' : scenario.overall_pass ? 'PASS' : 'FAIL'}
            </span>
          </div>

          <div className="overflow-x-auto">
            <table className="text-xs w-full border-collapse">
              <thead>
                <tr className="text-gray-500 border-b border-gray-700">
                  <th className="text-left pb-1 pr-3">Region</th>
                  <th className="text-left pb-1 pr-3">ISP</th>
                  <th className="text-left pb-1 pr-3">Ground truth</th>
                  <th className="text-left pb-1 pr-3">Computed status</th>
                  <th className="text-left pb-1 pr-3">Expected</th>
                  <th className="text-left pb-1 pr-3">Result</th>
                  <th className="text-left pb-1">Top evidence</th>
                </tr>
              </thead>
              <tbody>
                {scenario.rows.map((row, i) => (
                  <tr key={i} className={`border-b border-gray-800 ${row.pass ? '' : 'bg-red-900 bg-opacity-20'}`}>
                    <td className="py-1 pr-3">{row.region}</td>
                    <td className="py-1 pr-3 text-gray-400">{row.isp}</td>
                    <td className="py-1 pr-3 text-gray-500 italic">{row.ground_truth || '—'}</td>
                    <td className="py-1 pr-3"><StatusBadge status={row.computed_status} /></td>
                    <td className="py-1 pr-3">
                      {row.expected_status
                        ? <StatusBadge status={row.expected_status} />
                        : <span className="text-gray-600">—</span>}
                    </td>
                    <td className="py-1 pr-3">
                      {row.expected_status === null
                        ? <span className="text-gray-600">n/a</span>
                        : row.pass
                          ? <span className="text-green-400">✓</span>
                          : <span className="text-red-400">✗</span>}
                    </td>
                    <td className="py-1 text-gray-500 max-w-xs truncate">
                      {row.evidence.slice(0, 2).join(' · ')}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ))}
    </div>
  )
}
