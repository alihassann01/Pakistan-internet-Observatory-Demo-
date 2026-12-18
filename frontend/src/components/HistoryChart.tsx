import { useEffect, useState } from 'react'
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer
} from 'recharts'
import { api } from '../api'
import type { HistoryPoint } from '../types'

interface Props {
  region: string
  isp: string
  scenario?: string
  at?: string
}

const METRICS = [
  { key: 'latency_ms', label: 'Latency (ms)', color: '#60a5fa' },
  { key: 'loss_pct', label: 'Packet loss (%)', color: '#f87171' },
  { key: 'dns_ms', label: 'DNS time (ms)', color: '#34d399' },
]

export function HistoryChart({ region, isp, scenario, at }: Props) {
  const [points, setPoints] = useState<HistoryPoint[]>([])
  const [metric, setMetric] = useState('latency_ms')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(false)

  useEffect(() => {
    let active = true
    setLoading(true)
    setError(false)
    api.getHistory({ region, isp, metric, scenario, at, hours: scenario ? 24 : 2 })
      .then(d => { if (active) setPoints(d.points) })
      .catch(() => { if (active) setError(true) })
      .finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [region, isp, metric, scenario, at])

  const metaInfo = METRICS.find(m => m.key === metric)!

  const data = points.map(p => ({
    time: new Date(p.timestamp).toLocaleTimeString(),
    value: p.value,
    source: p.source,
  }))

  return (
    <div className="history-panel">
      <div className="flex items-center justify-between mb-2">
        <h3 className="block-title">
          History — {region} / {isp}
        </h3>
        <select
          value={metric}
          onChange={e => setMetric(e.target.value)}
          className="history-select"
        >
          {METRICS.map(m => (
            <option key={m.key} value={m.key}>{m.label}</option>
          ))}
        </select>
      </div>

      {error ? (
        <p role="alert" className="text-xs text-red-300">Could not load history.</p>
      ) : loading ? (
        <p className="text-xs text-gray-500">Loading…</p>
      ) : data.length === 0 ? (
        <p className="text-xs text-gray-500">No data for the selected range.</p>
      ) : (
        <ResponsiveContainer width="100%" height={180}>
          <LineChart data={data} margin={{ top: 4, right: 8, bottom: 4, left: 0 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e0e8e3" />
            <XAxis dataKey="time" tick={{ fontSize: 10, fill: '#5d7067' }} />
            <YAxis tick={{ fontSize: 10, fill: '#5d7067' }} />
            <Tooltip
              contentStyle={{ background: '#ffffff', border: '1px solid #dce7df', fontSize: 11 }}
              labelFormatter={(label, items) => items[0]?.payload?.source ? `${label} (${items[0].payload.source})` : label}
              labelStyle={{ color: '#23382c' }}
            />
            <Line
              type="monotone"
              dataKey="value"
              stroke={metaInfo.color}
              dot={false}
              strokeWidth={1.5}
              name={metaInfo.label}
            />
          </LineChart>
        </ResponsiveContainer>
      )}
      <p className="text-xs text-gray-600 mt-1">
        Source labels preserved from measurement records.
      </p>
    </div>
  )
}
