import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AppLayout } from './components/AppLayout'
import { ToastProvider } from './components/ui'
import { ROUTE_ROLES } from './config/rbac'
import { AuthProvider, useAuth, type RoleName } from './context/AuthContext'
import { AdminOpsPage } from './pages/AdminOpsPage'
import { ApprovalsPage } from './pages/ApprovalsPage'
import { CampaignsPage } from './pages/CampaignsPage'
import { DashboardPage } from './pages/DashboardPage'
import { DbmReportsPage } from './pages/DbmReportsPage'
import { LoginPage } from './pages/LoginPage'
import { PartnersPage } from './pages/PartnersPage'
import { RulesSandboxPage } from './pages/RulesSandboxPage'
import { RunDetailPage } from './pages/RunDetailPage'
import { SuppressionPage } from './pages/SuppressionPage'
import { UploadPage } from './pages/UploadPage'

function RequireRole({ allowed, children }: { allowed: RoleName[]; children: JSX.Element }) {
  const { user } = useAuth()
  if (!user || !allowed.includes(user.role)) {
    return <Navigate to="/" replace />
  }
  return children
}

function ProtectedRoutes() {
  const { user, loading } = useAuth()
  if (loading) return <div style={{ padding: 32 }}>Loading MarketFlow...</div>
  if (!user) return <Navigate to="/login" replace />

  return (
    <AppLayout>
      <Routes>
        <Route path="/" element={<DashboardPage />} />
        <Route
          path="/upload"
          element={
            <RequireRole allowed={ROUTE_ROLES['/upload']}>
              <UploadPage />
            </RequireRole>
          }
        />
        <Route path="/runs/:id" element={<RunDetailPage />} />
        <Route path="/campaigns" element={<CampaignsPage />} />
        <Route path="/dbm-reports" element={<DbmReportsPage />} />
        <Route
          path="/approvals"
          element={
            <RequireRole allowed={ROUTE_ROLES['/approvals']}>
              <ApprovalsPage />
            </RequireRole>
          }
        />
        <Route
          path="/suppression"
          element={
            <RequireRole allowed={ROUTE_ROLES['/suppression']}>
              <SuppressionPage />
            </RequireRole>
          }
        />
        <Route
          path="/rules"
          element={
            <RequireRole allowed={ROUTE_ROLES['/rules']}>
              <RulesSandboxPage />
            </RequireRole>
          }
        />
        <Route
          path="/partners"
          element={
            <RequireRole allowed={ROUTE_ROLES['/partners']}>
              <PartnersPage />
            </RequireRole>
          }
        />
        <Route
          path="/admin"
          element={
            <RequireRole allowed={ROUTE_ROLES['/admin']}>
              <AdminOpsPage />
            </RequireRole>
          }
        />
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
