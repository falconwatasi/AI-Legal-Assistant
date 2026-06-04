import { useEffect, useState } from 'react'
import { useParams, Link } from 'react-router-dom'
import { ArrowLeft, FileText, Eye, Code } from 'lucide-react'
import { draftsApi } from '../api/client'
import DraftViewer from '../components/DraftViewer'
import DraftEditor from '../components/DraftEditor'
import EvidencePanel from '../components/EvidencePanel'

export default function DraftDetailPage() {
  const { id } = useParams()
  const [draft, setDraft] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [tab, setTab] = useState('view') // 'view' | 'edit' | 'evidence'

  const load = async () => {
    setLoading(true)
    try {
      const { data } = await draftsApi.get(id)
      setDraft(data)
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { load() }, [id])

  const tabStyle = (t) => ({
    padding: '8px 16px', cursor: 'pointer', fontSize: '0.85rem', fontWeight: 500,
    borderBottom: `2px solid ${tab === t ? 'var(--amber)' : 'transparent'}`,
    color: tab === t ? 'var(--amber)' : 'var(--text-muted)',
    background: 'none', border: 'none', borderBottom: `2px solid ${tab === t ? 'var(--amber)' : 'transparent'}`,
    transition: 'all 0.15s', cursor: 'pointer',
  })

  if (loading) return <div style={{ textAlign: 'center', padding: 80 }}><span className="spinner" /></div>
  if (error) return <div className="alert alert-error">{error}</div>
  if (!draft) return null

  return (
    <div>
      <div style={{ marginBottom: 24 }}>
        <Link to="/drafts" className="btn btn-secondary btn-sm" style={{ marginBottom: 16 }}>
          <ArrowLeft size={14} /> Back to Drafts
        </Link>
        <div className="page-header" style={{ marginBottom: 8 }}>
          <h1>Case Memo <span style={{ color: 'var(--amber)', fontFamily: 'monospace', fontSize: '1.2rem' }}>#{id.slice(0, 8)}</span></h1>
          <p>{draft.document_ids?.length} source document(s) · Generated {draft.created_at?.slice(0, 16).replace('T', ' ')}</p>
        </div>
      </div>

      {/* Tabs */}
      <div style={{ display: 'flex', gap: 0, borderBottom: '1px solid var(--border)', marginBottom: 24 }}>
        <button style={tabStyle('view')} onClick={() => setTab('view')}>
          <Eye size={14} style={{ marginRight: 6, display: 'inline' }} />View Memo
        </button>
        <button style={tabStyle('edit')} onClick={() => setTab('edit')}>
          <Code size={14} style={{ marginRight: 6, display: 'inline' }} />Edit & Learn
        </button>
        <button style={tabStyle('evidence')} onClick={() => setTab('evidence')}>
          <FileText size={14} style={{ marginRight: 6, display: 'inline' }} />Evidence ({draft.evidence?.length || 0})
        </button>
      </div>

      {tab === 'view'     && <DraftViewer draft={draft} />}
      {tab === 'edit'     && <DraftEditor draft={draft} onSaved={() => { setTab('view'); load() }} />}
      {tab === 'evidence' && <EvidencePanel evidence={draft.evidence} />}
    </div>
  )
}
