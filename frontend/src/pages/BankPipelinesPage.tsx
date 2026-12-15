import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { CheckCircle2, CloudDownload, GitBranch, Play, RefreshCw, Trash2, UploadCloud } from 'lucide-react'
import { apiRequest } from '../api/client'
import { Button, Card, StatusBadge, useToast } from '../components/ui'
import { useAuth } from '../context/AuthContext'
import { isWriteRole } from '../config/rbac'

interface AvailablePipelineOption {
  id: number
  name: string
  version: number
  status: string
  active_steps_count: number
  is_global: boolean
  is_default: boolean
}

interface BankHubItem {
  partner_id: number
  code: string
  name: string
  default_pipeline_id: number | null
  s3_landing_bucket: string
  s3_landing_prefix: string
  delivery_schedule_cron: string | null
  available_pipelines: AvailablePipelineOption[]
  active_pipeline: {
    id: number
    name: string
    version: number
    status: string
    active_steps_count: number
    is_global_fallback: boolean
  } | null
  active_layout: {
    id: number
    name: string
    version: number
    column_count: number
  } | null
  active_campaign: {
    id: number
    campaign_code: string
    name: string
    product_code: string
    end_date: string | null
  } | null
  staged_ready_count: number
  total_runs: number
  last_run: {
    id: number
    status: string
    campaign_code: string
    total_in: number
    total_mailable: number
    created_at: string
  } | null
}

interface BankHubResponse {
  banks: BankHubItem[]
  expired_intake_count: number
  expired_campaign_count: number
}

