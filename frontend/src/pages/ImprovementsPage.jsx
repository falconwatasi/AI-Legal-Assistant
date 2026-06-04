import ImprovementDashboard from '../components/ImprovementDashboard'
import { TrendingUp } from 'lucide-react'

export default function ImprovementsPage() {
  return (
    <div>
      <div className="page-header">
        <h1>Improvement Loop</h1>
        <p>Patterns learned from operator edits — applied to every future draft</p>
      </div>
      <ImprovementDashboard />
    </div>
  )
}
