import { BrowserRouter, Routes, Route } from 'react-router-dom'
import Layout from './components/Layout'
import Dashboard from './pages/Dashboard'
import DocumentPage from './pages/DocumentPage'
import DocumentDetailPage from './pages/DocumentDetailPage'
import DraftPage from './pages/DraftPage'
import DraftDetailPage from './pages/DraftDetailPage'
import ImprovementsPage from './pages/ImprovementsPage'

export default function App() {
  return (
    <BrowserRouter>
      <Layout>
        <Routes>
          <Route path="/"                   element={<Dashboard />} />
          <Route path="/documents"          element={<DocumentPage />} />
          <Route path="/documents/:id"      element={<DocumentDetailPage />} />
          <Route path="/drafts"             element={<DraftPage />} />
          <Route path="/drafts/:id"         element={<DraftDetailPage />} />
          <Route path="/improvements"       element={<ImprovementsPage />} />
        </Routes>
      </Layout>
    </BrowserRouter>
  )
}
