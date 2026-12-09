import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { Download } from 'lucide-react'
import { apiRequest, downloadFile } from '../api/client'
import { Button, Card, Modal, StatCard, StatusBadge, useToast } from '../components/ui'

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
  step_metrics: StepMetric[]
}

export function RunDetailPage() {
  const { id } = useParams()
  const { notify } = useToast()
  const [run, setRun] = useState<RunDetail | null>(null)
  const [reviewAction, setReviewAction] = useState<'approve' | 'reject' | null>(null)
  const [comment, setComment] = useState('')

  function loadRun() {
    if (!id) return
    apiRequest<RunDetail>(`/api/v1/runs/${id}`).then(setRun)
  }

  useEffect(loadRun, [id])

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

  if (!run) return <div style={{ color: 'var(--color-text-secondary)' }}>Loading run waterfall...</div>

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 12 }}>
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
            <h1>Run #{run.id} — {run.file_name}</h1>
            <StatusBadge status={run.status} />
          </div>
          <p style={{ fontSize: 12, color: 'var(--color-text-secondary)', marginTop: 4 }}>
            Campaign: {run.campaign_code} · Product: {run.product_code} · SHA-256: {run.sha256_checksum.slice(0, 16)}...
          </p>
        </div>

        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          {run.status === 'NEEDS_REVIEW' && (
            <>
              <Button onClick={() => setReviewAction('approve')}>Request Override Approval</Button>
              <Button variant="danger" onClick={() => setReviewAction('reject')}>
                Reject to Partner
              </Button>
            </>
          )}
          {run.status === 'COMPLETED' && (
            <>
              <Button
                variant="secondary"
                onClick={() => downloadFile(`/api/v1/runs/${run.id}/download/mail`, `run_${run.id}_mail.csv`)}
              >
                <Download size={15} /> Final Mail File
              </Button>
              <Button
                variant="secondary"
                onClick={() => downloadFile(`/api/v1/runs/${run.id}/download/rejects`, `run_${run.id}_rejects.csv`)}
              >
                <Download size={15} /> Rejects File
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

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: 16 }}>
        <StatCard label="Records In" value={run.total_in.toLocaleString()} />
        <StatCard label="Final Mailable" value={run.total_mailable.toLocaleString()} accent="success" />
        <StatCard label="Total Dropped" value={run.total_rejected.toLocaleString()} accent="danger" />
        <StatCard label="Current Step" value={run.current_step} />
      </div>

      <Card title="Step-by-Step Waterfall & Tolerance Report">
        <div className="mf-table-wrap">
          <table className="mf-table">
            <thead>
              <tr>
                <th>#</th>
                <th>Step</th>
                <th>In</th>
                <th>Passed</th>
                <th>Changed</th>
                <th>Rejected</th>
                <th>Tolerance</th>
                <th>Reason Codes</th>
              </tr>
            </thead>
            <tbody>
              {run.step_metrics.map((m) => (
                <tr key={m.step_order}>
                  <td>{m.step_order}</td>
                  <td style={{ fontWeight: 600 }}>{m.step_name}</td>
                  <td>{m.in_count.toLocaleString()}</td>
                  <td>{m.passed_count.toLocaleString()}</td>
                  <td>{m.changed_count.toLocaleString()}</td>
                  <td style={{ color: m.rejected_count > 0 ? 'var(--color-danger)' : undefined }}>
                    {m.rejected_count.toLocaleString()}
                  </td>
                  <td>
                    <StatusBadge status={m.tolerance_status} />
                    {m.tolerance_detail && (
                      <div style={{ fontSize: 11, color: 'var(--color-text-secondary)', marginTop: 4 }}>
                        {m.tolerance_detail}
                      </div>
                    )}
                  </td>
                  <td style={{ fontSize: 12 }}>
                    {Object.entries(m.reason_counts).length === 0
                      ? '—'
                      : Object.entries(m.reason_counts)
                          .map(([k, v]) => `${k}: ${v}`)
                          .join(', ')}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      <Modal
        open={reviewAction !== null}
        title={reviewAction === 'approve' ? 'Request Tolerance Override Approval' : 'Reject Run to Partner'}
        onClose={() => setReviewAction(null)}
      >
        <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
          <div className="mf-field">
            <label className="mf-label">Review Comment *</label>
            <textarea
              className="mf-textarea"
              placeholder="Explain why this run should proceed or be returned to partner..."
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
