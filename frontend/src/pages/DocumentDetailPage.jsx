import { useEffect, useState } from 'react'
import { useParams, Link } from 'react-router-dom'
import { ArrowLeft, FileText, Hash, Calendar, Users } from 'lucide-react'
import { documentsApi } from '../api/client'

export default function DocumentDetailPage() {
  const { id } = useParams()
  const [doc, setDoc] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [tab, setTab] = useState('overview')

  useEffect(() => {
    documentsApi.get(id).then(r => setDoc(r.data)).catch(e => setError(e.message)).finally(() => setLoading(false))
  }, [id])

  const tabStyle = (t) => ({
    padding: '8px 16px', cursor: 'pointer', fontSize: '0.85rem', fontWeight: 500,
    background: 'none', border: 'none',
    borderBottom: `2px solid ${tab === t ? 'var(--amber)' : 'transparent'}`,
    color: tab === t ? 'var(--amber)' : 'var(--text-muted)',
    transition: 'all 0.15s',
  })

  if (loading) return <div style={{ textAlign: 'center', padding: 80 }}><span className="spinner" /></div>
  if (error)   return <div className="alert alert-error">{error}</div>
  if (!doc)    return null

  const sf = doc.structured_fields

  return (
    <div>
      <Link to="/documents" className="btn btn-secondary btn-sm" style={{ marginBottom: 20 }}>
        <ArrowLeft size={14} /> Back
      </Link>

      <div className="page-header">
        <h1><FileText size={22} style={{ display: 'inline', marginRight: 8, color: 'var(--amber)' }} />{doc.filename}</h1>
        <p>{doc.file_type.toUpperCase()} · {(doc.file_size / 1024).toFixed(1)} KB · {doc.page_count} page(s) · Confidence: {(doc.avg_confidence * 100).toFixed(0)}%</p>
      </div>

      <div style={{ display: 'flex', gap: 0, borderBottom: '1px solid var(--border)', marginBottom: 24 }}>
        {['overview', 'raw_text', 'chunks'].map(t => (
          <button key={t} style={tabStyle(t)} onClick={() => setTab(t)}>
            {t.replace('_', ' ').replace(/\b\w/g, c => c.toUpperCase())}
          </button>
        ))}
      </div>

      {tab === 'overview' && (
        <div className="grid-2">
          <div className="card">
            <div className="card-title mb-4">Document Info</div>
            <div style={{ fontSize: '0.85rem', lineHeight: 2 }}>
              <div><span className="text-muted">Type:</span> <span className="text-amber">{sf?.document_type || '—'}</span></div>
              <div><span className="text-muted">Status:</span> <span className={`badge badge-${doc.status}`}>{doc.status}</span></div>
              <div><span className="text-muted">Pages:</span> {doc.page_count}</div>
              <div><span className="text-muted">Chunks:</span> {doc.chunks?.length || 0}</div>
              <div><span className="text-muted">Confidence:</span> {(doc.avg_confidence * 100).toFixed(0)}%</div>
              <div><span className="text-muted">Uploaded:</span> {doc.created_at?.slice(0, 16).replace('T', ' ')}</div>
            </div>
          </div>

          <div className="card">
            <div className="card-title mb-4">
              <Users size={16} style={{ display: 'inline', marginRight: 6, color: 'var(--amber)' }} />Parties
            </div>
            {sf?.parties?.length ? sf.parties.map((p, i) => (
              <div key={i} style={{ padding: '6px 0', borderBottom: '1px solid var(--border)', fontSize: '0.85rem' }}>{p}</div>
            )) : <div className="text-muted text-sm">No parties identified</div>}
          </div>

          <div className="card">
            <div className="card-title mb-4">
              <Calendar size={16} style={{ display: 'inline', marginRight: 6, color: 'var(--amber)' }} />Key Dates
            </div>
            {sf?.dates?.slice(0, 8).map((d, i) => (
              <div key={i} style={{ padding: '4px 0', fontSize: '0.8rem' }}>
                <span className="text-amber font-mono">{d.date}</span>
                <span className="text-muted" style={{ marginLeft: 8 }}>{d.context?.slice(0, 60)}…</span>
              </div>
            )) || <div className="text-muted text-sm">No dates found</div>}
          </div>

          <div className="card">
            <div className="card-title mb-4">
              <Hash size={16} style={{ display: 'inline', marginRight: 6, color: 'var(--amber)' }} />Case Numbers
            </div>
            {sf?.case_numbers?.length ? sf.case_numbers.map((n, i) => (
              <div key={i} className="badge badge-pending" style={{ marginBottom: 6 }}>{n}</div>
            )) : <div className="text-muted text-sm">No case numbers found</div>}
          </div>
        </div>
      )}

      {tab === 'raw_text' && (
        <div className="card">
          <div className="card-title mb-4">Extracted Text</div>
          <pre style={{ fontFamily: 'monospace', fontSize: '0.78rem', whiteSpace: 'pre-wrap', color: 'var(--text-secondary)', maxHeight: '70vh', overflowY: 'auto', lineHeight: 1.7 }}>
            {doc.cleaned_text || doc.raw_text || 'No text extracted'}
          </pre>
        </div>
      )}

      {tab === 'chunks' && (
        <div>
          <div className="section-title mb-4" style={{ marginBottom: 12 }}>Text Chunks ({doc.chunks?.length})</div>
          {doc.chunks?.map((c, i) => (
            <div key={c.id} className="card" style={{ marginBottom: 10, padding: 16 }}>
              <div className="flex items-center gap-2 mb-2">
                <span className="text-xs text-amber font-mono">Chunk #{c.chunk_index}</span>
                {c.page_number && <span className="text-xs text-muted">Page {c.page_number}</span>}
                {c.section && <span className="text-xs text-muted">§ {c.section}</span>}
                <span className="text-xs text-muted">{c.token_count} tokens</span>
              </div>
              <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', lineHeight: 1.6 }}>
                {c.content?.slice(0, 300)}{c.content?.length > 300 ? '…' : ''}
              </div>
            </div>
          ))}
        </div>
      )}

      {doc.processing_errors?.length > 0 && (
        <div className="alert alert-error mt-4">
          <strong>Processing warnings:</strong> {doc.processing_errors.join('; ')}
        </div>
      )}
    </div>
  )
}