export function BankPipelinesPage() {
  const { user } = useAuth()
  const { notify } = useToast()
  const navigate = useNavigate()
  const canWrite = isWriteRole(user?.role)

  const [data, setData] = useState<BankHubResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [pollingId, setPollingId] = useState<number | null>(null)
  const [savingDefaultId, setSavingDefaultId] = useState<number | null>(null)
  const [selectedPipeByBank, setSelectedPipeByBank] = useState<Record<number, string>>({})
  const [cleaning, setCleaning] = useState(false)

  async function loadHub() {
    setLoading(true)
    try {
      const res = await apiRequest<BankHubResponse>('/api/v1/partners/pipeline-hub')
      const bankList = Array.isArray(res?.banks) ? res.banks : []
      setData({
        banks: bankList,
        expired_intake_count: Number(res?.expired_intake_count || 0),
        expired_campaign_count: Number(res?.expired_campaign_count || 0),
      })
      const initial: Record<number, string> = {}
      for (const b of bankList) {
        if (b.active_pipeline) initial[b.partner_id] = String(b.active_pipeline.id)
      }
      setSelectedPipeByBank(initial)
    } catch (err) {
      notify('error', (err as Error).message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void loadHub()
  }, [])

  async function handleSetActiveDefault(bank: BankHubItem) {
    const chosenId = Number(selectedPipeByBank[bank.partner_id] || bank.active_pipeline?.id || 0)
    if (!chosenId) return
    setSavingDefaultId(bank.partner_id)
    try {
      const res = await apiRequest<{ pipeline_name: string; version: number }>(
        `/api/v1/partners/${bank.partner_id}/active-pipeline`,
        {
          method: 'POST',
          body: JSON.stringify({ pipeline_id: chosenId }),
        },
      )
      notify('success', `${bank.code}: Active default pipeline set to ${res.pipeline_name} (v${res.version})`)
      await loadHub()
    } catch (err) {
      notify('error', (err as Error).message)
    } finally {
      setSavingDefaultId(null)
    }
  }

  async function handleS3AutoRun(bank: BankHubItem) {
    setPollingId(bank.partner_id)
    try {
      const res = await apiRequest<{ partner_code: string; runs_triggered: number; run_ids: number[] }>(
        `/api/v1/partners/${bank.partner_id}/s3-auto-run`,
        { method: 'POST' },
      )
      if (res.runs_triggered > 0) {
        notify('success', `${bank.code}: Triggered ${res.runs_triggered} S3 auto-run(s) (#${res.run_ids.join(', #')}) using ${bank.active_pipeline?.name || 'Active Pipeline'}`)
      } else {
        notify('info', `${bank.code}: No new un-ingested CSV/XLSX files found in ${bank.s3_landing_prefix}`)
      }
      await loadHub()
    } catch (err) {
      notify('error', (err as Error).message)
    } finally {
      setPollingId(null)
    }
  }

  async function handleCleanupExpired() {
    setCleaning(true)
    try {
      const res = await apiRequest<{ deleted_intake_checks: number; deleted_campaigns: number }>(
        '/api/v1/operations/cleanup-expired?campaign_grace_days=7',
        { method: 'POST' },
      )
      notify(
        'success',
        `RDS Cleanup complete: removed ${res.deleted_intake_checks} expired staged file(s) and ${res.deleted_campaigns} expired campaign(s).`,
      )
      await loadHub()
    } catch (err) {
      notify('error', (err as Error).message)
    } finally {
      setCleaning(false)
    }
  }

  const banks = data?.banks || []

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: 12 }}>
        <div>
          <h1 style={{ fontSize: 22, fontWeight: 700, color: 'var(--color-navy)', margin: 0 }}>
            Bank Active Pipelines &amp; Auto-Run
          </h1>
          <p style={{ fontSize: 13, color: 'var(--color-text-secondary)', marginTop: 4 }}>
            View each Partner Bank&apos;s current active default pipeline in RDS and switch it anytime — used automatically by Direct Jobs (when no pipeline is overridden) and S3 Auto-Intake.
          </p>
        </div>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          {canWrite && (
            <Button type="button" variant="secondary" loading={cleaning} onClick={handleCleanupExpired}>
              <Trash2 size={14} /> Cleanup Expired RDS ({(data?.expired_intake_count || 0) + (data?.expired_campaign_count || 0)})
            </Button>
          )}
          <Button type="button" variant="secondary" loading={loading} onClick={loadHub}>
            <RefreshCw size={14} /> Refresh
          </Button>
        </div>
      </div>

      <Card title="Partner Bank Default Pipelines (Live RDS Mapping)">
        {loading && banks.length === 0 ? (
          <div style={{ padding: 20, fontSize: 13, color: 'var(--color-text-secondary)' }}>Loading partner bank pipelines...</div>
        ) : banks.length === 0 ? (
          <div style={{ padding: 20, fontSize: 13, color: 'var(--color-text-secondary)' }}>No active partner banks found.</div>
        ) : (
          <div className="mf-table-wrap">
            <table className="mf-table">
              <thead>
                <tr>
                  <th>Partner Bank</th>
                  <th>Current Active Default Pipeline</th>
                  <th>Change Default Pipeline</th>
                  <th>Layout &amp; Campaign</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {banks.map((bank) => (
                  <tr key={bank.partner_id}>
                    <td>
                      <div style={{ fontWeight: 700, color: 'var(--color-navy)' }}>{bank.name}</div>
                      <div style={{ fontSize: 11, color: 'var(--color-text-secondary)', fontFamily: 'monospace' }}>
                        {bank.code} · {bank.s3_landing_prefix}
                      </div>
                    </td>
                    <td>
                      {bank.active_pipeline ? (
                        <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
                          <div style={{ fontWeight: 600 }}>
                            {bank.active_pipeline.name} (v{bank.active_pipeline.version})
                          </div>
                          <div style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
                            <StatusBadge status={bank.active_pipeline.status} />
                            <span style={{ fontSize: 11, color: 'var(--color-text-secondary)' }}>
                              {bank.active_pipeline.active_steps_count} active steps
                            </span>
                          </div>
                        </div>
                      ) : (
                        <span style={{ color: 'var(--color-text-secondary)', fontSize: 12 }}>No active pipeline</span>
                      )}
                    </td>
                    <td>
                      <div style={{ display: 'flex', gap: 6, alignItems: 'center', minWidth: 260 }}>
                        <select
                          className="mf-select"
                          style={{ flex: 1, fontSize: 12 }}
                          value={selectedPipeByBank[bank.partner_id] || ''}
                          disabled={!canWrite}
                          onChange={(e) =>
                            setSelectedPipeByBank((prev) => ({ ...prev, [bank.partner_id]: e.target.value }))
                          }
                        >
                          {(bank.available_pipelines || []).map((ap) => (
                            <option key={ap.id} value={ap.id}>
                              {ap.name} (v{ap.version} · {ap.active_steps_count} steps · {ap.status})
                              {ap.is_default ? ' ★ ACTIVE' : ''}
                            </option>
                          ))}
                        </select>
                        {canWrite && (
                          <Button
                            type="button"
                            size="sm"
                            variant={
                              String(selectedPipeByBank[bank.partner_id] || '') === String(bank.active_pipeline?.id || '')
                                ? 'secondary'
                                : 'primary'
                            }
                            disabled={
                              String(selectedPipeByBank[bank.partner_id] || '') === String(bank.active_pipeline?.id || '')
                            }
                            loading={savingDefaultId === bank.partner_id}
                            onClick={() => handleSetActiveDefault(bank)}
                          >
                            <CheckCircle2 size={13} />{' '}
                            {String(selectedPipeByBank[bank.partner_id] || '') === String(bank.active_pipeline?.id || '')
                              ? 'Active ✓'
                              : 'Set Active'}
                          </Button>
                        )}
                      </div>
                    </td>
                    <td style={{ fontSize: 12 }}>
                      <div>
                        Layout: <strong>{bank.active_layout ? `v${bank.active_layout.version} (${bank.active_layout.column_count} cols)` : 'None'}</strong>
                      </div>
                      <div style={{ color: 'var(--color-text-secondary)' }}>
                        Campaign: <strong>{bank.active_campaign ? bank.active_campaign.campaign_code : 'AUTO_WEEKLY'}</strong>
                      </div>
                      {bank.last_run && (
                        <div style={{ fontSize: 11, color: 'var(--color-text-secondary)' }}>
                          Last Run #{bank.last_run.id}: {bank.last_run.total_mailable}/{bank.last_run.total_in} mailable
                        </div>
                      )}
                    </td>
                    <td>
                      <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                        {canWrite && (
                          <Button
                            type="button"
                            size="sm"
                            onClick={() => navigate(`/upload?partner_id=${bank.partner_id}`)}
                          >
                            <UploadCloud size={13} /> Direct Run
                          </Button>
                        )}
                        {canWrite && (
                          <Button
                            type="button"
                            size="sm"
                            variant="secondary"
                            loading={pollingId === bank.partner_id}
                            onClick={() => handleS3AutoRun(bank)}
                          >
                            <CloudDownload size={13} /> Poll S3
                          </Button>
                        )}
                        <Button
                          type="button"
                          size="sm"
                          variant="secondary"
                          onClick={() => navigate(`/pipeline-designer?partner_id=${bank.partner_id}`)}
                        >
                          <GitBranch size={13} /> Edit
                        </Button>
                        {bank.last_run && (
                          <Button
                            type="button"
                            size="sm"
                            variant="secondary"
                            onClick={() => navigate(`/runs/${bank.last_run!.id}`)}
                          >
                            <Play size={13} /> Run
                          </Button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  )
}
