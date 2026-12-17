import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { apiRequest, downloadFile } from '../api/client'
import { Button, Card, EmptyState, Input, Select, StatCard, StatusBadge, useToast } from '../components/ui'
import { canVerifyDbmReport } from '../config/rbac'
import { explainReasonCode } from '../config/reasonCodes'
import { useAuth } from '../context/AuthContext'

interface StageBreakdown {
  step_name: string
  step_order: number
  in_count: number
  passed_count: number
  rejected_count: number
  tolerance_status: string
  tolerance_detail: string | null
  reason_counts: Record<string, number>
}

interface AiSummary {
  model_version?: string
  evaluated_mailable_count?: number
  likely_converters?: number
  unlikely_converters?: number
  predicted_conversion_rate_pct?: number
  high_tier_count?: number
  medium_tier_count?: number
  low_tier_count?: number
}

interface DbmReportSummary {
  id: number
  run_id: number
  partner_id: number
  partner_code: string
  campaign_code: string
  job_status: string
  recipient_email: string
  total_in: number
  total_mailable: number
  total_rejected: number
  stage_breakdown: StageBreakdown[]
  ai_conversion_summary: AiSummary
  email_dispatched: boolean
  verification_status: 'PENDING_VERIFICATION' | 'VERIFIED' | 'FLAGGED'
  verified_by_email: string | null
  verification_notes: string | null
  created_at: string
}

interface RecordPrediction {
  source_row_id: number
  external_customer_id: string | null
  first_name: string | null
  last_name: string | null
  city: string | null
  state: string | null
  zip5: string | null
  final_status: string
  reject_reason_code: string | null
  reject_reason_explanation?: string | null
  propensity_score: number | null
  decile: number | null
  conversion_probability: number
  likely_to_convert: boolean
  conversion_tier: string
  ai_rationale: string
  ml_probability?: number | null
  ml_likely?: boolean | null
  ml_reason?: string | null
}

interface ExperimentalMlSummary {
  available?: boolean
  model_name?: string
  threshold_pct?: number
  evaluated_count?: number
  likely_count?: number
  status_note?: string
  state_breakdown?: Array<{
    state: string
    count: number
    likely_count: number
    avg_prob_pct: number
  }>
}

interface DbmReportDetail extends DbmReportSummary {
  record_predictions: RecordPrediction[]
  experimental_ml_summary?: ExperimentalMlSummary
}

interface StateExclusionItem {
  id: number
  product_code: string
  excluded_state: string
  reason: string
  is_active: boolean
}

const US_STATE_CODES = [
  'AL','AK','AZ','AR','CA','CO','CT','DE','DC','FL','GA','HI','ID','IL','IN','IA','KS','KY','LA','ME',
  'MD','MA','MI','MN','MS','MO','MT','NE','NV','NH','NJ','NM','NY','NC','ND','OH','OK','OR','PA','RI',
  'SC','SD','TN','TX','UT','VT','VA','WA','WV','WI','WY',
]

