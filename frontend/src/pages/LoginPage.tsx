import { useEffect, useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { Shield, Eye, EyeOff, UserPlus, LogIn, CheckCircle2 } from 'lucide-react'
import { apiRequest } from '../api/client'
import { BrandLogo } from '../components/BrandLogo'
import { Button, Input, Select } from '../components/ui'
import { useAuth, type RoleName } from '../context/AuthContext'

interface RoleOption {
  role: RoleName
  sampleEmail: string
  scope: string
  piiAccess: string
  unmasked: boolean
  signupNote: string
  requiresPartners: boolean
}

const ROLE_OPTIONS: RoleOption[] = [
  {
    role: 'Admin',
    sampleEmail: 'admin@lbg.com',
    scope: 'Global (All Partners)',
    piiAccess: 'Unmasked PII',
    unmasked: true,
    signupNote: 'Requires strict Admin approval & business justification. Grants user/role management and global access.',
    requiresPartners: false,
  },
  {
    role: 'Data Operations',
    sampleEmail: 'ops@lbg.com',
    scope: 'Global (All Partners)',
    piiAccess: 'Unmasked PII',
    unmasked: true,
    signupNote: 'Requires Admin approval & operational justification. Grants pipeline ops, checker approvals & reference imports.',
    requiresPartners: false,
  },
  {
    role: 'Analyst',
    sampleEmail: 'analyst@lbg.com',
    scope: 'Assigned Partners Only',
    piiAccess: 'Masked PII',
    unmasked: false,
    signupNote: 'Requires Admin approval & partner assignment. Grants partner-scoped analysis, runs & maker requests.',
    requiresPartners: true,
  },
  {
    role: 'Read-only',
    sampleEmail: 'readonly@lbg.com',
    scope: 'Assigned Partners Only',
    piiAccess: 'Masked PII',
    unmasked: false,
    signupNote: 'Requires Admin approval & partner assignment. Grants view-only dashboard, lineage & audit visibility.',
    requiresPartners: true,
  },
]

interface AccessRequestResult {
  id: number
  email: string
  requested_role: RoleName
  status: string
}

interface PublicPartner {
  id: number
  code: string
  name: string
}

export function LoginPage() {
  const { login } = useAuth()
  const navigate = useNavigate()

  const [mode, setMode] = useState<'login' | 'signup'>('login')
  const [selectedRole, setSelectedRole] = useState<RoleName>('Admin')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  // Access request (signup) state
  const [fullName, setFullName] = useState('')
  const [signupEmail, setSignupEmail] = useState('')
  const [signupPassword, setSignupPassword] = useState('')
  const [requestedRole, setRequestedRole] = useState<RoleName>('Read-only')
  const [activePartners, setActivePartners] = useState<PublicPartner[]>([])
  const [selectedPartnerId, setSelectedPartnerId] = useState('')
  const [justification, setJustification] = useState('')
  const [signupResult, setSignupResult] = useState<AccessRequestResult | null>(null)

  useEffect(() => {
    apiRequest<PublicPartner[]>('/api/v1/partners/public')
      .then((list) => {
        setActivePartners(list)
        if (list.length > 0) setSelectedPartnerId(String(list[0].id))
      })
      .catch(() => setActivePartners([]))
  }, [])

  const activeRoleMeta = ROLE_OPTIONS.find((r) => r.role === requestedRole) || ROLE_OPTIONS[3]

  function handleRoleSelect(opt: RoleOption) {
    setSelectedRole(opt.role)
    setEmail(opt.sampleEmail)
    setError('')
  }

  async function handleLoginSubmit(e: FormEvent) {
    e.preventDefault()
    setError('')
    setSubmitting(true)
    try {
      await login(email, password)
      navigate('/')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Sign-in failed')
    } finally {
      setSubmitting(false)
    }
  }

  async function handleSignupSubmit(e: FormEvent) {
    e.preventDefault()
    setError('')
    setSignupResult(null)

    const parsedPartners =
      activeRoleMeta.requiresPartners && selectedPartnerId
        ? [Number(selectedPartnerId)]
        : []

    if (activeRoleMeta.requiresPartners && parsedPartners.length === 0) {
      setError(`Please select an active Partner for the ${requestedRole} role.`)
      return
    }

    setSubmitting(true)
    try {
      const res = await apiRequest<AccessRequestResult>('/api/v1/auth/access-requests', {
        method: 'POST',
        body: JSON.stringify({
          email: signupEmail,
          full_name: fullName,
          password: signupPassword,
          requested_role: requestedRole,
          requested_partner_ids: parsedPartners,
          justification,
        }),
      })
      setSignupResult(res)
      setFullName('')
      setSignupEmail('')
      setSignupPassword('')
      setJustification('')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Access request submission failed')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div
      style={{
        minHeight: '100vh',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        backgroundColor: 'var(--color-bg)',
        padding: 16,
      }}
    >
      <div className="mf-card" style={{ width: '100%', maxWidth: 560 }}>
        <div style={{ marginBottom: 20, display: 'flex', alignItems: 'center', gap: 14 }}>
          <BrandLogo size={42} variant="light" />
          <div>
            <div style={{ fontSize: 12, fontWeight: 700, color: 'var(--color-primary)', textTransform: 'uppercase' }}>
              LBG Direct Mail Platform
            </div>
            <h1 style={{ marginTop: 2 }}>MarketFlow Access Portal</h1>
            <p style={{ fontSize: 13, color: 'var(--color-text-secondary)', marginTop: 4 }}>
              Enterprise data hygiene, tolerance control &amp; campaign mail optimization
            </p>
          </div>
        </div>

        {/* Mode Switcher */}
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: '1fr 1fr',
            gap: 8,
            padding: 4,
            backgroundColor: 'var(--color-bg)',
            borderRadius: 'var(--radius-md)',
            border: '1px solid var(--color-border)',
            marginBottom: 20,
          }}
        >
          <button
            type="button"
            onClick={() => {
              setMode('login')
              setError('')
            }}
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              gap: 8,
              padding: '8px 12px',
              borderRadius: 'var(--radius-sm)',
              border: 'none',
              cursor: 'pointer',
              fontWeight: 600,
              fontSize: 13,
              backgroundColor: mode === 'login' ? 'var(--color-surface)' : 'transparent',
              color: mode === 'login' ? 'var(--color-primary)' : 'var(--color-text-secondary)',
              boxShadow: mode === 'login' ? 'var(--shadow-card)' : 'none',
            }}
          >
            <LogIn size={15} /> Sign In
          </button>
          <button
            type="button"
            onClick={() => {
              setMode('signup')
              setError('')
            }}
            style={{
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              gap: 8,
              padding: '8px 12px',
              borderRadius: 'var(--radius-sm)',
              border: 'none',
              cursor: 'pointer',
              fontWeight: 600,
              fontSize: 13,
              backgroundColor: mode === 'signup' ? 'var(--color-surface)' : 'transparent',
              color: mode === 'signup' ? 'var(--color-primary)' : 'var(--color-text-secondary)',
              boxShadow: mode === 'signup' ? 'var(--shadow-card)' : 'none',
            }}
          >
            <UserPlus size={15} /> Request Access (Sign Up)
          </button>
        </div>

        {mode === 'login' ? (
          <>
            <div style={{ marginBottom: 16 }}>
              <div style={{ fontSize: 12, fontWeight: 600, color: 'var(--color-text-secondary)', marginBottom: 8 }}>
                Select Role Profile (prefills work email)
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
                {ROLE_OPTIONS.map((opt) => {
                  const isSelected = selectedRole === opt.role && email === opt.sampleEmail
                  return (
                    <button
                      key={opt.role}
                      type="button"
                      onClick={() => handleRoleSelect(opt)}
                      style={{
                        textAlign: 'left',
                        padding: '10px 12px',
                        borderRadius: 'var(--radius-md)',
                        border: isSelected
                          ? '1.5px solid var(--color-primary)'
                          : '1px solid var(--color-border)',
                        backgroundColor: isSelected ? 'var(--color-info-bg)' : 'var(--color-surface)',
                        cursor: 'pointer',
                        transition: 'var(--transition-fast)',
                      }}
                    >
                      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 4 }}>
                        <span style={{ fontWeight: 700, fontSize: 13, color: 'var(--color-navy)' }}>
                          {opt.role}
                        </span>
                        <span
                          style={{
                            display: 'inline-flex',
                            alignItems: 'center',
                            gap: 4,
                            fontSize: 11,
                            fontWeight: 600,
                            color: opt.unmasked ? 'var(--color-primary)' : 'var(--color-text-secondary)',
                          }}
                        >
                          {opt.unmasked ? <Eye size={12} /> : <EyeOff size={12} />}
                          {opt.piiAccess}
                        </span>
                      </div>
                      <div style={{ fontSize: 11, color: 'var(--color-text-secondary)', marginTop: 4 }}>
                        {opt.scope}
                      </div>
                    </button>
                  )
                })}
              </div>
            </div>

            <form onSubmit={handleLoginSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
              <Input
                label="Work Email"
                type="email"
                placeholder="admin@lbg.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />
              <Input
                label="Password"
                type="password"
                placeholder="Enter your password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
              {error && (
                <div
                  style={{
                    padding: '8px 12px',
                    borderRadius: 'var(--radius-md)',
                    backgroundColor: 'var(--color-danger-bg)',
                    color: 'var(--color-danger)',
                    fontSize: 13,
                  }}
                >
                  {error}
                </div>
              )}
              <Button type="submit" loading={submitting} style={{ width: '100%', marginTop: 4 }}>
                Sign in
              </Button>
            </form>
          </>
        ) : (
          <form onSubmit={handleSignupSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            <div
              style={{
                display: 'flex',
                alignItems: 'flex-start',
                gap: 10,
                padding: '10px 12px',
                borderRadius: 'var(--radius-md)',
                backgroundColor: 'var(--color-info-bg)',
                border: '1px solid var(--color-border)',
                fontSize: 12,
                color: 'var(--color-navy)',
              }}
            >
              <Shield size={16} style={{ flexShrink: 0, marginTop: 2, color: 'var(--color-primary)' }} />
              <div>
                <strong>Admin Approval Required:</strong> New accounts are queued as{' '}
                <code>PENDING</code>. Only an <strong>Admin</strong> can approve access and assign your final role and partner scope.
              </div>
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
              <Input
                label="Full Name"
                placeholder="Jane Smith"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                required
              />
              <Input
                label="Work Email"
                type="email"
                placeholder="jane.smith@lbg.com"
                value={signupEmail}
                onChange={(e) => setSignupEmail(e.target.value)}
                required
              />
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
              <Select
                label="Requested Role"
                value={requestedRole}
                onChange={(e) => setRequestedRole(e.target.value as RoleName)}
                required
              >
                {ROLE_OPTIONS.map((opt) => (
                  <option key={opt.role} value={opt.role}>
                    {opt.role} ({opt.piiAccess})
                  </option>
                ))}
              </Select>

              {activeRoleMeta.requiresPartners ? (
                <Select
                  label="Requested Partner"
                  value={selectedPartnerId}
                  onChange={(e) => setSelectedPartnerId(e.target.value)}
                  required
                >
                  {activePartners.length === 0 ? (
                    <option value="">No active partners available</option>
                  ) : (
                    activePartners.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.name} ({p.code})
                      </option>
                    ))
                  )}
                </Select>
              ) : (
                <Input
                  label="Partner Scope"
                  value="Global (Assigned by Admin)"
                  disabled
                />
              )}
            </div>

            <div
              style={{
                padding: '8px 12px',
                borderRadius: 'var(--radius-sm)',
                backgroundColor: 'var(--color-bg)',
                border: '1px solid var(--color-border)',
                fontSize: 12,
                color: 'var(--color-text-secondary)',
              }}
            >
              <strong>{activeRoleMeta.role} Policy:</strong> {activeRoleMeta.signupNote}
            </div>

            <Input
              label="Password (min 8 characters)"
              type="password"
              placeholder="Create a strong password"
              minLength={8}
              value={signupPassword}
              onChange={(e) => setSignupPassword(e.target.value)}
              required
            />

            <div className="mf-field">
              <label className="mf-label">
                Business Justification <span style={{ color: 'var(--color-danger)' }}>*</span>
              </label>
              <textarea
                className="mf-input"
                rows={3}
                placeholder="Explain why you need this role and which partner feeds you support..."
                value={justification}
                onChange={(e) => setJustification(e.target.value)}
                minLength={5}
                required
                style={{ resize: 'vertical', fontFamily: 'inherit' }}
              />
            </div>

            {error && (
              <div
                style={{
                  padding: '8px 12px',
                  borderRadius: 'var(--radius-md)',
                  backgroundColor: 'var(--color-danger-bg)',
                  color: 'var(--color-danger)',
                  fontSize: 13,
                }}
              >
                {error}
              </div>
            )}

            {signupResult && (
              <div
                style={{
                  display: 'flex',
                  alignItems: 'flex-start',
                  gap: 8,
                  padding: '10px 12px',
                  borderRadius: 'var(--radius-md)',
                  backgroundColor: 'var(--color-success-bg)',
                  color: 'var(--color-success)',
                  fontSize: 13,
                }}
              >
                <CheckCircle2 size={16} style={{ flexShrink: 0, marginTop: 2 }} />
                <div>
                  Request #{signupResult.id} submitted for <strong>{signupResult.email}</strong> (
                  <code>{signupResult.status}</code>). An Admin will review and activate your account.
                </div>
              </div>
            )}

            <Button type="submit" loading={submitting} style={{ width: '100%' }}>
              Submit Access Request
            </Button>
          </form>
        )}
      </div>
    </div>
  )
}
