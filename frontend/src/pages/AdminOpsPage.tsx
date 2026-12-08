import { useEffect, useState } from 'react'
import { apiRequest } from '../api/client'
import { Button, Card, StatCard, StatusBadge, useToast } from '../components/ui'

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

export function AdminOpsPage() {
  const { notify } = useToast()
  const [audits, setAudits] = useState<AuditItem[]>([])
  const [refs, setRefs] = useState<RefDataset[]>([])
  const [metrics, setMetrics] = useState<MetricsData | null>(null)
  const [health, setHealth] = useState('checking...')

  function load() {
    apiRequest<{ status: string; database: string }>('/api/v1/operations/health')
      .then((h) => setHealth(`${h.status.toUpperCase()} (DB: ${h.database})`))
      .catch(() => setHealth('DEGRADED'))
    apiRequest<MetricsData>('/api/v1/operations/metrics').then(setMetrics).catch(() => {})
    apiRequest<RefDataset[]>('/api/v1/reference/datasets').then(setRefs).catch(() => {})
    apiRequest<AuditItem[]>('/api/v1/audit-logs?limit=25').then(setAudits).catch(() => {})
  }

  useEffect(load, [])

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
