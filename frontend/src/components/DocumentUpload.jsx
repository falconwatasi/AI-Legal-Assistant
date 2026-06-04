import { useCallback, useState } from 'react'
import { useDropzone } from 'react-dropzone'
import { Upload, FileText, X, CheckCircle, AlertCircle } from 'lucide-react'
import { documentsApi } from '../api/client'

export default function DocumentUpload({ onUploaded }) {
  const [files, setFiles] = useState([])
  const [uploading, setUploading] = useState(false)
  const [results, setResults] = useState([])

  const onDrop = useCallback((accepted) => {
    setFiles(prev => [...prev, ...accepted])
    setResults([])
  }, [])

  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    onDrop,
    accept: {
      'application/pdf': ['.pdf'],
      'image/png': ['.png'],
      'image/jpeg': ['.jpg', '.jpeg'],
      'image/tiff': ['.tiff', '.tif'],
    },
    multiple: true,
  })

  const removeFile = (idx) => setFiles(f => f.filter((_, i) => i !== idx))

  const uploadAll = async () => {
    if (!files.length) return
    setUploading(true)
    const res = []
    for (const file of files) {
      try {
        const { data } = await documentsApi.upload(file)
        res.push({ name: file.name, status: 'success', data })
      } catch (err) {
        res.push({ name: file.name, status: 'error', error: err.message })
      }
    }
    setResults(res)
    setFiles([])
    setUploading(false)
    if (onUploaded) onUploaded()
  }

  return (
    <div>
      <div {...getRootProps()} className={`dropzone ${isDragActive ? 'active' : ''}`}>
        <input {...getInputProps()} />
        <div className="dropzone-icon">⚖️</div>
        <div className="dropzone-title">
          {isDragActive ? 'Drop files here…' : 'Drag & drop legal documents'}
        </div>
        <div className="dropzone-hint">PDF, PNG, JPG, TIFF — scanned, handwritten, or digital</div>
      </div>

      {files.length > 0 && (
        <div style={{ marginTop: 16 }}>
          {files.map((f, i) => (
            <div key={i} className="flex items-center justify-between" style={{
              padding: '10px 14px', background: 'var(--bg-secondary)',
              border: '1px solid var(--border)', borderRadius: 'var(--radius)',
              marginBottom: 8,
            }}>
              <div className="flex items-center gap-2">
                <FileText size={16} color="var(--amber)" />
                <span className="text-sm">{f.name}</span>
                <span className="text-xs text-muted">({(f.size / 1024).toFixed(1)} KB)</span>
              </div>
              <button onClick={() => removeFile(i)} className="btn btn-sm btn-danger" style={{ padding: '4px 8px' }}>
                <X size={14} />
              </button>
            </div>
          ))}
          <button className="btn btn-primary" onClick={uploadAll} disabled={uploading} style={{ marginTop: 8, width: '100%' }}>
            {uploading ? <><span className="spinner" style={{ width: 16, height: 16 }} /> Uploading…</> : <><Upload size={16} /> Upload {files.length} file{files.length > 1 ? 's' : ''}</>}
          </button>
        </div>
      )}

      {results.length > 0 && (
        <div style={{ marginTop: 12 }}>
          {results.map((r, i) => (
            <div key={i} className={`alert ${r.status === 'success' ? 'alert-success' : 'alert-error'}`}>
              {r.status === 'success' ? <CheckCircle size={16} /> : <AlertCircle size={16} />}
              <span>{r.name} — {r.status === 'success' ? `Processing started (Job: ${r.data.job_id?.slice(0,8)}…)` : r.error}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
