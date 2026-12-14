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
      const res = await apiRequest<BankHubResponse>('/partners/pipeline-hub')
      setData(res)
      const initial: Record<number, string> = {}
      for (const b of res.banks) {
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
        `/partners/${bank.partner_id}/active-pipeline`,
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
        `/partners/${bank.partner_id}/s3-auto-run`,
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
        '/operations/cleanup-expired?campaign_grace_days=7',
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

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: 12 }}>
        <div>
          <h1 style={{ fontSize: 22, fontWeight: 700, color: 'var(--color-navy)', margin: 0 }}>
            Bank Active Pipelines &amp; Auto-Run
          </h1>
          <p style={{ fontSize: 13, color: 'var(--color-text-secondary)', marginTop: 4 }}>
            Choose each Partner Bank&apos;s active default pipeline in RDS — used automatically for Direct Jobs (when no pipeline is overridden) and S3 Auto-Intake.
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

      <Card title="How Default Bank Pipelines Work (Direct Run & S3 Auto-Intake)">
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: 12, fontSize: 12 }}>
          <div>
            <strong>1. Active Default Pipeline (RDS)</strong>
            <div style={{ color: 'var(--color-text-secondary)', marginTop: 2 }}>
              Select any pipeline below and click <strong>Set Active</strong>. It becomes the bank&apos;s default in RDS (<code>partners.default_pipeline_id</code>).
            </div>
          </div>
          <div>
            <strong>2. Direct Run (No Pipeline Configured)</strong>
            <div style={{ color: 'var(--color-text-secondary)', marginTop: 2 }}>
              When launching a job in <strong>New Job</strong> without selecting a custom pipeline, MarketFlow automatically runs this bank&apos;s Active Default Pipeline.
            </div>
          </div>
          <div>
            <strong>3. S3 Auto-Intake (SQS + 60s Beat)</strong>
            <div style={{ color: 'var(--color-text-secondary)', marginTop: 2 }}>
              Files dropped into a bank&apos;s S3 landing prefix also automatically execute that same Active Default Pipeline and active Campaign from RDS.
            </div>
          </div>
        </div>
      </Card>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(370px, 1fr))', gap: 16 }}>
        {(data?.banks || []).map((bank) => (
          <Card
            key={bank.partner_id}
            title={`${bank.name} (${bank.code})`}
            action={<StatusBadge status={bank.active_pipeline?.status || 'DRAFT'} />}
          >
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10, fontSize: 12 }}>
              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
                <div>
                  <div style={{ color: 'var(--color-text-secondary)' }}>Active Pipeline (RDS)</div>
                  <div style={{ fontWeight: 600 }}>
                    {bank.active_pipeline
                      ? `${bank.active_pipeline.name} (v${bank.active_pipeline.version} · ${bank.active_pipeline.active_steps_count} steps)`
                      : 'No published pipeline'}
                  </div>
                </div>
                <div>
                  <div style={{ color: 'var(--color-text-secondary)' }}>Active Layout</div>
                  <div style={{ fontWeight: 600 }}>
                    {bank.active_layout
                      ? `${bank.active_layout.name} (v${bank.active_layout.version} · ${bank.active_layout.column_count} cols)`
                      : 'Not configured'}
                  </div>
                </div>
                <div>
                  <div style={{ color: 'var(--color-text-secondary)' }}>Active Campaign</div>
                  <div style={{ fontWeight: 600 }}>
                    {bank.active_campaign
                      ? `${bank.active_campaign.campaign_code} (${bank.active_campaign.product_code})`
                      : 'AUTO_WEEKLY fallback'}
                  </div>
                </div>
                <div>
                  <div style={{ color: 'var(--color-text-secondary)' }}>Staged Ready / Total Runs</div>
                  <div style={{ fontWeight: 600 }}>
                    {bank.staged_ready_count} ready · {bank.total_runs} runs
                  </div>
                </div>
              </div>

              <div
                style={{
                  padding: '8px 10px',
                  borderRadius: 6,
                  backgroundColor: '#F8FAFC',
                  border: '1px solid var(--color-border)',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: 6,
                }}
              >
                <div style={{ fontSize: 11, fontWeight: 600, color: 'var(--color-navy)' }}>
                  Active Default Pipeline (Direct Run &amp; S3 Auto-Run)
                </div>
                <div style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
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
                      loading={savingDefaultId === bank.partner_id}
                      onClick={() => handleSetActiveDefault(bank)}
                    >
                      <CheckCircle2 size={13} /> Set Active
                    </Button>
                  )}
                </div>
              </div>

              <div
                style={{
                  padding: '8px 10px',
                  borderRadius: 6,
                  backgroundColor: '#F8FAFC',
                  border: '1px solid var(--color-border)',
                  fontFamily: 'monospace',
                  fontSize: 11,
                }}
              >
                s3://{bank.s3_landing_bucket}/{bank.s3_landing_prefix}
              </div>

              {bank.last_run && (
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: 11, color: 'var(--color-text-secondary)' }}>
                  <span>
                    Last Run #{bank.last_run.id} ({bank.last_run.campaign_code}): {bank.last_run.total_mailable}/{bank.last_run.total_in} mailable
                  </span>
                  <StatusBadge status={bank.last_run.status} />
                </div>
              )}

              <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginTop: 4 }}>
                {canWrite && (
                  <Button
                    type="button"
                    size="sm"
                    loading={pollingId === bank.partner_id}
                    onClick={() => handleS3AutoRun(bank)}
                  >
                    <CloudDownload size={13} /> Poll S3 &amp; Auto-Run
                  </Button>
                )}
                {canWrite && (
                  <Button
                    type="button"
                    size="sm"
                    variant="secondary"
                    onClick={() => navigate(`/upload?partner_id=${bank.partner_id}`)}
                  >
                    <UploadCloud size={13} /> Direct Run
                  </Button>
                )}
                <Button
                  type="button"
                  size="sm"
                  variant="secondary"
                  onClick={() => navigate(`/pipeline-designer?partner_id=${bank.partner_id}`)}
                >
                  <GitBranch size={13} /> Edit Pipeline
                </Button>
                {bank.last_run && (
                  <Button
                    type="button"
                    size="sm"
                    variant="secondary"
                    onClick={() => navigate(`/runs/${bank.last_run!.id}`)}
                  >
                    <Play size={13} /> Last Run
                  </Button>
                )}
              </div>
            </div>
          </Card>
        ))}
      </div>
    </div>
  )
}
