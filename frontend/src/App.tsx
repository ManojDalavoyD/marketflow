import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AppLayout } from './components/AppLayout'
import { ToastProvider } from './components/ui'
import { AuthProvider, useAuth } from './context/AuthContext'
import { AdminOpsPage } from './pages/AdminOpsPage'
import { ApprovalsPage } from './pages/ApprovalsPage'
import { DashboardPage } from './pages/DashboardPage'
import { LineagePage } from './pages/LineagePage'
import { LoginPage } from './pages/LoginPage'
import { PartnersPage } from './pages/PartnersPage'
import { RulesSandboxPage } from './pages/RulesSandboxPage'
import { RunDetailPage } from './pages/RunDetailPage'
import { SuppressionPage } from './pages/SuppressionPage'
import { UploadPage } from './pages/UploadPage'

function ProtectedRoutes() {
  const { user, loading } = useAuth()
  if (loading) return <div style={{ padding: 32 }}>Loading MarketFlow...</div>
  if (!user) return <Navigate to="/login" replace />

  return (
    <AppLayout>
      <Routes>
        <Route path="/" element={<DashboardPage />} />
        <Route path="/upload" element={<UploadPage />} />
        <Route path="/runs/:id" element={<RunDetailPage />} />
        <Route path="/lineage" element={<LineagePage />} />
        <Route path="/approvals" element={<ApprovalsPage />} />
        <Route path="/suppression" element={<SuppressionPage />} />
        <Route path="/rules" element={<RulesSandboxPage />} />
        <Route path="/partners" element={<PartnersPage />} />
        <Route path="/admin" element={<AdminOpsPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </AppLayout>
  )
}

export default function App() {
  return (
    <AuthProvider>
      <ToastProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route path="/*" element={<ProtectedRoutes />} />
          </Routes>
        </BrowserRouter>
      </ToastProvider>
    </AuthProvider>
  )
}
