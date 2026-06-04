import { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { BookOpen, Plus, RefreshCw, Wand2, ChevronRight } from 'lucide-react'
import { draftsApi, documentsApi } from '../api/client'

function DraftCard({ draft }) {
  return (
    <Link to={`/drafts/${draft.id}`} style={{ textDecoration: 'none' }}>
      <div className="card" style={{ marginBottom: 12, cursor: 'pointer' }}>
        <div className="flex items-center justify-between">
          <div>
            <div style={{ fontWeight: 600, fontSize: '0.9rem', marginBottom: 4 }}>
              Internal Case Memo <span style={{ color: 'var(--amber)', fontFamily: 'monospace', fontSize: '0.75rem' }}>#{draft.id.slice(0, 8)}</span>
            </div>
            <div className="text-xs text-muted">
              {draft.document_ids?.length} document(s) · v{draft.version} · {draft.generation_time_ms?.toFixed(0)}ms · {draft.created_at?.slice(0, 16).replace('T', ' ')}
            </div>
          </div>
          <div className="flex items-center gap-2">
            <span className={`badge badge-${draft.status}`}>{draft.status}</span>
            <ChevronRight size={16} color="var(--text-muted)" />
          </div>
        </div>
      </div>
    </Link>
  )
}

export default function DraftPage() {
  const navigate = useNavigate()
  const [drafts, setDrafts] = useState([])
  const [docs, setDocs] = useState([])
  const [selected, setSelected] = useState([])
  const [query, setQuery] = useState('')
  const [generating, setGenerating] = useState(false)
  const [error, setError] = useState(null)
  const [loading, setLoading] = useState(true)

  const load = async () => {
    setLoading(true)
    try {
      const [d, docs] = await Promise.all([draftsApi.list(), documentsApi.list()])
      setDrafts(d.data)
      setDocs(docs.data.filter(x => x.status === 'processed' || x.status === 'processed_with_errors'))
    } catch (e) { setError(e.message) }
    finally { setLoading(false) }
  }

  useEffect(() => { load() }, [])

  const toggle = (id) => setSelected(s => s.includes(id) ? s.filter(x => x !== id) : [...s, id])

  const generate = async () => {
    if (!selected.length) return
    setGenerating(true)
    setError(null)
    try {
      const { data } = await draftsApi.generate({ document_ids: selected, query: query || undefined })
      navigate(`/drafts/${data.id}`)
    } catch (e) {
      setError(e.message)
    } finally {
      setGenerating(false)
    }
  }

  return (
    <div>
      <div className="page-header">
        <h1>Drafts</h1>
        <p>Generate and review AI-drafted Internal Case Memos</p>
      </div>

      <div className="card mb-6" style={{ marginBottom: 24 }}>
        <div className="flex items-center gap-2 mb-4">
          <Wand2 size={18} color="var(--amber)" />
          <div className="card-title">Generate New Draft</div>
        </div>

        {docs.length === 0 ? (
          <div className="alert alert-info">
            No processed documents yet. <Link to="/documents" style={{ color: 'var(--amber)' }}>Upload documents first.</Link>
          </div>
        ) : (
          <>
            <div className="form-group">
              <label>Select Documents (hold Ctrl for multiple)</label>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 6, maxHeight: 200, overflowY: 'auto' }}>
                {docs.map(d => (
                  <label key={d.id} style={{
                    display: 'flex', alignItems: 'center', gap: 10,
                    padding: '8px 12px', background: selected.includes(d.id) ? 'var(--amber-dim)' : 'var(--bg-secondary)',
                    border: `1px solid ${selected.includes(d.id) ? 'rgba(245,158,11,0.4)' : 'var(--border)'}`,
                    borderRadius: 'var(--radius)', cursor: 'pointer', transition: 'all 0.15s'
                  }}>
                    <input type="checkbox" checked={selected.includes(d.id)} onChange={() => toggle(d.id)} style={{ accentColor: 'var(--amber)' }} />
                    <span style={{ fontSize: '0.85rem' }}>{d.filename}</span>
                    <span className="text-xs text-muted">{d.page_count} page(s)</span>
                  </label>
                ))}
              </div>
            </div>

            <div className="form-group">
              <label>Focus Query (optional)</label>
              <input className="input" placeholder="e.g. lease termination clauses and penalty dates…" value={query} onChange={e => setQuery(e.target.value)} />
            </div>

            {error && <div className="alert alert-error mb-4">{error}</div>}

            <button className="btn btn-primary" onClick={generate} disabled={generating || !selected.length}>
              {generating
                ? <><span className="spinner" style={{ width: 16, height: 16 }} /> Generating…</>
                : <><Wand2 size={16} /> Generate Case Memo</>}
            </button>
          </>
        )}
      </div>

      <div className="section-header">
        <span className="section-title">All Drafts ({drafts.length})</span>
        <button className="btn btn-secondary btn-sm" onClick={load} disabled={loading}><RefreshCw size={14} /></button>
      </div>

      {loading ? (
        <div style={{ textAlign: 'center', padding: 48 }}><span className="spinner" /></div>
      ) : drafts.length === 0 ? (
        <div className="card" style={{ textAlign: 'center', padding: 48, color: 'var(--text-muted)' }}>
          <BookOpen size={40} style={{ margin: '0 auto 12px', opacity: 0.3 }} />
          <div>No drafts generated yet.</div>
        </div>
      ) : (
        drafts.map(d => <DraftCard key={d.id} draft={d} />)
      )}
    </div>
  )
}
