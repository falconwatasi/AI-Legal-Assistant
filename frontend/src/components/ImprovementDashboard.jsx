import { useEffect, useState } from 'react'
import { TrendingUp, Brain, Trash2, RefreshCw } from 'lucide-react'
import { editsApi } from '../api/client'

function MetricCard({ label, value, sub, color = 'var(--amber)' }) {
  return (
    <div className="stat-card">
      <div className="stat-value" style={{ color }}>{value}</div>
      <div className="stat-label">{label}</div>
      {sub && <div className="text-xs text-muted" style={{ marginTop: 4 }}>{sub}</div>}
    </div>
  )
}

export default function ImprovementDashboard() {
  const [metrics, setMetrics] = useState(null)
  const [patterns, setPatterns] = useState([])
  const [loading, setLoading] = useState(false)

  const load = async () => {
    setLoading(true)
    try {
      const [m, p] = await Promise.all([editsApi.metrics(), editsApi.patterns()])
      setMetrics(m.data)
      setPatterns(p.data)
    } catch (e) {
      console.error(e)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { load() }, [])

  const deprecate = async (id) => {
    try {
      await editsApi.deletePattern(id)
      setPatterns(p => p.filter(x => x.id !== id))
    } catch (e) { alert(e.message) }
  }

  return (
    <div>
      <div className="section-header mb-6">
        <div className="flex items-center gap-2">
          <Brain size={20} color="var(--amber)" />
          <span className="section-title">Improvement Loop Metrics</span>
        </div>
        <button className="btn btn-secondary btn-sm" onClick={load} disabled={loading}>
          <RefreshCw size={14} /> Refresh
        </button>
      </div>

      {metrics && (
        <div className="stat-grid">
          <MetricCard label="Total Operator Edits" value={metrics.total_edits} />
          <MetricCard label="Active Patterns" value={metrics.active_patterns} sub={`of ${metrics.total_patterns} total`} />
          <MetricCard
            label="Avg Edit Distance (Early)"
            value={metrics.avg_edit_distance_initial?.toFixed(0) || '—'}
            color="var(--error)"
          />
          <MetricCard
            label="Avg Edit Distance (Recent)"
            value={metrics.avg_edit_distance_recent?.toFixed(0) || '—'}
            color="var(--success)"
          />
          <MetricCard
            label="Improvement"
            value={`${metrics.improvement_percentage?.toFixed(1)}%`}
            color="var(--success)"
            sub="reduction in edits needed"
          />
        </div>
      )}

      <div className="section-title" style={{ marginBottom: 12 }}>
        Learned Patterns ({patterns.length})
      </div>

      {patterns.length === 0 ? (
        <div className="card" style={{ textAlign: 'center', padding: 32, color: 'var(--text-muted)' }}>
          <TrendingUp size={36} style={{ margin: '0 auto 8px', opacity: 0.3 }} />
          <div className="text-sm">No patterns yet. Submit edited drafts to start learning.</div>
        </div>
      ) : (
        <div>
          {patterns.map(p => (
            <div key={p.id} className="pattern-card">
              <div className="flex items-center justify-between">
                <div className="pattern-type">{p.pattern_type}</div>
                <div className="flex items-center gap-2">
                  <span className={`badge ${p.status === 'active' ? 'badge-processed' : 'badge-failed'}`}>{p.status}</span>
                  <button onClick={() => deprecate(p.id)} className="btn btn-danger btn-sm" style={{ padding: '3px 8px' }}>
                    <Trash2 size={12} />
                  </button>
                </div>
              </div>
              <div className="pattern-instruction">{p.instruction}</div>
              <div className="pattern-description">{p.description}</div>
              <div className="flex gap-4 mt-2" style={{ fontSize: '0.7rem', color: 'var(--text-muted)' }}>
                <span>Applied: {p.times_applied}×</span>
                <span>Helpful: {p.times_helpful}×</span>
                <span>Confidence: {(p.confidence * 100).toFixed(0)}%</span>
              </div>
              <div className="pattern-confidence mt-2">
                <div className="pattern-confidence-fill" style={{ width: `${p.confidence * 100}%` }} />
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
