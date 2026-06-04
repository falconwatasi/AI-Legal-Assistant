import { Link, useLocation } from 'react-router-dom'
import { FileText, FilePlus, BookOpen, TrendingUp, Activity, Scale } from 'lucide-react'

const navItems = [
  { to: '/', icon: Activity, label: 'Dashboard' },
  { to: '/documents', icon: FilePlus, label: 'Documents' },
  { to: '/drafts', icon: BookOpen, label: 'Drafts' },
  { to: '/improvements', icon: TrendingUp, label: 'Improvements' },
]

export default function Layout({ children }) {
  const location = useLocation()

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="sidebar-logo">
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 8 }}>
            <Scale size={22} color="var(--amber)" />
            <div>
              <div className="firm-name">Pearson Specter Litt</div>
              <div className="firm-subtitle">Legal Intelligence</div>
            </div>
          </div>
        </div>

        <div className="nav-section">Navigation</div>
        {navItems.map(({ to, icon: Icon, label }) => (
          <Link
            key={to}
            to={to}
            className={`nav-item ${location.pathname === to || (to !== '/' && location.pathname.startsWith(to)) ? 'active' : ''}`}
          >
            <Icon size={18} />
            {label}
          </Link>
        ))}

        <div className="sidebar-footer">
          <div className="version">v1.0.0</div>
          <div style={{ fontSize: '0.65rem', color: 'var(--text-muted)', marginTop: 4 }}>
            AI Legal Intelligence
          </div>
        </div>
      </aside>

      <main className="main-content">{children}</main>
    </div>
  )
}
