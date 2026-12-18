import { BrowserRouter, Routes, Route, NavLink } from 'react-router-dom'
import { Dashboard } from './pages/Dashboard'
import { EvaluationPage } from './pages/EvaluationPage'
import { ComparisonPage } from './pages/ComparisonPage'
import { IncidentPage } from './pages/IncidentPage'
import { QuickTestPage } from './pages/QuickTestPage'
import { IodaPage } from './pages/IodaPage'

const NAV = [
  { to: '/',           label: 'Map' },
  { to: '/compare',    label: 'Compare' },
  { to: '/evaluation', label: 'Evaluation' },
  { to: '/ioda',       label: 'IODA' },
  { to: '/quick-test', label: 'Quick Test' },
]

function NavBar() {
  return (
    <header className="site-header">
      <div className="site-header-inner">
        <NavLink to="/" className="site-brand">
          <span className="brand-mark" aria-hidden="true"><i /><i /><i /></span>
          <span>Pakistan Internet Observatory</span>
        </NavLink>
        <nav className="site-nav" aria-label="Main navigation">
          {NAV.map(item => (
            <NavLink key={item.to} to={item.to} end={item.to === '/'}>
              {item.label}
            </NavLink>
          ))}
        </nav>
      </div>
    </header>
  )
}

export default function App() {
  return (
    <BrowserRouter>
      <div className="site-shell">
        <NavBar />
        <main className="site-content">
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/compare" element={<div className="secondary-page"><ComparisonPage /></div>} />
            <Route path="/evaluation" element={<div className="secondary-page"><EvaluationPage /></div>} />
            <Route path="/ioda" element={<div className="secondary-page"><IodaPage /></div>} />
            <Route path="/quick-test" element={<div className="secondary-page"><QuickTestPage /></div>} />
            <Route path="/incident/:scenario" element={<div className="secondary-page"><IncidentPage /></div>} />
          </Routes>
        </main>
      </div>
    </BrowserRouter>
  )
}
