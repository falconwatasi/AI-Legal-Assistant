import { Search } from 'lucide-react'

export default function EvidencePanel({ evidence = [] }) {
  if (!evidence.length) {
    return (
      <div style={{ textAlign: 'center', padding: 32, color: 'var(--text-muted)' }}>
        <Search size={32} style={{ margin: '0 auto 8px', opacity: 0.3 }} />
        <div className="text-sm">No evidence items</div>
      </div>
    )
  }

  return (
    <div>
      <div className="section-title mb-4" style={{ marginBottom: 12 }}>
        Evidence Appendix ({evidence.length} items)
      </div>
      {evidence.map((ev, i) => (
        <div key={i} className="evidence-item">
          <div className="evidence-id">[{ev.evidence_id}]</div>
          <div className="evidence-source">
            📄 {ev.document_name}
            {ev.page_number ? ` · Page ${ev.page_number}` : ''}
            {ev.section ? ` · ${ev.section}` : ''}
          </div>
          <div className="evidence-text">"{ev.chunk_text?.slice(0, 300)}{ev.chunk_text?.length > 300 ? '…' : ''}"</div>
          <div className="evidence-score">
            ✓ Relevance: {(ev.relevance_score * 100).toFixed(0)}%
          </div>
        </div>
      ))}
    </div>
  )
}
