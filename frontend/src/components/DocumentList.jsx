import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { RefreshCw, Trash2, FileText, Eye } from 'lucide-react'
import { documentsApi } from '../api/client'

function StatusBadge({ status }) {
  const cls = {
    pending: 'badge-pending',
    processed: 'badge-processed',
    processed_with_errors: 'badge-processed',
    failed: 'badge-failed',
    running: 'badge-running',
  }[status] || 'badge-pending'

  return (
    <span className={`badge ${cls}`}>
      {status === 'pending' || status === 'running' ? <span className="pulse-dot" /> : null}
      {status}
    </span>
  )
}

export default function DocumentList({ refresh }) {
  const [docs, setDocs] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  const load = async () => {
    setLoading(true)
    setError(null)
    try {
      const { data } = await documentsApi.list()
      setDocs(data)
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { load() }, [refresh])

  const handleDelete = async (id, e) => {
    e.preventDefault()
    if (!confirm('Delete this document and all its chunks?')) return
    try {
      await documentsApi.delete(id)
      setDocs(d => d.filter(x => x.id !== id))
    } catch (e) {
      alert(e.message)
    }
  }

  return (
    <div>
      <div className="section-header">
        <span className="section-title">Documents ({docs.length})</span>
        <button className="btn btn-secondary btn-sm" onClick={load} disabled={loading}>
          <RefreshCw size={14} className={loading ? 'spin' : ''} /> Refresh
        </button>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      {docs.length === 0 && !loading ? (
        <div className="card" style={{ textAlign: 'center', padding: 48, color: 'var(--text-muted)' }}>
          <FileText size={40} style={{ margin: '0 auto 12px', opacity: 0.3 }} />
          <div>No documents yet. Upload your first legal document above.</div>
        </div>
      ) : (
        <div className="table-wrapper">
          <table>
            <thead>
              <tr>
                <th>Filename</th>
                <th>Type</th>
                <th>Size</th>
                <th>Pages</th>
                <th>Confidence</th>
                <th>Status</th>
                <th>Uploaded</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {docs.map(doc => (
                <tr key={doc.id}>
                  <td>
                    <Link to={`/documents/${doc.id}`} style={{ color: 'var(--amber)', textDecoration: 'none' }}>
                      {doc.filename}
                    </Link>
                  </td>
                  <td><span style={{ fontFamily: 'monospace', fontSize: '0.75rem' }}>{doc.file_type}</span></td>
                  <td>{(doc.file_size / 1024).toFixed(1)} KB</td>
                  <td>{doc.page_count || '—'}</td>
                  <td>
                    {doc.avg_confidence > 0 ? (
                      <span style={{ color: doc.avg_confidence > 0.7 ? 'var(--success)' : 'var(--warning)' }}>
                        {(doc.avg_confidence * 100).toFixed(0)}%
                      </span>
                    ) : '—'}
                  </td>
                  <td><StatusBadge status={doc.status} /></td>
                  <td className="text-muted text-xs">{doc.created_at?.slice(0, 10)}</td>
                  <td>
                    <div className="flex gap-2">
                      <Link to={`/documents/${doc.id}`} className="btn btn-secondary btn-sm"><Eye size={14} /></Link>
                      <button onClick={(e) => handleDelete(doc.id, e)} className="btn btn-danger btn-sm"><Trash2 size={14} /></button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
