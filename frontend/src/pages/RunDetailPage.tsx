import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { Download } from 'lucide-react'
import { apiRequest, downloadFile } from '../api/client'
import { Button, Card, EmptyState, Modal, StatCard, StatusBadge, useToast } from '../components/ui'
import { explainReasonCode } from '../config/reasonCodes'
import { useAuth } from '../context/AuthContext'

interface StepMetric {
  step_name: string
  step_order: number
  in_count: number
  passed_count: number
  changed_count: number
  rejected_count: number
  tolerance_status: string
  tolerance_detail: string | null
  reason_counts: Record<string, number>
}

interface PipelineNodeSummary {
  widget_key: string
  widget_name?: string
  stage_number?: number
  stage_name?: string
  execution_mode?: string
  enabled?: boolean
  order?: number
}

interface RunDetail {
  id: number
  partner_id: number
  campaign_code: string
  product_code: string
  file_name: string
  received_date: string
  sha256_checksum: string
  status: string
  current_step: string
  intake_rejection_reason: string | null
  review_comment: string | null
  total_in: number
  total_mailable: number
  total_rejected: number
  pipeline_id?: number | null
  pipeline_name?: string | null
  pipeline_nodes?: PipelineNodeSummary[]
  has_seed_decoy_qa?: boolean
  step_metrics: StepMetric[]
}

interface JobRecord {
  id: number
  source_row_id: number
  external_customer_id: string | null
  first_name: string | null
  last_name: string | null
  address_line_1: string | null
  city: string | null
  state: string | null
  zip5: string | null
  zip4: string | null
  dpv_status: string | null
  ncoa_updated: boolean
  final_status: string
  reason_code: string | null
  propensity_score: number | null
  decile: number | null
  key_code: string | null
  step_trail: Array<{
    step: string
    status: string
    detail?: string
    raw_address?: string | null
    raw_city?: string | null
    raw_state?: string | null
    raw_zip?: string | null
    std_address?: string | null
    cass_changed?: boolean
    old_address?: string | null
    new_address?: string | null
    zip5?: string | null
    zip4?: string | null
  }>
}

interface AiPrediction {
  source_row_id: number
  conversion_probability: number
  likely_to_convert: boolean
  conversion_tier: string
  ai_rationale: string
  ml_probability?: number | null
  ml_likely?: boolean | null
  ml_reason?: string | null
}

function describeReason(code: string): string {
  return explainReasonCode(code) || code.replace(/_/g, ' ').toLowerCase()
}

const STAGE_LABELS: Record<string, string> = {
  intake: '1. Intake & Mapping',
  validation: '2. Data Validation',
  postal_cass: '3. CASS & DPV',
  postal_ncoa: '4. NCOA Movers',
  deduplication: '5. Deduplication',
  suppression: '6. Suppression',
  selection: '7. Selection & AI',
}

const WIDGET_TO_STEP_NAME: Record<string, string> = {
  file_upload: 'intake',
  file_standardisation: 'intake',
  ai_anomaly_guardrail: 'intake',
  client_rules: 'validation',
  ai_fuzzy_address_repair: 'postal_cass',
  address_hygiene: 'postal_cass',
  post_hygiene_audit: 'postal_ncoa',
  media_link: 'postal_ncoa',
  universe_assembly: 'postal_ncoa',
  member_match: 'suppression',
  prospect_member_split: 'suppression',
  global_drops: 'suppression',
  state_filter: 'suppression',
  deduplication: 'deduplication',
  client_suppression: 'suppression',
  sd_file_build: 'selection',
  selection: 'selection',
  spoken_key: 'selection',
  fulfilment_qc: 'selection',
  letter_shop_output: 'selection',
}

const SUPPRESSION_WIDGET_REASONS: Record<string, (code: string) => boolean> = {
  member_match: () => false,
  prospect_member_split: (code) => code === 'SUPP_PROSPECT_ONLY' || code === 'SUPP_MEMBER_SPLIT',
  global_drops: (code) => code === 'SUPP_DO_NOT_MAIL' || code === 'SUPP_DECEASED',
  state_filter: (code) => code === 'SUPP_REGULATORY_STATE_EXCLUSION',
  client_suppression: (code) =>
    code !== 'SUPP_DO_NOT_MAIL' &&
    code !== 'SUPP_DECEASED' &&
    code !== 'SUPP_REGULATORY_STATE_EXCLUSION',
}

