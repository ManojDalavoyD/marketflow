import { useState, type ReactNode } from 'react'
import { NavLink, useLocation } from 'react-router-dom'
import {
  Activity,
  Archive,
  BarChart3,
  Blocks,
  Building2,
  CheckSquare,
  CloudDownload,
  FileCheck2,
  GitBranch,
  LayoutDashboard,
  LogOut,
  Menu,
  Megaphone,
  ShieldBan,
  Sliders,
  UploadCloud,
} from 'lucide-react'
import { canAccessRoute } from '../config/rbac'
import { useAuth } from '../context/AuthContext'
import { BrandLogo } from './BrandLogo'

const NAV_ITEMS = [
  { to: '/', label: 'Jobs Overview', icon: LayoutDashboard },
  { to: '/intake', label: 'File Intake', icon: FileCheck2 },
  { to: '/upload', label: 'New Job', icon: UploadCloud },
  { to: '/pipeline-designer', label: 'Pipeline Designer', icon: GitBranch },
  { to: '/bank-pipelines', label: 'Bank & S3 Pipelines', icon: CloudDownload },
  { to: '/widgets', label: 'Widget Registry', icon: Blocks },
  { to: '/campaigns', label: 'Campaigns', icon: Megaphone },
  { to: '/dbm-reports', label: 'DBM Reports', icon: BarChart3 },
  { to: '/approvals', label: 'Approvals', icon: CheckSquare },
  { to: '/suppression', label: 'Suppression', icon: ShieldBan },
  { to: '/rules', label: 'Rules & Sandbox', icon: Sliders },
  { to: '/versions', label: 'Versions & Archive', icon: Archive },
  { to: '/partners', label: 'Partners', icon: Building2 },
  { to: '/admin', label: 'Admin & Operations', icon: Activity },
]

export function AppLayout({ children }: { children: ReactNode }) {
  const { user, logout } = useAuth()
  const [collapsed, setCollapsed] = useState(false)
  const location = useLocation()

  const visibleNavItems = NAV_ITEMS.filter((item) => canAccessRoute(user?.role, item.to))
  const activeItem = visibleNavItems.find((n) => n.to === location.pathname)

  return (
    <div style={{ display: 'flex', minHeight: '100vh', backgroundColor: 'var(--color-bg)' }}>
      {/* Dark Navy Sidebar (#142B4A) */}
      <aside
        style={{
          width: collapsed ? 68 : 248,
          backgroundColor: 'var(--color-navy)',
          color: '#ffffff',
          display: 'flex',
          flexDirection: 'column',
          transition: 'width var(--transition-slow)',
          flexShrink: 0,
        }}
      >
        <div
          style={{
            height: 60,
            display: 'flex',
            alignItems: 'center',
            justifyContent: collapsed ? 'center' : 'space-between',
            padding: '0 16px',
            borderBottom: '1px solid rgba(255,255,255,0.1)',
          }}
        >
          {!collapsed && (
            <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
              <BrandLogo size={32} variant="dark" />
              <div>
                <div style={{ fontWeight: 700, fontSize: 16, letterSpacing: '-0.01em' }}>MarketFlow</div>
                <div style={{ fontSize: 11, color: '#94a3b8' }}>LBG Direct Mail Platform</div>
              </div>
            </div>
          )}
          <button
            onClick={() => setCollapsed(!collapsed)}
            style={{ background: 'none', border: 'none', color: '#cbd5e1', cursor: 'pointer' }}
            aria-label="Toggle sidebar"
          >
            <Menu size={18} />
          </button>
        </div>

        <nav style={{ padding: '12px 8px', display: 'flex', flexDirection: 'column', gap: 4, flex: 1 }}>
          {visibleNavItems.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              style={({ isActive }) => ({
                display: 'flex',
                alignItems: 'center',
                gap: 12,
                padding: '10px 12px',
                borderRadius: 'var(--radius-md)',
                color: isActive ? '#ffffff' : '#cbd5e1',
                backgroundColor: isActive ? 'var(--color-primary)' : 'transparent',
                textDecoration: 'none',
                fontSize: 13,
                fontWeight: isActive ? 600 : 500,
                transition: 'background-color var(--transition-fast)',
              })}
            >
              <Icon size={18} style={{ flexShrink: 0 }} />
              {!collapsed && <span>{label}</span>}
            </NavLink>
          ))}
        </nav>

        <div
          style={{
            padding: 12,
            borderTop: '1px solid rgba(255,255,255,0.1)',
            fontSize: 12,
            color: '#94a3b8',
          }}
        >
          {!collapsed && <div>Role: {user?.role}</div>}
        </div>
      </aside>

      {/* Main Content */}
      <div style={{ flex: 1, display: 'flex', flexDirection: 'column', minWidth: 0 }}>
        {/* Top Bar */}
        <header
          style={{
            height: 60,
            backgroundColor: 'var(--color-surface)',
            borderBottom: '1px solid var(--color-border)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            padding: '0 24px',
          }}
        >
          <div style={{ fontSize: 14, fontWeight: 600, color: 'var(--color-navy)' }}>
            {activeItem?.label || 'Run Waterfall & Controls'}
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
            <div style={{ textAlign: 'right' }}>
              <div style={{ fontSize: 13, fontWeight: 600 }}>{user?.full_name}</div>
              <div style={{ fontSize: 11, color: 'var(--color-text-secondary)' }}>{user?.role}</div>
            </div>
            <button
              onClick={logout}
              className="mf-btn mf-btn-secondary mf-btn-sm"
              title="Sign out"
            >
              <LogOut size={14} />
              Sign out
            </button>
          </div>
        </header>

        <main style={{ padding: '24px 32px', maxWidth: 1400, width: '100%', margin: '0 auto' }}>
          {children}
        </main>
      </div>
    </div>
  )
}
