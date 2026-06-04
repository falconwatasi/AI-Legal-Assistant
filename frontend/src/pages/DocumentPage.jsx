import { useState } from 'react'
import DocumentUpload from '../components/DocumentUpload'
import DocumentList from '../components/DocumentList'
import { FilePlus } from 'lucide-react'

export default function DocumentPage() {
  const [refreshKey, setRefreshKey] = useState(0)

  return (
    <div>
      <div className="page-header">
        <h1>Documents</h1>
        <p>Upload and manage legal documents — PDFs, scans, and handwritten notes</p>
      </div>

      <div className="card mb-6" style={{ marginBottom: 24 }}>
        <div className="flex items-center gap-2 mb-4">
          <FilePlus size={18} color="var(--amber)" />
          <div className="card-title">Upload Documents</div>
        </div>
        <DocumentUpload onUploaded={() => {
          // Poll for refresh after short delay so processing starts
          setTimeout(() => setRefreshKey(k => k + 1), 1500)
        }} />
      </div>

      <DocumentList refresh={refreshKey} />
    </div>
  )
}