function isCassStandardized(rec: JobRecord): boolean {
  const intakeStep = (rec.step_trail || []).find((s) => s.step === 'intake')
  const cassStep = (rec.step_trail || []).find((s) => s.step === 'postal_cass')
  const rawAddr = intakeStep?.raw_address || ''
  return (
    Boolean(cassStep?.cass_changed) ||
    (Boolean(rawAddr) &&
      Boolean(rec.address_line_1) &&
      rawAddr.trim().toUpperCase() !== (rec.address_line_1 || '').trim().toUpperCase())
  )
}

export function RunDetailPage() {
  const { id } = useParams()
  const { user } = useAuth()
  const { notify } = useToast()
  const [run, setRun] = useState<RunDetail | null>(null)
  const [records, setRecords] = useState<JobRecord[]>([])
  const [aiMap, setAiMap] = useState<Record<number, AiPrediction>>({})
  const [recordTab, setRecordTab] = useState<'ALL' | 'MAILABLE' | 'REJECTED' | 'TRANSFORMED' | 'AI'>('ALL')
  const [recordPage, setRecordPage] = useState(1)
  const [reviewAction, setReviewAction] = useState<'approve' | 'reject' | null>(null)
  const [comment, setComment] = useState('')

  function loadRun() {
    if (!id) return
    apiRequest<RunDetail>(`/api/v1/runs/${id}`).then(setRun)
    Promise.all([
      apiRequest<JobRecord[]>(`/api/v1/lineage?run_id=${id}&final_status=MAILABLE&limit=200`).catch(() => []),
      apiRequest<JobRecord[]>(`/api/v1/lineage?run_id=${id}&final_status=REJECTED&limit=200`).catch(() => []),
    ]).then(([mailableRows, rejectedRows]) => {
      const merged = new Map<number, JobRecord>()
      for (const r of [...mailableRows, ...rejectedRows]) merged.set(r.id, r)
      setRecords(Array.from(merged.values()).sort((a, b) => a.source_row_id - b.source_row_id))
    })
    apiRequest<{ record_predictions: AiPrediction[] }>(`/api/v1/dbm/reports/${id}?limit=200`)
      .then((rep) => {
        const m: Record<number, AiPrediction> = {}
        for (const p of rep.record_predictions || []) m[p.source_row_id] = p
        setAiMap(m)
      })
      .catch(() => setAiMap({}))
  }

  useEffect(loadRun, [id])
  useEffect(() => {
    setRecordPage(1)
  }, [id, recordTab])

  const isRunning = run?.status === 'QUEUED' || run?.status === 'PENDING' || run?.status === 'RUNNING'
  useEffect(() => {
    if (!isRunning) return
    const timer = window.setInterval(loadRun, 2000)
    const pageSize = 25
  const totalPages = Math.max(1, Math.ceil(visibleRecords.length / pageSize))
  const safePage = Math.min(recordPage, totalPages)
  const pagedRecords = visibleRecords.slice((safePage - 1) * pageSize, safePage * pageSize)

  return () => window.clearInterval(timer)
  }, [isRunning, id])

  async function submitReview() {
    if (!run || !reviewAction) return
    try {
      await apiRequest(`/api/v1/runs/${run.id}/review`, {
        method: 'POST',
        body: JSON.stringify({ action: reviewAction, comment }),
      })
      notify(
        'success',
        reviewAction === 'approve'
          ? 'Override request submitted for second-person maker-checker approval'
          : 'Run rejected back to partner',
      )
      setReviewAction(null)
      setComment('')
      loadRun()
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Review failed')
    }
  }

  async function handleRetryFailedRun() {
    if (!run) return
    try {
      await apiRequest(`/api/v1/runs/${run.id}/retry`, { method: 'POST' })
      notify('success', 'Job retried from latest saved Parquet checkpoint')
      loadRun()
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Retry failed')
    }
  }

  if (!run) return <div style={{ color: 'var(--color-text-secondary)' }}>Loading job details...</div>

  const droppedSoFar =
    run.status === 'NEEDS_REVIEW'
      ? run.step_metrics.reduce((sum, m) => sum + m.rejected_count, 0)
      : run.total_rejected
  const stoppedStep = run.step_metrics.find((m) => m.tolerance_status === 'STOP')

  const zip4EnrichedCount = records.filter((r) => Boolean(r.zip4)).length
  const cassStdCount = records.filter((r) => isCassStandardized(r)).length
  const ncoaMovedCount = records.filter((r) => r.ncoa_updated).length
  const dedupeStep = run.step_metrics.find((m) => m.step_name === 'deduplication')
  const roofsMergedCount =
    dedupeStep?.reason_counts?.DEDUPE_HOUSEHOLD_MERGED ??
    records.filter((r) => r.reason_code === 'DEDUPE_HOUSEHOLD_MERGED').length

  const visibleRecords = records.filter((r) => {
    if (recordTab === 'MAILABLE') return r.final_status === 'MAILABLE'
    if (recordTab === 'REJECTED') return r.final_status !== 'MAILABLE'
    if (recordTab === 'TRANSFORMED') return isCassStandardized(r) || r.ncoa_updated
    return true
  })

  const pageSize = 25
  const totalPages = Math.max(1, Math.ceil(visibleRecords.length / pageSize))
  const safePage = Math.min(recordPage, totalPages)
  const pagedRecords = visibleRecords.slice((safePage - 1) * pageSize, safePage * pageSize)

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 12 }}>
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
            <h1>Job #{run.id} — {run.file_name}</h1>
            <StatusBadge status={run.status} />
          </div>
          <p style={{ fontSize: 12, color: 'var(--color-text-secondary)', marginTop: 4 }}>
            Campaign: {run.campaign_code} · Product: {run.product_code} · Received: {run.received_date}
            {(run.pipeline_name || run.pipeline_id) && (
              <> · Pipeline: <strong>{run.pipeline_name || `#${run.pipeline_id}`}</strong></>
            )}
          </p>
        </div>

        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          {run.status === 'FAILED' && (user?.role === 'Admin' || user?.role === 'Data Operations') && (
            <Button onClick={handleRetryFailedRun}>
              Retry from Checkpoint
            </Button>
          )}
          {run.status === 'NEEDS_REVIEW' && user?.role !== 'Read-only' && (
            <>
              <Button onClick={() => setReviewAction('approve')}>Override Threshold &amp; Continue</Button>
              <Button variant="danger" onClick={() => setReviewAction('reject')}>
                Reject File &amp; Email Partner
              </Button>
            </>
          )}
          {run.step_metrics.length > 0 && (
            <Button
              variant="secondary"
              onClick={() =>
                downloadFile(`/api/v1/runs/${run.id}/download/mid-layer-report`, `job_${run.id}_mid_layer_report.csv`)
              }
            >
              <Download size={15} /> Mid-Layer Report
            </Button>
          )}
          {(run.status === 'COMPLETED' || run.status === 'REJECTED_BY_REVIEW') && (
            <Button
              variant="secondary"
              onClick={() => downloadFile(`/api/v1/runs/${run.id}/download/certificate`, `marketflow_certificate_job_${run.id}.pdf`)}
            >
              <Download size={15} /> Download PDF Certificate
            </Button>
          )}
          {run.has_seed_decoy_qa && (
            <Button
              variant="secondary"
              onClick={() => downloadFile(`/api/v1/runs/${run.id}/download/seed-decoy-qa.pdf`, `seed_decoy_qa_job_${run.id}.pdf`)}
            >
              <Download size={15} /> Seed &amp; Decoy QA PDF
            </Button>
          )}
          {run.status === 'COMPLETED' && (
            <>
              <Button
                variant="secondary"
                onClick={() => downloadFile(`/api/v1/runs/${run.id}/download/mail`, `job_${run.id}_accepted.csv`)}
              >
                <Download size={15} /> Accepted Mail File
              </Button>
              <Button
                variant="secondary"
                onClick={() => downloadFile(`/api/v1/runs/${run.id}/download/rejects`, `job_${run.id}_rejects.csv`)}
              >
                <Download size={15} /> Rejects With Reasons
              </Button>
            </>
          )}
        </div>
      </div>

      {run.intake_rejection_reason && (
        <div
          className="mf-card"
          style={{ borderColor: 'var(--color-danger)', backgroundColor: 'var(--color-danger-bg)', color: 'var(--color-danger)' }}
        >
          <strong>Intake Rejection:</strong> {run.intake_rejection_reason}
        </div>
      )}

      {run.status === 'NEEDS_REVIEW' && (
        <div
          className="mf-card"
          style={{ borderColor: 'var(--color-warning)', backgroundColor: '#FFFBEB', color: '#92400E' }}
        >
          <div style={{ fontWeight: 700, fontSize: 14, marginBottom: 4 }}>
            Pipeline Paused — Tolerance Threshold Breached at {stoppedStep ? (STAGE_LABELS[stoppedStep.step_name] || stoppedStep.step_name) : run.current_step}
          </div>
          <div style={{ fontSize: 13, lineHeight: 1.5 }}>
            {stoppedStep?.tolerance_detail
              ? `Reason: ${stoppedStep.tolerance_detail}. `
              : ''}
            {droppedSoFar} record(s) dropped across completed stages so far. Choose{' '}
            <strong>Request Override Approval</strong> to resume from this stage (requires second-person approval in Approvals), or{' '}
            <strong>Reject to Partner</strong> to return this dirty file to the partner.
          </div>
        </div>
      )}

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: 16 }}>
        <StatCard label="Records In" value={run.total_in.toLocaleString()} />
        <StatCard label="Accepted (Mailable)" value={run.total_mailable.toLocaleString()} accent="success" />
        <StatCard label="Rejected / Dropped" value={droppedSoFar.toLocaleString()} accent="danger" />
        <StatCard label="Stage Reached" value={STAGE_LABELS[run.current_step] || run.current_step} />
      </div>

      {/* Dynamic Pipeline Execution Mapping Cards */}
      <Card
        title={
          run.pipeline_name
            ? `Pipeline Execution Map — ${run.pipeline_name}`
            : 'Pipeline Stage Mapping Cards (Intake → Final Output)'
        }
      >
        {(() => {
          const activeNodes = (run.pipeline_nodes || []).filter((n) => n.enabled !== false)
          const metricsByStep = new Map(run.step_metrics.map((m) => [m.step_name, m]))

          if (activeNodes.length > 0) {
            const pageSize = 25
  const totalPages = Math.max(1, Math.ceil(visibleRecords.length / pageSize))
  const safePage = Math.min(recordPage, totalPages)
  const pagedRecords = visibleRecords.slice((safePage - 1) * pageSize, safePage * pageSize)

  return (
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(230px, 1fr))', gap: 12 }}>
                {activeNodes.map((node, idx) => {
                  const customKey = `custom_${node.widget_key}`
                  const mappedStepName = WIDGET_TO_STEP_NAME[node.widget_key]
                  const m =
                    metricsByStep.get(customKey) ||
                    (mappedStepName ? metricsByStep.get(mappedStepName) : undefined)
                  const allReasons = Object.entries(m?.reason_counts || {})
                  const suppFilter =
                    mappedStepName === 'suppression' && !metricsByStep.has(customKey)
                      ? SUPPRESSION_WIDGET_REASONS[node.widget_key]
                      : undefined
                  const reasons = suppFilter ? allReasons.filter(([k]) => suppFilter(k)) : allReasons
                  const cardDropCount = suppFilter
                    ? reasons.reduce((sum, [, v]) => sum + Number(v || 0), 0)
                    : (m?.rejected_count ?? 0)
                  const cardPassCount = suppFilter
                    ? Math.max(0, (m?.in_count ?? 0) - cardDropCount)
                    : (m?.passed_count ?? 0)
                  const isBeta = node.widget_key.startsWith('ai_') || (node.widget_name || '').includes('[BETA]')
                  const isCustom = node.execution_mode === 'PYTHON' || node.execution_mode === 'SQL'
                  const pageSize = 25
  const totalPages = Math.max(1, Math.ceil(visibleRecords.length / pageSize))
  const safePage = Math.min(recordPage, totalPages)
  const pagedRecords = visibleRecords.slice((safePage - 1) * pageSize, safePage * pageSize)

  return (
                    <div
                      key={`${node.widget_key}-${idx}`}
                      style={{
                        padding: 14,
                        borderRadius: 'var(--radius-md)',
                        border:
                          m?.tolerance_status === 'STOP'
                            ? '1.5px solid var(--color-danger)'
                            : m?.tolerance_status === 'WARNING'
                              ? '1.5px solid var(--color-warning)'
                              : '1px solid var(--color-border)',
                        backgroundColor: 'var(--color-bg)',
                        opacity: m ? 1 : 0.72,
                        display: 'flex',
                        flexDirection: 'column',
                        gap: 8,
                      }}
                    >
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 6 }}>
                        <span style={{ fontSize: 11, fontWeight: 700, color: 'var(--color-text-secondary)' }}>
                          Stage {node.stage_number || 1}{node.stage_name ? ` · ${node.stage_name}` : ''}
                        </span>
                        <div style={{ display: 'flex', alignItems: 'center', gap: 4 }}>
                          {(isBeta || isCustom) && (
                            <span
                              style={{
                                fontSize: 10,
                                fontWeight: 700,
                                padding: '2px 6px',
                                borderRadius: 999,
                                background: isBeta ? '#fef3c7' : '#e0f2fe',
                                color: isBeta ? '#92400e' : '#0369a1',
                              }}
                            >
                              {isBeta ? 'BETA AI' : node.execution_mode}
                            </span>
                          )}
                          {m ? <StatusBadge status={m.tolerance_status} /> : <StatusBadge status="PENDING" />}
                        </div>
                      </div>
                      <div style={{ fontWeight: 700, fontSize: 13, color: 'var(--color-navy)' }}>
                        {node.widget_name || node.widget_key}
                      </div>
                      {m ? (
                        <>
                          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 12 }}>
                            <span>In: <strong>{m.in_count}</strong></span>
                            <span style={{ color: 'var(--color-success)' }}>Pass: <strong>{cardPassCount}</strong></span>
                            <span style={{ color: cardDropCount > 0 ? 'var(--color-danger)' : 'var(--color-text-secondary)' }}>
                              Drop: <strong>{cardDropCount}</strong>
                            </span>
                          </div>
                          {node.widget_key === 'universe_assembly' && (() => {
                            const ncoaMetric = metricsByStep.get('postal_ncoa')
                            const step5Metric = run.step_metrics.find((s) => s.step_order === 5)
                            const added =
                              ncoaMetric && step5Metric
                                ? Math.max(0, step5Metric.in_count - ncoaMetric.passed_count)
                                : 0
                            return added > 0 ? (
                              <div style={{ fontSize: 11, fontWeight: 600, color: 'var(--color-primary)' }}>
                                +{added.toLocaleString()} CRM Cross-Sell Merged (Total: {step5Metric?.in_count.toLocaleString()})
                              </div>
                            ) : null
                          })()}
                          {m.changed_count > 0 && (
                            <div style={{ fontSize: 11, color: 'var(--color-primary)' }}>
                              Standardized / Updated: {m.changed_count}
                            </div>
                          )}
                          {reasons.length > 0 && (
                            <div style={{ fontSize: 11, color: 'var(--color-danger)', borderTop: '1px solid var(--color-border)', paddingTop: 6, display: 'flex', flexDirection: 'column', gap: 2 }}>
                              {reasons.map(([k, v]) => (
                                <div key={k}>
                                  <strong>{k} ({v}):</strong> {describeReason(k)}
                                </div>
                              ))}
                            </div>
                          )}
                        </>
                      ) : (
                        <div style={{ fontSize: 11, color: 'var(--color-text-secondary)' }}>
                          Not reached (job paused/stopped earlier in pipeline)
                        </div>
                      )}
                    </div>
                  )
                })}
              </div>
            )
          }

          const pageSize = 25
  const totalPages = Math.max(1, Math.ceil(visibleRecords.length / pageSize))
  const safePage = Math.min(recordPage, totalPages)
  const pagedRecords = visibleRecords.slice((safePage - 1) * pageSize, safePage * pageSize)

  return (
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))', gap: 12 }}>
              {run.step_metrics.map((m) => {
                const reasons = Object.entries(m.reason_counts || {})
                const pageSize = 25
  const totalPages = Math.max(1, Math.ceil(visibleRecords.length / pageSize))
  const safePage = Math.min(recordPage, totalPages)
  const pagedRecords = visibleRecords.slice((safePage - 1) * pageSize, safePage * pageSize)

  return (
                  <div
                    key={m.step_order}
                    style={{
                      padding: 14,
                      borderRadius: 'var(--radius-md)',
                      border:
                        m.tolerance_status === 'STOP'
                          ? '1.5px solid var(--color-danger)'
                          : m.tolerance_status === 'WARNING'
                            ? '1.5px solid var(--color-warning)'
                            : '1px solid var(--color-border)',
                      backgroundColor: 'var(--color-bg)',
                      display: 'flex',
                      flexDirection: 'column',
                      gap: 8,
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 6 }}>
                      <span style={{ fontWeight: 700, fontSize: 13, color: 'var(--color-navy)' }}>
                        {STAGE_LABELS[m.step_name] || m.step_name}
                      </span>
                      <StatusBadge status={m.tolerance_status} />
                    </div>
                    <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: 12 }}>
                      <span>In: <strong>{m.in_count}</strong></span>
                      <span style={{ color: 'var(--color-success)' }}>Pass: <strong>{m.passed_count}</strong></span>
                      <span style={{ color: m.rejected_count > 0 ? 'var(--color-danger)' : 'var(--color-text-secondary)' }}>
                        Drop: <strong>{m.rejected_count}</strong>
                      </span>
                    </div>
                    {m.changed_count > 0 && (
                      <div style={{ fontSize: 11, color: 'var(--color-primary)' }}>
                        Standardized / Updated: {m.changed_count}
                      </div>
                    )}
                    {reasons.length > 0 && (
                      <div style={{ fontSize: 11, color: 'var(--color-danger)', borderTop: '1px solid var(--color-border)', paddingTop: 6, display: 'flex', flexDirection: 'column', gap: 2 }}>
                        {reasons.map(([k, v]) => (
                          <div key={k}>
                            <strong>{k} ({v}):</strong> {describeReason(k)}
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )
              })}
            </div>
          )
        })()}
      </Card>

      {/* Inside-the-Job Customer Records, Rejections & AI Forecast */}
      <Card
        title={`Inside Job #${run.id} — Customer Records, Rejections & AI Forecast`}
        action={
          <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
            {(['ALL', 'MAILABLE', 'REJECTED', 'TRANSFORMED', 'AI'] as const).map((tab) => (
              <Button
                key={tab}
                size="sm"
                variant={recordTab === tab ? 'primary' : 'secondary'}
                onClick={() => setRecordTab(tab)}
              >
                {tab === 'ALL' && `All (${records.length})`}
                {tab === 'MAILABLE' && `Accepted (${records.filter((r) => r.final_status === 'MAILABLE').length})`}
                {tab === 'REJECTED' && `Rejected (${records.filter((r) => r.final_status !== 'MAILABLE').length})`}
                {tab === 'TRANSFORMED' &&
                  `Standardized / Moved (${records.filter((r) => isCassStandardized(r) || r.ncoa_updated).length})`}
                {tab === 'AI' && 'AI Conversion Forecast'}
              </Button>
            ))}
          </div>
        }
      >
        {records.length > 0 && (
          <div
            style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))',
              gap: 10,
              marginBottom: 14,
              padding: 10,
              borderRadius: 8,
              backgroundColor: 'var(--color-bg)',
              border: '1px solid var(--color-border)',
            }}
          >
            <div style={{ fontSize: 12 }}>
              <div style={{ color: 'var(--color-text-secondary)' }}>ZIP+4 Enriched</div>
              <div style={{ fontSize: 16, fontWeight: 700, color: 'var(--color-primary)' }}>{zip4EnrichedCount}</div>
            </div>
            <div style={{ fontSize: 12 }}>
              <div style={{ color: 'var(--color-text-secondary)' }}>CASS Standardized</div>
              <div style={{ fontSize: 16, fontWeight: 700, color: '#166534' }}>{cassStdCount}</div>
            </div>
            <div style={{ fontSize: 12 }}>
              <div style={{ color: 'var(--color-text-secondary)' }}>NCOA Moved</div>
              <div style={{ fontSize: 16, fontWeight: 700, color: '#1E40AF' }}>{ncoaMovedCount}</div>
            </div>
            <div style={{ fontSize: 12 }}>
              <div style={{ color: 'var(--color-text-secondary)' }}>Roofs Merged</div>
              <div style={{ fontSize: 16, fontWeight: 700 }}>{roofsMergedCount}</div>
            </div>
          </div>
        )}
        {visibleRecords.length === 0 ? (
          <EmptyState
            title="No customer records stored for this view"
            description="Records appear here once the job completes filtering (or switch tabs above)."
          />
        ) : (
          <div className="mf-table-wrap">
            <table className="mf-table">
              <thead>
                <tr>
                  <th>Row</th>
                  <th>Customer</th>
                  <th>Address &amp; Postal</th>
                  <th>Status</th>
                  <th>Why Removed / Outcome</th>
                  {recordTab === 'AI' ? (
                    <>
                      <th>Likely to Convert</th>
                      <th>Prob %</th>
                      <th>US-State ML (Beta)</th>
                      <th>AI Rationale</th>
                    </>
                  ) : (
                    <th>Stage Trail</th>
                  )}
                </tr>
              </thead>
              <tbody>
                {pagedRecords.map((rec) => {
                  const ai = aiMap[rec.source_row_id]
                  const intakeStep = (rec.step_trail || []).find((s) => s.step === 'intake')
                  const cassStep = (rec.step_trail || []).find((s) => s.step === 'postal_cass')
                  const ncoaStep = (rec.step_trail || []).find((s) => s.step === 'postal_ncoa')
                  const rawAddr = intakeStep?.raw_address || ''
                  const rawCsz = [intakeStep?.raw_city, intakeStep?.raw_state, intakeStep?.raw_zip]
                    .filter(Boolean)
                    .join(', ')
                  const cassChanged =
                    Boolean(cassStep?.cass_changed) ||
                    (Boolean(rawAddr) &&
                      Boolean(rec.address_line_1) &&
                      rawAddr.trim().toUpperCase() !== (rec.address_line_1 || '').trim().toUpperCase())
                  const pageSize = 25
  const totalPages = Math.max(1, Math.ceil(visibleRecords.length / pageSize))
  const safePage = Math.min(recordPage, totalPages)
  const pagedRecords = visibleRecords.slice((safePage - 1) * pageSize, safePage * pageSize)

  return (
                    <tr key={rec.id}>
                      <td>
                        <div style={{ fontWeight: 700 }}>Row #{rec.source_row_id}</div>
                        <div style={{ fontSize: 11, color: 'var(--color-text-secondary)' }}>
                          CSV Line {rec.source_row_id + 1}
                        </div>
                      </td>
                      <td>
                        <div style={{ fontWeight: 600 }}>
                          {[rec.first_name, rec.last_name].filter(Boolean).join(' ') || '—'}
                        </div>
                        <div style={{ fontSize: 11, color: 'var(--color-text-secondary)' }}>
                          ID: {rec.external_customer_id || '—'}
                        </div>
                      </td>
                      <td style={{ fontSize: 12 }}>
                        {rawAddr && (cassChanged || rec.dpv_status === 'confirmed' || rec.ncoa_updated) && (
                          <div style={{ fontSize: 11, color: 'var(--color-text-secondary)', marginBottom: 2 }}>
                            Raw: {rawAddr}
                            {rawCsz ? ` (${rawCsz})` : ''}
                          </div>
                        )}
                        <div style={{ fontWeight: 500 }}>{rec.address_line_1 || '—'}</div>
                        <div style={{ color: 'var(--color-text-secondary)' }}>
                          {[rec.city, rec.state, rec.zip5 ? `${rec.zip5}${rec.zip4 ? `-${rec.zip4}` : ''}` : '']
                            .filter(Boolean)
                            .join(', ')}
                        </div>
                        <div style={{ display: 'flex', gap: 4, flexWrap: 'wrap', marginTop: 4 }}>
                          {rec.dpv_status === 'confirmed' && (
                            <span
                              style={{
                                fontSize: 10,
                                fontWeight: 600,
                                padding: '1px 6px',
                                borderRadius: 999,
                                backgroundColor: '#DCFCE7',
                                color: '#166534',
                              }}
                            >
                              {cassChanged ? 'CASS Standardized' : 'CASS Confirmed'}
                            </span>
                          )}
                          {rec.ncoa_updated && (
                            <span
                              title={
                                ncoaStep?.old_address
                                  ? `Moved from ${ncoaStep.old_address} to ${ncoaStep.new_address || rec.address_line_1}`
                                  : undefined
                              }
                              style={{
                                fontSize: 10,
                                fontWeight: 600,
                                padding: '1px 6px',
                                borderRadius: 999,
                                backgroundColor: '#DBEAFE',
                                color: '#1E40AF',
                              }}
                            >
                              NCOA Moved
                            </span>
                          )}
                        </div>
                      </td>
                      <td><StatusBadge status={rec.final_status} /></td>
                      <td style={{ fontSize: 12 }}>
                        {rec.reason_code ? (
                          <div>
                            <div style={{ color: 'var(--color-danger)', fontWeight: 600 }}>{rec.reason_code}</div>
                            <div style={{ fontSize: 11, color: 'var(--color-text-secondary)' }}>
                              {describeReason(rec.reason_code)}
                            </div>
                          </div>
                        ) : (
                          <span style={{ color: 'var(--color-success)' }}>Passed all stages</span>
                        )}
                      </td>
                      {recordTab === 'AI' ? (
                        <>
                          <td>
                            {ai ? (
                              <span style={{ fontWeight: 700, color: ai.likely_to_convert ? 'var(--color-success)' : 'var(--color-text-secondary)' }}>
                                {ai.likely_to_convert ? 'YES' : 'NO'} ({ai.conversion_tier})
                              </span>
                            ) : '—'}
                          </td>
                          <td>{ai ? `${(ai.conversion_probability * 100).toFixed(1)}%` : '—'}</td>
                          <td title={ai?.ml_reason || undefined}>
                            {ai && ai.ml_probability != null ? (
                              <span
                                style={{
                                  fontWeight: 600,
                                  fontSize: 12,
                                  color: ai.ml_likely ? 'var(--color-success)' : 'var(--color-text-secondary)',
                                }}
                              >
                                {(ai.ml_probability * 100).toFixed(1)}% ({ai.ml_likely ? 'Likely' : 'Unlikely'})
                              </span>
                            ) : '—'}
                          </td>
                          <td style={{ fontSize: 12, maxWidth: 260 }}>{ai?.ai_rationale || '—'}</td>
                        </>
                      ) : (
                        <td style={{ fontSize: 11, maxWidth: 280 }}>
                          {(rec.step_trail || []).map((s) => `${s.step}:${s.status}`).join(' → ') || '—'}
                        </td>
                      )}
                    </tr>
                  )
                })}
              </tbody>
            </table>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: 12, paddingTop: 10, borderTop: '1px solid var(--color-border)', fontSize: 13 }}>
              <span style={{ color: 'var(--color-text-secondary)' }}>
                Showing {visibleRecords.length === 0 ? 0 : (safePage - 1) * pageSize + 1}–{Math.min(safePage * pageSize, visibleRecords.length)} of {visibleRecords.length} records (Page {safePage} of {totalPages})
              </span>
              <div style={{ display: 'flex', gap: 8 }}>
                <Button size="sm" variant="secondary" disabled={safePage <= 1} onClick={() => setRecordPage((p) => Math.max(1, p - 1))}>
                  Prev
                </Button>
                <Button size="sm" variant="secondary" disabled={safePage >= totalPages} onClick={() => setRecordPage((p) => Math.min(totalPages, p + 1))}>
                  Next
                </Button>
              </div>
            </div>
          </div>
        )}
      </Card>

      <Modal
        open={reviewAction !== null}
        title={
          reviewAction === 'approve'
            ? 'Override Tolerance Threshold & Continue'
            : 'Reject File & Email Partner'
        }
        onClose={() => setReviewAction(null)}
      >
        <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
          <div style={{ fontSize: 13, color: 'var(--color-text-secondary)', lineHeight: 1.5 }}>
            {reviewAction === 'approve'
              ? `Overriding ${stoppedStep?.tolerance_detail || 'the breached threshold'} will submit this job for second-person approval in Approvals to resume from ${stoppedStep ? (STAGE_LABELS[stoppedStep.step_name] || stoppedStep.step_name) : run.current_step}.`
              : `Rejecting will halt Job #${run.id} (${droppedSoFar} dropped records so far) and send a detailed rejection email with stage counts and your reason to the partner's contact email.`}
          </div>
          <div className="mf-field">
            <label className="mf-label">Detailed Reason / Comment *</label>
            <textarea
              className="mf-textarea"
              placeholder={
                reviewAction === 'approve'
                  ? 'Explain why this threshold breach is acceptable to override and continue...'
                  : 'Explain the exact data quality issue so the partner can fix and re-send...'
              }
              value={comment}
              onChange={(e) => setComment(e.target.value)}
            />
          </div>
          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8 }}>
            <Button variant="secondary" onClick={() => setReviewAction(null)}>
              Cancel
            </Button>
            <Button
              variant={reviewAction === 'reject' ? 'danger' : 'primary'}
              onClick={submitReview}
              disabled={comment.trim().length < 2}
            >
              Confirm
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  )
}
