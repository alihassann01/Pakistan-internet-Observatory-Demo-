import { useState } from 'react'
import { api } from '../api'

const AREAS = ['Karachi', 'Lahore', 'Islamabad']
const ISPS  = ['', 'ISP-A', 'ISP-B']

export function QuickTestPage() {
  const [consent,  setConsent]  = useState(false)
  const [area,     setArea]     = useState('Islamabad')
  const [ispHint,  setIspHint]  = useState('')
  const [running,  setRunning]  = useState(false)
  const [result,   setResult]   = useState<string | null>(null)
  const [latency,  setLatency]  = useState<number | null>(null)
  const [httpOk,   setHttpOk]   = useState<boolean | null>(null)
  const [error,    setError]    = useState('')

  async function runTest() {
    if (!consent) { setError('You must give consent before running the test.'); return }
    setRunning(true)
    setResult(null)
    setLatency(null)
    setHttpOk(null)
    setError('')

    let measuredLatency: number | undefined
    let measuredHttp = false

    try {
      const start = performance.now()
      const response = await fetch('/api/quick-test/probe', {
        cache: 'no-store',
        signal: AbortSignal.timeout(8000),
      })
      if (response.status !== 204) {
        setError(response.status === 404
          ? 'The running backend does not have the Quick Test probe. Restart the backend and try again.'
          : 'The Quick Test probe did not return the expected response. Check the backend and try again.')
        setRunning(false)
        return
      }
      measuredHttp = true
      measuredLatency = Math.round(performance.now() - start)
    } catch {
      // A timeout or connection error is a failed HTTP check.
    }
    setHttpOk(measuredHttp)
    setLatency(measuredLatency ?? null)

    try {
      const resp = await api.submitQuickTest({
        latency_ms:  measuredLatency,
        http_ok:     measuredHttp,
        coarse_area: area,
        isp_hint:    ispHint || undefined,
        consent:     true,
      })
      setResult(resp.message)
    } catch (e: any) {
      setError(e?.response?.data?.detail ?? String(e))
    } finally {
      setRunning(false)
    }
  }

  return (
    <div className="p-4 max-w-xl mx-auto">
      <h1 className="text-xl font-bold mb-2">Quick Connection Test</h1>
      <p className="text-sm text-gray-400 mb-4">
        This voluntary test measures response time and HTTP reachability to the PIO API and
        contributes an anonymised result to the observatory. It runs entirely in your browser.
      </p>

      {/* Privacy statement */}
      <div className="bg-gray-800 rounded p-3 text-xs text-gray-300 mb-4 space-y-1 border border-gray-700">
        <p className="font-semibold text-gray-200">What this test collects</p>
        <ul className="list-disc list-inside space-y-0.5 text-gray-400">
          <li>Response time to the PIO API (milliseconds)</li>
          <li>Whether your browser can reach the PIO API — yes or no</li>
          <li>Your chosen city — only the name you select here, nothing automatic</li>
          <li>Your chosen ISP hint (optional, you pick from a list)</li>
        </ul>
        <p className="font-semibold text-gray-200 pt-1">What it does NOT collect</p>
        <ul className="list-disc list-inside space-y-0.5 text-gray-400">
          <li>Your IP address (not stored)</li>
          <li>Your precise location</li>
          <li>Any browsing history or page content</li>
          <li>Any account identifiers or cookies</li>
        </ul>
        <p className="text-gray-500 pt-1">
          Results are stored with <code>source="quick_test"</code> and an
          anonymised coarse area only. You can verify this in the source code.
        </p>
      </div>

      <div className="space-y-4">
        {/* Consent checkbox */}
        <label className="flex items-start gap-2 text-sm cursor-pointer">
          <input
            type="checkbox"
            checked={consent}
            onChange={e => setConsent(e.target.checked)}
            className="mt-0.5 accent-blue-500"
          />
          <span className="text-gray-300">
            I have read the above and consent to contributing an anonymised result
            to the Pakistan Internet Observatory.
          </span>
        </label>

        {/* City */}
        <label className="text-sm flex flex-col gap-1">
          <span className="text-gray-400">Your city</span>
          <select
            value={area}
            onChange={e => setArea(e.target.value)}
            className="bg-gray-800 text-gray-200 px-2 py-1.5 rounded border border-gray-600 w-48"
          >
            {AREAS.map(a => <option key={a}>{a}</option>)}
          </select>
        </label>

        {/* ISP */}
        <label className="text-sm flex flex-col gap-1">
          <span className="text-gray-400">Your ISP <span className="text-gray-600">(optional)</span></span>
          <select
            value={ispHint}
            onChange={e => setIspHint(e.target.value)}
            className="bg-gray-800 text-gray-200 px-2 py-1.5 rounded border border-gray-600 w-48"
          >
            {ISPS.map(i => <option key={i} value={i}>{i || 'Not sure / prefer not to say'}</option>)}
          </select>
        </label>

        {error && <p role="alert" className="text-red-400 text-sm">{error}</p>}

        {/* Live readings */}
        {(latency !== null || httpOk !== null) && (
          <div className="bg-gray-800 rounded p-3 text-xs space-y-1">
            {latency !== null && (
              <div className="flex gap-2">
                <span className="text-gray-400">API response time:</span>
                <span className="text-gray-200 font-mono">{latency} ms</span>
              </div>
            )}
            {httpOk !== null && (
              <div className="flex gap-2">
                <span className="text-gray-400">PIO API reachable:</span>
                <span className={httpOk ? 'text-green-400' : 'text-red-400'}>
                  {httpOk ? 'Yes' : 'No'}
                </span>
              </div>
            )}
          </div>
        )}

        {/* Result banner */}
        {result ? (
          <div role="status" className="bg-green-900 bg-opacity-30 border border-green-700 rounded p-3 text-sm text-green-300">
            ✓ {result}
            <button
              onClick={() => { setResult(null); setLatency(null); setHttpOk(null); setConsent(false) }}
              className="ml-4 text-xs text-gray-400 hover:text-white underline"
            >
              Run again
            </button>
          </div>
        ) : (
          <button
            onClick={runTest}
            disabled={running || !consent}
            className="bg-blue-600 hover:bg-blue-500 disabled:opacity-40 disabled:cursor-not-allowed text-white text-sm px-5 py-2 rounded transition-colors"
          >
            {running ? 'Running test…' : 'Run test'}
          </button>
        )}
      </div>
    </div>
  )
}
