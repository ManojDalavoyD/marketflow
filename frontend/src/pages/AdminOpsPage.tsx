import { useEffect, useState } from 'react'
import { apiRequest } from '../api/client'
import { Button, Card, StatCard, StatusBadge, useToast } from '../components/ui'
import { useAuth, type RoleName } from '../context/AuthContext'

interface AuditItem {
  id: number
  actor_email: string
  actor_role: string
  action: string
  entity_type: string
  entity_id: string
  created_at: string
}

interface RefDataset {
  id: number
  dataset_type: string
  version: number
  name: string
  record_count: number
  status: string
}

interface MetricsData {
  runs_by_status: Record<string, number>
  total_records_in: number
  total_records_mailable: number
  total_records_rejected: number
}

interface AccessRequestItem {
  id: number
  email: string
  full_name: string
  requested_role: RoleName
  requested_partner_ids: number[]
  justification: string
  status: 'PENDING' | 'APPROVED' | 'REJECTED'
  assigned_role: RoleName | null
  assigned_partner_ids: number[] | null
  reviewed_by_email: string | null
  created_at: string
}

interface PlatformUserItem {
  id: number
  email: string
  full_name: string
  role: RoleName
  partner_ids: number[]
  is_active: boolean
}

const ALL_ROLES: RoleName[] = ['Admin', 'Data Operations', 'Analyst', 'Read-only']

