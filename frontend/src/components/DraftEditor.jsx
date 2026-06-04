import { useState } from 'react'
import { Save, CheckCircle, AlertCircle, GitCompare } from 'lucide-react'
import { editsApi } from '../api/client'

export default function DraftEditor({ draft, onSaved }) {
  const [currentContent, setCurrentContent] = useState(draft?.content || '')
  const [editedContent, setEditedContent] = useState(draft?.content || '')
  const [saving, setSaving] = useState(false)
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)

  const hasChanges = editedContent !== currentContent


  const submit = async () => {
    if (!hasChanges) return
    setSaving(true)
    setError(null)
    setResult(null)
    try {
      const { data } = await editsApi.submit({
        draft_id: draft.id,
        original_content: currentContent,
        edited_content: editedContent,
      })
      setResult(data)
      setCurrentContent(editedContent)
      if (onSaved) onSaved(data)
    } catch (e) {
      setError(e.message)
    } finally {
      setSaving(false)
    }
  }

  return (
    <div>
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-2">
          <GitCompare size={18} color="var(--amber)" />
          <span className="section-title">Edit Draft</span>
          {hasChanges && <span className="badge badge-pending">Unsaved changes</span>}
        </div>
        <button
          className="btn btn-primary btn-sm"
          onClick={submit}
          disabled={saving || !hasChanges}
        >
          {saving
            ? <><span className="spinner" style={{ width: 14, height: 14 }} /> Analyzing…</>
            : <><Save size={14} /> Save & Analyze</>}
        </button>
      </div>

      <textarea
        className="textarea font-mono"
        style={{ minHeight: '60vh', fontSize: '0.78rem', lineHeight: 1.8 }}
        value={editedContent}
        onChange={e => setEditedContent(e.target.value)}
        spellCheck={false}
      />

      {error && (
        <div className="alert alert-error mt-2">
          <AlertCircle size={16} /> {error}
        </div>
      )}

      {result && (
        <div className="alert alert-success mt-2">
          <CheckCircle size={16} />
          <div>
            <strong>Edit analyzed!</strong> {result.edit_categories?.length} edit type(s) found,{' '}
            {result.extracted_patterns?.length} pattern(s) extracted.
            <br />
            <span className="text-xs text-muted">Edit distance: {result.edit_distance} chars · {result.diff_summary}</span>
          </div>
        </div>
      )}

      {result?.extracted_patterns?.length > 0 && (
        <div style={{ marginTop: 12 }}>
          <div className="section-title" style={{ marginBottom: 8, fontSize: '0.8rem' }}>🧠 Learned Patterns</div>
          {result.extracted_patterns.map((p, i) => (
            <div key={i} className="pattern-card">
              <div className="pattern-type">{p.pattern_type}</div>
              <div className="pattern-instruction">{p.instruction}</div>
              <div className="pattern-description">{p.description}</div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
