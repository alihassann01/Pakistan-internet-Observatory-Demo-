export interface Filters {
  scenario: string
  isp: string
  region: string
  confidence: string
  testType: string
}

interface Props {
  filters: Filters
  scenarios: string[]
  onChange: (f: Filters) => void
}

const ISPS = ['', 'ISP-A', 'ISP-B']
const REGIONS = ['', 'Karachi', 'Lahore', 'Islamabad']
const CONFIDENCES = ['', 'low', 'medium', 'high']

export function FilterBar({ filters, scenarios, onChange }: Props) {
  const set = (k: keyof Filters) => (e: React.ChangeEvent<HTMLSelectElement>) =>
    onChange({ ...filters, [k]: e.target.value })

  return (
    <div className="dashboard-filters">
      <label className="filter-field">
        Scenario
        <select value={filters.scenario} onChange={set('scenario')}>
          <option value="">Recent measurements</option>
          {scenarios.map(s => <option key={s} value={s}>{s.charAt(0).toUpperCase() + s.slice(1).replace(/_/g, ' ')}</option>)}
        </select>
      </label>

      <label className="filter-field">
        ISP
        <select value={filters.isp} onChange={set('isp')}>
          {ISPS.map(v => <option key={v} value={v}>{v || 'All'}</option>)}
        </select>
      </label>

      <label className="filter-field">
        Region
        <select value={filters.region} onChange={set('region')}>
          {REGIONS.map(v => <option key={v} value={v}>{v || 'All'}</option>)}
        </select>
      </label>

      <label className="filter-field">
        Confidence
        <select value={filters.confidence} onChange={set('confidence')}>
          {CONFIDENCES.map(v => <option key={v} value={v}>{v || 'All'}</option>)}
        </select>
      </label>
      <label className="filter-field">
        Measurement
        <select value={filters.testType} onChange={set('testType')}>
          <option value="">All signals</option>
          <option value="ping">Ping</option>
          <option value="dns">DNS</option>
          <option value="http">HTTP</option>
          <option value="traceroute">Traceroute</option>
        </select>
      </label>
    </div>
  )
}
