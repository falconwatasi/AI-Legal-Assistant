import { BookOpen, Star, AlertTriangle } from 'lucide-react'

function highlightCitations(text) {
  if (!text) return []
  const parts = text.split(/(\[EVD-\d{3}\](?:\[INVALID\])?)/g)
  return parts.map((part, i) => {
    if (/\[EVD-\d{3}\]/.test(part)) {
      const isInvalid = part.includes('[INVALID]')
      return (
        <span key={i} className="citation-tag" style={isInvalid ? { background: 'rgba(239,68,68,0.15)', color: 'var(--error)' } : {}}>
          {part}
        </span>
      )
    }
    return <span key={i}>{part}</span>
  })
}

export default function DraftViewer({ draft }) {
  if (!draft) return null

  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-2">
          <BookOpen size={18} color="var(--amber)" />
          <span className="section-title">Generated Memo</span>
        </div>
        <div className="flex gap-2 text-xs text-muted">
          <span>⏱ {draft.generation_time_ms?.toFixed(0)}ms</span>
          <span>· v{draft.version}</span>
          <span>· {draft.citations?.length || 0} citations</span>
          {draft.patterns_applied?.length > 0 && (
            <span style={{ color: 'var(--amber)' }}>· {draft.patterns_applied.length} patterns applied</span>
          )}
        </div>
      </div>

      <div className="draft-content">
        {highlightCitations(draft.content)}
      </div>

      {draft.citations?.length > 0 && (
        <div style={{ marginTop: 16 }}>
          <div className="section-title mb-4" style={{ marginBottom: 10 }}>
            <Star size={14} style={{ display: 'inline', marginRight: 6, color: 'var(--amber)' }} />
            Used Citations
          </div>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8 }}>
            {draft.citations.map((c, i) => (
              <div key={i} style={{
                background: 'var(--amber-dim)', border: '1px solid rgba(245,158,11,0.2)',
                borderRadius: 'var(--radius-sm)', padding: '4px 10px', fontSize: '0.75rem'
              }}>
                <span style={{ color: 'var(--amber)', fontWeight: 700 }}>{c.citation_id}</span>
                <span className="text-muted"> — {c.document_name}{c.page_number ? ` p.${c.page_number}` : ''}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
