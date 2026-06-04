import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { FileText, BookOpen, TrendingUp, Activity, Plus, ArrowRight } from 'lucide-react'
import { documentsApi, draftsApi, editsApi, healthApi } from '../api/client'

function StatCard({ icon: Icon, label, value, color, to }) {
  return (
    <Link to={to} style={{ textDecoration: 'none' }}>
      <div className="stat-card" style={{ cursor: 'pointer' }}>
        <div className="flex items-center gap-2 mb-4">
          <Icon size={20} color={color || 'var(--amber)'} />
          <span className="text-xs text-muted" style={{ textTransform: 'uppercase', letterSpacing: '0.1em' }}>{label}</span>
        </div>
        <div className="stat-value" style={{ color: color || 'var(--amber)' }}>{value}</div>
      </div>
    </Link>
  )
}

export default function Dashboard() {
  const [stats, setStats] = useState({ docs: 0, drafts: 0, patterns: 0, edits: 0 })
  const [health, setHealth] = useState(null)
  const [recentDocs, setRecentDocs] = useState([])
  const [recentDrafts, setRecentDrafts] = useState([])
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    Promise.all([
      documentsApi.list(),
      draftsApi.list(),
      editsApi.metrics(),
      healthApi.check(),
    ]).then(([docs, drafts, metrics, health]) => {
      setStats({
        docs: docs.data.length,
        drafts: drafts.data.length,
        patterns: metrics.data.active_patterns,
        edits: metrics.data.total_edits,
      })
      setHealth(health.data)
      setRecentDocs(docs.data.slice(0, 4))
      setRecentDrafts(drafts.data.slice(0, 4))
    }).catch(console.error).finally(() => setLoading(false))
  }, [])

  return (
    <div>
      <div className="page-header">
        <h1>Command Center</h1>
        <p>Pearson Specter Litt — Legal Document Intelligence System</p>
      </div>



      <div className="stat-grid">
        <StatCard icon={FileText} label="Documents" value={loading ? '…' : stats.docs} to="/documents" />
        <StatCard icon={BookOpen} label="Drafts" value={loading ? '…' : stats.drafts} to="/drafts" color="var(--info)" />
        <StatCard icon={TrendingUp} label="Active Patterns" value={loading ? '…' : stats.patterns} to="/improvements" color="var(--success)" />
        <StatCard icon={Activity} label="Operator Edits" value={loading ? '…' : stats.edits} to="/improvements" color="#a855f7" />
      </div>

      <div className="grid-2">
        {/* Recent Documents */}
        <div className="card">
          <div className="flex items-center justify-between mb-4">
            <div className="card-title">Recent Documents</div>
            <Link to="/documents" className="btn btn-secondary btn-sm">View All <ArrowRight size={12} /></Link>
          </div>
          {recentDocs.length === 0
            ? <div className="text-muted text-sm">No documents yet.</div>
            : recentDocs.map(d => (
              <Link key={d.id} to={`/documents/${d.id}`} style={{ textDecoration: 'none' }}>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '10px 0', borderBottom: '1px solid var(--border)' }}>
                  <div>
                    <div style={{ fontSize: '0.85rem', color: 'var(--text-primary)' }}>{d.filename}</div>
                    <div className="text-xs text-muted">{d.created_at?.slice(0, 10)}</div>
                  </div>
                  <span className={`badge badge-${d.status === 'processed' ? 'processed' : d.status === 'failed' ? 'failed' : 'pending'}`}>{d.status}</span>
                </div>
              </Link>
            ))
          }
          <Link to="/documents" className="btn btn-primary btn-sm" style={{ marginTop: 16, width: '100%', justifyContent: 'center' }}>
            <Plus size={14} /> Upload Document
          </Link>
        </div>

        {/* Recent Drafts */}
        <div className="card">
          <div className="flex items-center justify-between mb-4">
            <div className="card-title">Recent Drafts</div>
            <Link to="/drafts" className="btn btn-secondary btn-sm">View All <ArrowRight size={12} /></Link>
          </div>
          {recentDrafts.length === 0
            ? <div className="text-muted text-sm">No drafts generated yet.</div>
            : recentDrafts.map(d => (
              <Link key={d.id} to={`/drafts/${d.id}`} style={{ textDecoration: 'none' }}>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '10px 0', borderBottom: '1px solid var(--border)' }}>
                  <div>
                    <div style={{ fontSize: '0.85rem', color: 'var(--text-primary)' }}>Case Memo #{d.id.slice(0, 8)}</div>
                    <div className="text-xs text-muted">{d.document_ids?.length} doc(s) · {d.created_at?.slice(0, 10)}</div>
                  </div>
                  <span className={`badge badge-${d.status}`}>{d.status}</span>
                </div>
              </Link>
            ))
          }
        </div>
      </div>
    </div>
  )
}