export function AdminOpsPage() {
  const { user } = useAuth()
  const { notify } = useToast()
  const [audits, setAudits] = useState<AuditItem[]>([])
  const [refs, setRefs] = useState<RefDataset[]>([])
  const [metrics, setMetrics] = useState<MetricsData | null>(null)
  const [health, setHealth] = useState('checking...')
  const [accessRequests, setAccessRequests] = useState<AccessRequestItem[]>([])
  const [platformUsers, setPlatformUsers] = useState<PlatformUserItem[]>([])
  const [roleDrafts, setRoleDrafts] = useState<Record<number, RoleName>>({})
  const [partnerDrafts, setPartnerDrafts] = useState<Record<number, string>>({})

  function load() {
    apiRequest<{ status: string; database: string }>('/api/v1/operations/health')
      .then((h) => setHealth(`${h.status.toUpperCase()} (DB: ${h.database})`))
      .catch(() => setHealth('DEGRADED'))
    apiRequest<MetricsData>('/api/v1/operations/metrics').then(setMetrics).catch(() => {})
    apiRequest<RefDataset[]>('/api/v1/reference/datasets').then(setRefs).catch(() => {})
    apiRequest<AuditItem[]>('/api/v1/audit-logs?limit=25').then(setAudits).catch(() => {})
    if (user?.role === 'Admin') {
      apiRequest<PlatformUserItem[]>('/api/v1/auth/users')
        .then(setPlatformUsers)
        .catch(() => {})
      apiRequest<AccessRequestItem[]>('/api/v1/auth/access-requests')
        .then((items) => {
          setAccessRequests(items)
          const rDrafts: Record<number, RoleName> = {}
          const pDrafts: Record<number, string> = {}
          for (const item of items) {
            rDrafts[item.id] = item.requested_role
            pDrafts[item.id] = item.requested_partner_ids.join(', ')
          }
          setRoleDrafts(rDrafts)
          setPartnerDrafts(pDrafts)
        })
        .catch(() => {})
    }
  }

  useEffect(load, [user?.role])

  async function decideAccessRequest(item: AccessRequestItem, approve: boolean) {
    const assignedRole = roleDrafts[item.id] || item.requested_role
    const rawPartners = (partnerDrafts[item.id] ?? '').trim()
    const assignedPartnerIds =
      assignedRole === 'Admin' || assignedRole === 'Data Operations'
        ? []
        : rawPartners
            .split(',')
            .map((s) => Number(s.trim()))
            .filter((n) => Number.isInteger(n) && n > 0)

    try {
      await apiRequest(`/api/v1/auth/access-requests/${item.id}/decide`, {
        method: 'POST',
        body: JSON.stringify({
          approve,
          assigned_role: approve ? assignedRole : null,
          assigned_partner_ids: approve ? assignedPartnerIds : null,
          comment: approve
            ? `Approved as ${assignedRole}`
            : 'Rejected by Admin',
        }),
      })
      notify('success', `Access request #${item.id} ${approve ? 'approved' : 'rejected'}`)
      load()
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Decision failed')
    }
  }

  async function toggleUserActive(target: PlatformUserItem) {
    try {
      await apiRequest(`/api/v1/auth/users/${target.id}`, {
        method: 'PATCH',
        body: JSON.stringify({ is_active: !target.is_active }),
      })
      notify('success', `${target.email} ${target.is_active ? 'suspended' : 'reactivated'}`)
      load()
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'User update failed')
    }
  }

  async function triggerPoll() {
    try {
      const res = await apiRequest<{ runs_triggered: number }>('/api/v1/operations/poll-intake', { method: 'POST' })
      notify('success', `S3 landing poll finished: ${res.runs_triggered} run(s) triggered`)
      load()
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Poll failed')
    }
  }

  async function runPurge() {
    try {
      const res = await apiRequest<{ purged_runs: number; purged_lineage_rows: number }>('/api/v1/operations/purge', {
        method: 'POST',
        body: JSON.stringify({}),
      })
      notify('success', `Audited purge complete: ${res.purged_runs} expired runs purged`)
      load()
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Purge failed')
    }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 12 }}>
        <div>
          <h1>Admin, Reference Data, Audit & Operations</h1>
          <p style={{ color: 'var(--color-text-secondary)', fontSize: 13, marginTop: 4 }}>
            System health, S3 automated intake polling, CASS/NCOA reference versions, retention purge & immutable audit log
          </p>
        </div>
        <div style={{ display: 'flex', gap: 8 }}>
          <Button variant="secondary" onClick={triggerPoll}>Poll S3 Landing Now</Button>
          <Button variant="danger" onClick={runPurge}>Run Retention Purge</Button>
        </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))', gap: 16 }}>
        <StatCard label="System Health" value={health} accent="success" />
        <StatCard label="Records Processed" value={metrics?.total_records_in.toLocaleString() || '0'} />
        <StatCard label="Mailable Output" value={metrics?.total_records_mailable.toLocaleString() || '0'} accent="primary" />
        <StatCard label="Reference Datasets" value={refs.length} />
      </div>

      {user?.role === 'Admin' && (
        <Card title="User &amp; Role Management (Admin Only)">
          <div className="mf-table-wrap">
            <table className="mf-table">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>User</th>
                  <th>Role</th>
                  <th>Partner Scope</th>
                  <th>Status</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {platformUsers.map((u) => (
                  <tr key={u.id}>
                    <td>#{u.id}</td>
                    <td>
                      <div style={{ fontWeight: 600 }}>{u.full_name}</div>
                      <div style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>{u.email}</div>
                    </td>
                    <td>{u.role}</td>
                    <td>{u.partner_ids.length ? u.partner_ids.join(', ') : 'Global'}</td>
                    <td><StatusBadge status={u.is_active ? 'ACTIVE' : 'REJECTED'} /></td>
                    <td>
                      <Button
                        size="sm"
                        variant={u.is_active ? 'danger' : 'secondary'}
                        disabled={u.id === user.id}
                        onClick={() => toggleUserActive(u)}
                      >
                        {u.is_active ? 'Suspend' : 'Activate'}
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {user?.role === 'Admin' && (
        <Card title="User Access & Signup Requests (Admin Only)">
          <div className="mf-table-wrap">
            <table className="mf-table">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>User</th>
                  <th>Requested</th>
                  <th>Justification</th>
                  <th>Assign Role &amp; Partners</th>
                  <th>Status</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {accessRequests.length === 0 ? (
                  <tr>
                    <td colSpan={7} style={{ color: 'var(--color-text-secondary)', textAlign: 'center', padding: 16 }}>
                      No access requests submitted yet.
                    </td>
                  </tr>
                ) : (
                  accessRequests.map((req) => (
                    <tr key={req.id}>
                      <td>#{req.id}</td>
                      <td>
                        <div style={{ fontWeight: 600 }}>{req.full_name}</div>
                        <div style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>{req.email}</div>
                      </td>
                      <td>
                        <div>{req.requested_role}</div>
                        <div style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>
                          Partners: {req.requested_partner_ids.length ? req.requested_partner_ids.join(', ') : 'Global'}
                        </div>
                      </td>
                      <td style={{ maxWidth: 220, fontSize: 12 }}>{req.justification}</td>
                      <td>
                        {req.status === 'PENDING' ? (
                          <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
                            <select
                              className="mf-select"
                              value={roleDrafts[req.id] || req.requested_role}
                              onChange={(e) =>
                                setRoleDrafts((prev) => ({ ...prev, [req.id]: e.target.value as RoleName }))
                              }
                            >
                              {ALL_ROLES.map((r) => (
                                <option key={r} value={r}>{r}</option>
                              ))}
                            </select>
                            <input
                              className="mf-input"
                              placeholder="Partner IDs (e.g. 1)"
                              value={partnerDrafts[req.id] ?? ''}
                              disabled={
                                (roleDrafts[req.id] || req.requested_role) === 'Admin' ||
                                (roleDrafts[req.id] || req.requested_role) === 'Data Operations'
                              }
                              onChange={(e) =>
                                setPartnerDrafts((prev) => ({ ...prev, [req.id]: e.target.value }))
                              }
                            />
                          </div>
                        ) : (
                          <div style={{ fontSize: 12 }}>
                            {req.assigned_role || '—'}{' '}
                            {req.assigned_partner_ids && req.assigned_partner_ids.length > 0
                              ? `(Partners: ${req.assigned_partner_ids.join(', ')})`
                              : ''}
                          </div>
                        )}
                      </td>
                      <td><StatusBadge status={req.status} /></td>
                      <td>
                        {req.status === 'PENDING' ? (
                          <div style={{ display: 'flex', gap: 6 }}>
                            <Button size="sm" onClick={() => decideAccessRequest(req, true)}>
                              Approve
                            </Button>
                            <Button size="sm" variant="danger" onClick={() => decideAccessRequest(req, false)}>
                              Reject
                            </Button>
                          </div>
                        ) : (
                          <span style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>
                            {req.reviewed_by_email || 'Reviewed'}
                          </span>
                        )}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      <Card title="CASS & NCOA Reference Datasets">
        <div className="mf-table-wrap">
          <table className="mf-table">
            <thead>
              <tr><th>Type</th><th>Name</th><th>Version</th><th>Rows</th><th>Status</th></tr>
            </thead>
            <tbody>
              {refs.map((r) => (
                <tr key={r.id}>
                  <td style={{ fontWeight: 600 }}>{r.dataset_type}</td>
                  <td>{r.name}</td>
                  <td>v{r.version}</td>
                  <td>{r.record_count.toLocaleString()}</td>
                  <td><StatusBadge status={r.status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <Card title="Immutable Audit Log (Latest 25 Events)">
        <div className="mf-table-wrap">
          <table className="mf-table">
            <thead>
              <tr><th>ID</th><th>Actor</th><th>Role</th><th>Action</th><th>Entity</th><th>Timestamp</th></tr>
            </thead>
            <tbody>
              {audits.map((a) => (
                <tr key={a.id}>
                  <td>#{a.id}</td>
                  <td>{a.actor_email}</td>
                  <td>{a.actor_role}</td>
                  <td style={{ fontWeight: 600 }}>{a.action}</td>
                  <td>{a.entity_type}:{a.entity_id}</td>
                  <td style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>
                    {new Date(a.created_at).toLocaleString()}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  )
}
