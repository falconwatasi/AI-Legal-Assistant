import { useEffect, useState } from 'react'
import { CheckCircle, Clock, AlertCircle, Loader } from 'lucide-react'
import { jobsApi } from '../api/client'

const icons = {
  completed: <CheckCircle size={16} color="var(--success)" />,
  failed:    <AlertCircle size={16} color="var(--error)" />,
  running:   <Loader size={16} color="var(--info)" className="spin" />,
  pending:   <Clock size={16} color="var(--amber)" />,
}

export default function JobStatus({ jobId, onComplete }) {
  const [job, setJob] = useState(null)

  useEffect(() => {
    if (!jobId) return
    const poll = async () => {
      try {
        const { data } = await jobsApi.get(jobId)
        setJob(data)
        if (data.status === 'completed' && onComplete) onComplete(data)
        if (data.status !== 'completed' && data.status !== 'failed') {
          setTimeout(poll, 2000)
        }
      } catch (e) {
        console.error(e)
      }
    }
    poll()
  }, [jobId])

  if (!job) return null

  return (
    <div style={{
      display: 'flex', alignItems: 'center', gap: 10,
      padding: '8px 14px', background: 'var(--bg-secondary)',
      border: '1px solid var(--border)', borderRadius: 'var(--radius)',
      fontSize: '0.8rem',
    }}>
      {icons[job.status] || icons.pending}
      <span><strong>{job.job_type}</strong> — {job.status}</span>
      {job.status === 'running' && (
        <div className="progress-bar" style={{ width: 80 }}>
          <div className="progress-fill" style={{ width: `${job.progress * 100}%` }} />
        </div>
      )}
      {job.error && <span style={{ color: 'var(--error)' }}>{job.error}</span>}
    </div>
  )
}