export function DbmReportsPage() {
  const navigate = useNavigate()
  const { user } = useAuth()
  const { notify } = useToast()
  const [reports, setReports] = useState<DbmReportSummary[]>([])
  const [selected, setSelected] = useState<DbmReportDetail | null>(null)
  const [exclusions, setExclusions] = useState<StateExclusionItem[]>([])
  const [aiFilter, setAiFilter] = useState<'ALL' | 'LIKELY' | 'UNLIKELY' | 'EXCLUDED'>('ALL')
  const [reportSearch, setReportSearch] = useState('')
  const [verificationFilter, setVerificationFilter] = useState('ALL')
  const [reportsPage, setReportsPage] = useState(1)
  const [aiPage, setAiPage] = useState(1)
  const [mlPage, setMlPage] = useState(1)
  const [notes, setNotes] = useState('')
  const [loading, setLoading] = useState(true)
  const detailRef = useRef<HTMLDivElement | null>(null)

  function loadReports() {
    setLoading(true)
    apiRequest<DbmReportSummary[]>('/api/v1/dbm/reports')
      .then((data) => {
        setReports(data)
        if (data.length > 0 && !selected) {
          openDetail(data[0].run_id, false)
        }
      })
      .finally(() => setLoading(false))
    apiRequest<StateExclusionItem[]>('/api/v1/suppression/exclusions')
      .then((ex) => setExclusions(ex.filter((item) => item.is_active)))
      .catch(() => setExclusions([]))
  }

  function openDetail(runId: number, scroll = true) {
    apiRequest<DbmReportDetail>(`/api/v1/dbm/reports/${runId}`)
      .then((d) => {
        setSelected(d)
        setAiPage(1)
        setMlPage(1)
        setNotes(d.verification_notes || '')
        if (scroll) {
          setTimeout(() => detailRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 50)
        }
      })
      .catch((err) => notify('error', err instanceof Error ? err.message : 'Failed to load DBM report'))
  }

  useEffect(loadReports, [])

  async function verifyReport(status: 'VERIFIED' | 'FLAGGED') {
    if (!selected) return
    try {
      await apiRequest(`/api/v1/dbm/reports/${selected.run_id}/verify`, {
        method: 'POST',
        body: JSON.stringify({ status, notes: notes || null }),
      })
      notify('success', `DBM Report for Run #${selected.run_id} marked ${status}`)
      loadReports()
      openDetail(selected.run_id)
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Verification failed')
    }
  }

  const pendingCount = reports.filter((r) => r.verification_status === 'PENDING_VERIFICATION').length
  const verifiedCount = reports.filter((r) => r.verification_status === 'VERIFIED').length
  const filteredReports = reports.filter((r) => {
    if (verificationFilter !== 'ALL' && r.verification_status !== verificationFilter) return false
    if (reportSearch.trim()) {
      const q = reportSearch.trim().toLowerCase()
      const hay = `${r.run_id} ${r.partner_code} ${r.campaign_code} ${r.job_status}`.toLowerCase()
      if (!hay.includes(q)) return false
    }
    return true
  })
  const avgConv =
    reports.length > 0
      ? (
          reports.reduce((acc, r) => acc + (r.ai_conversion_summary?.predicted_conversion_rate_pct || 0), 0) /
          reports.length
        ).toFixed(1)
      : '0.0'

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>
      <div>
        <h1>DBM Team Job Reports &amp; AI Conversion Engine</h1>
        <p style={{ color: 'var(--color-text-secondary)', fontSize: 13, marginTop: 4 }}>
          Dedicated DBM team reporting portal for stage-by-stage filtering audits, AI conversion propensity forecasts &amp; report verification
        </p>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: 16 }}>
        <StatCard label="Total DBM Reports" value={reports.length} />
        <StatCard label="Pending Verification" value={pendingCount} accent={pendingCount > 0 ? 'warning' : 'primary'} />
        <StatCard label="Verified Reports" value={verifiedCount} accent="success" />
        <StatCard label="Avg AI Conversion Rate" value={`${avgConv}%`} accent="primary" />
      </div>

      <Card
        title="Job Reports Sent to DBM Team"
        action={
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
            <Input
              label=""
              placeholder="Search run #, partner, campaign..."
              value={reportSearch}
              onChange={(e) => { setReportSearch(e.target.value); setReportsPage(1) }}
              style={{ minWidth: 220 }}
            />
            <Select
              label=""
              value={verificationFilter}
              onChange={(e) => { setVerificationFilter(e.target.value); setReportsPage(1) }}
            >
              <option value="ALL">All Verification</option>
              <option value="PENDING_VERIFICATION">PENDING_VERIFICATION</option>
              <option value="VERIFIED">VERIFIED</option>
              <option value="FLAGGED">FLAGGED</option>
            </Select>
          </div>
        }
      >
        {loading ? (
          <div>Loading DBM reports...</div>
        ) : filteredReports.length === 0 ? (
          <EmptyState
            title="No matching DBM reports"
            description="Adjust your search/verification filter or run a campaign job to generate a report."
          />
        ) : (
          <div className="mf-table-wrap">
            <table className="mf-table">
              <thead>
                <tr>
                  <th>Run</th>
                  <th>Partner / Campaign</th>
                  <th>Job Status</th>
                  <th>Accepted / Rejected</th>
                  <th>AI Likely Converters</th>
                  <th>Recipient</th>
                  <th>Verification</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {filteredReports.slice((reportsPage - 1) * 10, reportsPage * 10).map((r) => (
                  <tr key={r.id}>
                    <td style={{ fontWeight: 600 }}>#{r.run_id}</td>
                    <td>
                      <div style={{ fontWeight: 600 }}>{r.partner_code}</div>
                      <div style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>{r.campaign_code}</div>
                    </td>
                    <td><StatusBadge status={r.job_status} /></td>
                    <td>
                      <span style={{ color: 'var(--color-success)', fontWeight: 600 }}>
                        {r.total_mailable.toLocaleString()}
                      </span>{' '}
                      /{' '}
                      <span style={{ color: 'var(--color-danger)', fontWeight: 600 }}>
                        {r.total_rejected.toLocaleString()}
                      </span>
                    </td>
                    <td>
                      {r.ai_conversion_summary?.likely_converters ?? 0} /{' '}
                      {r.ai_conversion_summary?.evaluated_mailable_count ?? 0} (
                      {r.ai_conversion_summary?.predicted_conversion_rate_pct ?? 0}%)
                    </td>
                    <td style={{ fontSize: 12 }}>
                      {r.recipient_email}
                      <div style={{ color: r.email_dispatched ? 'var(--color-success)' : 'var(--color-text-secondary)' }}>
                        {r.email_dispatched ? 'Email sent' : 'Logged in portal'}
                      </div>
                    </td>
                    <td><StatusBadge status={r.verification_status} /></td>
                    <td>
                      <Button size="sm" variant="secondary" onClick={() => openDetail(r.run_id)}>
                        Inspect
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            {filteredReports.length > 10 && (
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: 12, paddingTop: 10, borderTop: '1px solid var(--color-border)', fontSize: 13 }}>
                <span style={{ color: 'var(--color-text-secondary)' }}>
                  Showing {(reportsPage - 1) * 10 + 1}–{Math.min(reportsPage * 10, filteredReports.length)} of {filteredReports.length} reports (Page {reportsPage} of {Math.ceil(filteredReports.length / 10)})
                </span>
                <div style={{ display: 'flex', gap: 8 }}>
                  <Button size="sm" variant="secondary" disabled={reportsPage <= 1} onClick={() => setReportsPage((p) => Math.max(1, p - 1))}>
                    Prev
                  </Button>
                  <Button size="sm" variant="secondary" disabled={reportsPage >= Math.ceil(filteredReports.length / 10)} onClick={() => setReportsPage((p) => p + 1)}>
                    Next
                  </Button>
                </div>
              </div>
            )}
          </div>
        )}
      </Card>

      {selected && (
        <div ref={detailRef} style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>
          <Card
            title={`Run #${selected.run_id} — Stage-by-Stage Filtering & Rejection Reasons`}
            action={
              <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
                <Button size="sm" variant="secondary" onClick={() => navigate(`/runs/${selected.run_id}`)}>
                  Open Job Run
                </Button>
                {selected.job_status === 'COMPLETED' && (
                  <Button size="sm" variant="secondary" onClick={() => downloadFile(`/api/v1/runs/${selected.run_id}/download/mail`, `job_${selected.run_id}_accepted.csv`)}>
                    Accepted CSV
                  </Button>
                )}
                <Button size="sm" variant="secondary" onClick={() => downloadFile(`/api/v1/runs/${selected.run_id}/download/certificate`, `marketflow_certificate_job_${selected.run_id}.pdf`)}>
                  Compliance PDF
                </Button>
                <StatusBadge status={selected.verification_status} />
              </div>
            }
          >
            {(() => {
              const accPct = selected.total_in > 0 ? ((selected.total_mailable / selected.total_in) * 100).toFixed(1) : '0.0'
              const rejPct = selected.total_in > 0 ? ((selected.total_rejected / selected.total_in) * 100).toFixed(1) : '0.0'
              const estCost = (selected.total_mailable * 0.65).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })
              const reasonTotals: Record<string, number> = {}
              for (const st of selected.stage_breakdown) {
                for (const [k, v] of Object.entries(st.reason_counts || {})) {
                  reasonTotals[k] = (reasonTotals[k] || 0) + v
                }
              }
              const topReason = Object.entries(reasonTotals).sort((a, b) => b[1] - a[1])[0]
              return (
                <div style={{ display: 'flex', gap: 16, flexWrap: 'wrap', padding: '10px 14px', marginBottom: 14, borderRadius: 'var(--radius-md)', backgroundColor: 'var(--color-bg)', border: '1px solid var(--color-border)', fontSize: 13 }}>
                  <span><strong>Acceptance:</strong> <span style={{ color: 'var(--color-success)', fontWeight: 700 }}>{accPct}%</span> ({selected.total_mailable.toLocaleString()} / {selected.total_in.toLocaleString()})</span>
                  <span><strong>Rejection:</strong> <span style={{ color: 'var(--color-danger)', fontWeight: 700 }}>{rejPct}%</span> ({selected.total_rejected.toLocaleString()})</span>
                  <span><strong>Est. Mail Spend:</strong> ${estCost}</span>
                  <span><strong>Top Drop Reason:</strong> {topReason ? `${topReason[0]} (${topReason[1].toLocaleString()})` : 'None'}</span>
                </div>
              )
            })()}
            <div className="mf-table-wrap">
              <table className="mf-table">
                <thead>
                  <tr>
                    <th>Stage</th>
                    <th>In</th>
                    <th>Passed</th>
                    <th>Rejected</th>
                    <th>Tolerance</th>
                    <th>Rejection Reason Codes</th>
                  </tr>
                </thead>
                <tbody>
                  {selected.stage_breakdown.map((st) => {
                    const reasons = Object.entries(st.reason_counts || {})
                    return (
                      <tr key={st.step_order}>
                        <td style={{ fontWeight: 600 }}>{st.step_name}</td>
                        <td>{st.in_count.toLocaleString()}</td>
                        <td>{st.passed_count.toLocaleString()}</td>
                        <td>{st.rejected_count.toLocaleString()}</td>
                        <td><StatusBadge status={st.tolerance_status} /></td>
                        <td style={{ fontSize: 12 }}>
                          {reasons.length > 0
                            ? reasons.map(([k, v]) => `${k}: ${v}`).join(' | ')
                            : 'None'}
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>

            {canVerifyDbmReport(user?.role) && (
              <div
                style={{
                  marginTop: 16,
                  paddingTop: 16,
                  borderTop: '1px solid var(--color-border)',
                  display: 'flex',
                  alignItems: 'center',
                  gap: 12,
                  flexWrap: 'wrap',
                }}
              >
                <input
                  className="mf-input"
                  style={{ flex: 1, minWidth: 240 }}
                  placeholder="Verification notes (optional)..."
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                />
                <Button onClick={() => verifyReport('VERIFIED')}>Verify Report</Button>
                <Button variant="danger" onClick={() => verifyReport('FLAGGED')}>Flag Discrepancy</Button>
              </div>
            )}
          </Card>

          <Card
            title={`AI Conversion Propensity Engine — Likely vs. Unlikely (Run #${selected.run_id})`}
            action={
              <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                {(['ALL', 'LIKELY', 'UNLIKELY', 'EXCLUDED'] as const).map((tab) => (
                  <Button
                    key={tab}
                    size="sm"
                    variant={aiFilter === tab ? 'primary' : 'secondary'}
                    onClick={() => { setAiFilter(tab); setAiPage(1) }}
                  >
                    {tab === 'ALL' && `All (${selected.record_predictions.length})`}
                    {tab === 'LIKELY' &&
                      `Likely (${selected.record_predictions.filter((r) => r.likely_to_convert).length})`}
                    {tab === 'UNLIKELY' &&
                      `Unlikely (${selected.record_predictions.filter((r) => !r.likely_to_convert && r.conversion_tier !== 'EXCLUDED').length})`}
                    {tab === 'EXCLUDED' &&
                      `Excluded (${selected.record_predictions.filter((r) => r.conversion_tier === 'EXCLUDED').length})`}
                  </Button>
                ))}
              </div>
            }
          >
            <div
              style={{
                display: 'flex',
                gap: 16,
                flexWrap: 'wrap',
                padding: '10px 14px',
                marginBottom: 14,
                borderRadius: 'var(--radius-md)',
                backgroundColor: 'var(--color-bg)',
                border: '1px solid var(--color-border)',
                fontSize: 13,
              }}
            >
              <span>
                <strong>Likely Converters:</strong>{' '}
                <span style={{ color: 'var(--color-success)', fontWeight: 700 }}>
                  {selected.ai_conversion_summary?.likely_converters ?? 0}
                </span>
              </span>
              <span>
                <strong>Unlikely (Mailable):</strong>{' '}
                <span style={{ color: 'var(--color-warning)', fontWeight: 700 }}>
                  {selected.ai_conversion_summary?.unlikely_converters ?? 0}
                </span>
              </span>
              <span>
                <strong>Predicted Rate:</strong>{' '}
                {selected.ai_conversion_summary?.predicted_conversion_rate_pct ?? 0}%
              </span>
              <span style={{ color: 'var(--color-text-secondary)' }}>
                Tiers: HIGH={selected.ai_conversion_summary?.high_tier_count ?? 0} · MEDIUM=
                {selected.ai_conversion_summary?.medium_tier_count ?? 0} · LOW=
                {selected.ai_conversion_summary?.low_tier_count ?? 0}
              </span>
            </div>
            <div className="mf-table-wrap">
              <table className="mf-table">
                <thead>
                  <tr>
                    <th>Row</th>
                    <th>Customer</th>
                    <th>Location</th>
                    <th>Filter Status</th>
                    <th>Likely to Convert</th>
                    <th>Prob %</th>
                    <th>Tier</th>
                    <th>AI Rationale</th>
                  </tr>
                </thead>
                <tbody>
                  {(() => {
                    const filteredAi = selected.record_predictions.filter((rec) => {
                      if (aiFilter === 'LIKELY') return rec.likely_to_convert
                      if (aiFilter === 'UNLIKELY') return !rec.likely_to_convert && rec.conversion_tier !== 'EXCLUDED'
                      if (aiFilter === 'EXCLUDED') return rec.conversion_tier === 'EXCLUDED'
                      return true
                    })
                    return filteredAi.slice((aiPage - 1) * 25, aiPage * 25)
                  })().map((rec) => (
                    <tr key={rec.source_row_id}>
                      <td>#{rec.source_row_id}</td>
                      <td>{`${rec.first_name || ''} ${rec.last_name || ''}`.trim() || rec.external_customer_id || '—'}</td>
                      <td style={{ fontSize: 12 }}>
                        {[rec.city, rec.state, rec.zip5].filter(Boolean).join(', ') || '—'}
                      </td>
                      <td>
                        <StatusBadge status={rec.final_status} />
                        {rec.reject_reason_code && (
                          <div style={{ fontSize: 11, color: 'var(--color-danger)', marginTop: 2 }}>
                            <strong>{rec.reject_reason_code}</strong>
                            <div style={{ color: 'var(--color-text-secondary)' }}>
                              {rec.reject_reason_explanation || explainReasonCode(rec.reject_reason_code)}
                            </div>
                          </div>
                        )}
                      </td>
                      <td>
                        <span
                          style={{
                            fontWeight: 700,
                            color: rec.likely_to_convert ? 'var(--color-success)' : 'var(--color-text-secondary)',
                          }}
                        >
                          {rec.likely_to_convert ? 'YES (Likely)' : 'NO (Unlikely)'}
                        </span>
                      </td>
                      <td>{(rec.conversion_probability * 100).toFixed(1)}%</td>
                      <td><StatusBadge status={rec.conversion_tier} /></td>
                      <td style={{ fontSize: 12, maxWidth: 280 }}>{rec.ai_rationale}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {(() => {
                const filteredAiCount = selected.record_predictions.filter((rec) => {
                  if (aiFilter === 'LIKELY') return rec.likely_to_convert
                  if (aiFilter === 'UNLIKELY') return !rec.likely_to_convert && rec.conversion_tier !== 'EXCLUDED'
                  if (aiFilter === 'EXCLUDED') return rec.conversion_tier === 'EXCLUDED'
                  return true
                }).length
                const aiTotalPages = Math.max(1, Math.ceil(filteredAiCount / 25))
                return (
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: 12, paddingTop: 10, borderTop: '1px solid var(--color-border)', fontSize: 13 }}>
                    <span style={{ color: 'var(--color-text-secondary)' }}>
                      Showing {filteredAiCount === 0 ? 0 : (aiPage - 1) * 25 + 1}–{Math.min(aiPage * 25, filteredAiCount)} of {filteredAiCount} predictions (Page {aiPage} of {aiTotalPages})
                    </span>
                    <div style={{ display: 'flex', gap: 8 }}>
                      <Button size="sm" variant="secondary" disabled={aiPage <= 1} onClick={() => setAiPage((p) => Math.max(1, p - 1))}>
                        Prev
                      </Button>
                      <Button size="sm" variant="secondary" disabled={aiPage >= aiTotalPages} onClick={() => setAiPage((p) => Math.min(aiTotalPages, p + 1))}>
                        Next
                      </Button>
                    </div>
                  </div>
                )
              })()}
            </div>
          </Card>

          <Card
            title="Experimental US-State ML Engine (Beta — Separate Model)"
            action={<StatusBadge status={selected.experimental_ml_summary?.available ? 'ACTIVE' : 'PENDING'} />}
          >
            <div
              style={{
                padding: '10px 14px',
                marginBottom: 16,
                borderRadius: 'var(--radius-md)',
                backgroundColor: 'var(--color-info-bg)',
                border: '1px solid var(--color-border)',
                fontSize: 12,
                color: 'var(--color-navy)',
              }}
            >
              <strong>Transparency Notice:</strong>{' '}
              {selected.experimental_ml_summary?.status_note ||
                'Separate trained HistGradientBoosting model running on MarketFlow Age & US State; not yet calibrated on LBG historical conversion outcomes.'}
            </div>

            {selected.experimental_ml_summary?.state_breakdown &&
              selected.experimental_ml_summary.state_breakdown.length > 0 && (
                <div style={{ marginBottom: 16 }}>
                  <div style={{ fontSize: 12, fontWeight: 600, color: 'var(--color-text-secondary)', marginBottom: 8 }}>
                    US State-by-State ML Forecast (Threshold &ge; {selected.experimental_ml_summary.threshold_pct ?? 25}%)
                  </div>
                  <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
                    {selected.experimental_ml_summary.state_breakdown.map((st) => (
                      <div
                        key={st.state}
                        style={{
                          padding: '8px 12px',
                          borderRadius: 'var(--radius-sm)',
                          border: '1px solid var(--color-border)',
                          backgroundColor: 'var(--color-bg)',
                          fontSize: 12,
                        }}
                      >
                        <strong>{st.state}</strong>: {st.avg_prob_pct}% avg ({st.likely_count}/{st.count} likely)
                      </div>
                    ))}
                  </div>
                </div>
              )}

            {/* 50-State + DC Compliance & ML Propensity Heatmap */}
            <div style={{ marginBottom: 16 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 8, marginBottom: 8 }}>
                <div style={{ fontSize: 12, fontWeight: 600, color: 'var(--color-text-secondary)' }}>
                  US State Compliance &amp; ML Propensity Heatmap (50 States + DC)
                </div>
                <div style={{ display: 'flex', gap: 12, fontSize: 11, color: 'var(--color-text-secondary)' }}>
                  <span><strong style={{ color: '#166534' }}>●</strong> High Propensity (&ge;{selected.experimental_ml_summary?.threshold_pct ?? 25}%)</span>
                  <span><strong style={{ color: '#92400E' }}>●</strong> Low Propensity</span>
                  <span><strong style={{ color: '#991B1B' }}>●</strong> Regulatory Excluded</span>
                  <span><strong style={{ color: '#64748B' }}>●</strong> Not in Batch</span>
                </div>
              </div>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(56px, 1fr))', gap: 6 }}>
                {US_STATE_CODES.map((stCode) => {
                  const mlItem = selected.experimental_ml_summary?.state_breakdown?.find((x) => x.state === stCode)
                  const exclItems = exclusions.filter((e) => e.excluded_state.toUpperCase() === stCode)
                  const threshold = selected.experimental_ml_summary?.threshold_pct ?? 25
                  let bg = '#F8FAFC'
                  let fg = '#64748B'
                  let border = '#E2E8F0'
                  if (exclItems.length > 0) {
                    bg = '#FEE2E2'
                    fg = '#991B1B'
                    border = '#FCA5A5'
                  } else if (mlItem) {
                    if (mlItem.avg_prob_pct >= threshold) {
                      bg = '#DCFCE7'
                      fg = '#166534'
                      border = '#86EFAC'
                    } else {
                      bg = '#FEF3C7'
                      fg = '#92400E'
                      border = '#FCD34D'
                    }
                  }
                  const tooltipParts = [
                    `${stCode}`,
                    mlItem ? `ML Avg: ${mlItem.avg_prob_pct}% (${mlItem.likely_count}/${mlItem.count} likely)` : 'No mailable records in batch',
                    exclItems.length > 0 ? `Excluded: ${exclItems.map((e) => `${e.product_code} — ${e.reason}`).join('; ')}` : '',
                  ].filter(Boolean)
                  return (
                    <div
                      key={stCode}
                      title={tooltipParts.join(' · ')}
                      style={{
                        padding: '6px 4px',
                        borderRadius: 6,
                        border: `1px solid ${border}`,
                        backgroundColor: bg,
                        color: fg,
                        textAlign: 'center',
                        fontSize: 11,
                        fontWeight: 700,
                        cursor: 'default',
                      }}
                    >
                      <div>{stCode}</div>
                      <div style={{ fontSize: 10, fontWeight: 500 }}>
                        {exclItems.length > 0 ? 'EXCL' : mlItem ? `${mlItem.avg_prob_pct}%` : '—'}
                      </div>
                    </div>
                  )
                })}
              </div>
            </div>

            <div className="mf-table-wrap">
              <table className="mf-table">
                <thead>
                  <tr>
                    <th>Row</th>
                    <th>Customer</th>
                    <th>US State</th>
                    <th>ML Prob %</th>
                    <th>ML Prediction</th>
                    <th>Model Reason &amp; Caveat</th>
                  </tr>
                </thead>
                <tbody>
                  {selected.record_predictions.slice((mlPage - 1) * 25, mlPage * 25).map((rec) => (
                    <tr key={`ml-${rec.source_row_id}`}>
                      <td>#{rec.source_row_id}</td>
                      <td>{`${rec.first_name || ''} ${rec.last_name || ''}`.trim() || rec.external_customer_id || '—'}</td>
                      <td style={{ fontWeight: 600 }}>{rec.state || '—'}</td>
                      <td>{rec.ml_probability != null ? `${(rec.ml_probability * 100).toFixed(1)}%` : '—'}</td>
                      <td>
                        <span
                          style={{
                            fontWeight: 700,
                            color: rec.ml_likely ? 'var(--color-success)' : 'var(--color-text-secondary)',
                          }}
                        >
                          {rec.ml_likely ? 'YES (Likely)' : 'NO (Unlikely)'}
                        </span>
                      </td>
                      <td style={{ fontSize: 12, maxWidth: 340 }}>{rec.ml_reason || '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {(() => {
                const mlCount = selected.record_predictions.length
                const mlTotalPages = Math.max(1, Math.ceil(mlCount / 25))
                return (
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: 12, paddingTop: 10, borderTop: '1px solid var(--color-border)', fontSize: 13 }}>
                    <span style={{ color: 'var(--color-text-secondary)' }}>
                      Showing {mlCount === 0 ? 0 : (mlPage - 1) * 25 + 1}–{Math.min(mlPage * 25, mlCount)} of {mlCount} predictions (Page {mlPage} of {mlTotalPages})
                    </span>
                    <div style={{ display: 'flex', gap: 8 }}>
                      <Button size="sm" variant="secondary" disabled={mlPage <= 1} onClick={() => setMlPage((p) => Math.max(1, p - 1))}>
                        Prev
                      </Button>
                      <Button size="sm" variant="secondary" disabled={mlPage >= mlTotalPages} onClick={() => setMlPage((p) => Math.min(mlTotalPages, p + 1))}>
                        Next
                      </Button>
                    </div>
                  </div>
                )
              })()}
            </div>
          </Card>
        </div>
      )}
    </div>
  )
}
