import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { apiRequest } from '../api/client'
import { Button, Card, EmptyState, Select, StatCard, StatusBadge } from '../components/ui'
import { isWriteRole } from '../config/rbac'
import { useAuth } from '../context/AuthContext'

export interface RunItem {
  id: number
  partner_id: number
  campaign_code: string
  product_code: string
  file_name: string
  received_date: string
  status: string
  current_step: string
  total_in: number
  total_mailable: number
  total_rejected: number
  created_at: string
}

export interface PartnerItem {
  id: number
  code: string
  name: string
}

export function DashboardPage() {
  const { user } = useAuth()
  const [runs, setRuns] = useState<RunItem[]>([])
  const [partners, setPartners] = useState<PartnerItem[]>([])
  const [statusFilter, setStatusFilter] = useState('ALL')
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    Promise.all([
      apiRequest<RunItem[]>('/api/v1/runs'),
      apiRequest<PartnerItem[]>('/api/v1/partners'),
    ])
      .then(([r, p]) => {
        setRuns(r)
        setPartners(p)
      })
      .finally(() => setLoading(false))
  }, [])

  const partnerMap = Object.fromEntries(partners.map((p) => [p.id, `${p.name} (${p.code})`]))

  const totalIn = runs.reduce((acc, r) => acc + r.total_in, 0)
  const totalMailable = runs.reduce((acc, r) => acc + r.total_mailable, 0)
  const totalRejected = runs.reduce((acc, r) => acc + r.total_rejected, 0)
  const completedJobs = runs.filter((r) => r.status === 'COMPLETED').length
  const needsReview = runs.filter((r) => r.status === 'NEEDS_REVIEW').length
  const activeCampaigns = new Set(runs.map((r) => r.campaign_code)).size

  const filteredRuns =
    statusFilter === 'ALL' ? runs : runs.filter((r) => r.status === statusFilter)

  // Compute partner error rate trend summary
  const partnerTrends = partners.map((p) => {
    const pRuns = runs.filter((r) => r.partner_id === p.id)
    const pIn = pRuns.reduce((s, r) => s + r.total_in, 0)
    const pRej = pRuns.reduce((s, r) => s + r.total_rejected, 0)
    const errPct = pIn > 0 ? (pRej / pIn) * 100 : 0
    return { partner: p, runCount: pRuns.length, errPct }
  })

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: 12 }}>
        <div>
          <h1>Campaign Runs & Data Quality Overview</h1>
          <p style={{ color: 'var(--color-text-secondary)', fontSize: 13, marginTop: 4 }}>
            Monitor partner file intake, tolerance breaches, and mail-ready volumes
          </p>
        </div>
        {isWriteRole(user?.role) && (
          <Link to="/upload" style={{ textDecoration: 'none' }}>
            <Button>Upload Partner File</Button>
          </Link>
        )}
      </div>

      {/* KPI Stat Cards */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))',
          gap: 16,
        }}
      >
        <StatCard label="Total Jobs (CSVs)" value={runs.length} subtext={`${completedJobs} completed · ${activeCampaigns} campaigns`} />
        <StatCard label="Accepted (Mailable)" value={totalMailable.toLocaleString()} accent="success" subtext={`Out of ${totalIn.toLocaleString()} records in`} />
        <StatCard label="Rejected / Filtered" value={totalRejected.toLocaleString()} accent="danger" subtext="Tagged with stage & reason" />
        <StatCard label="Paused (Needs Review)" value={needsReview} accent={needsReview > 0 ? 'warning' : 'primary'} subtext="Threshold stop breaches" />
      </div>

      {/* Partner Error-Rate Trends (MF-34) */}
      <Card title="Partner Error-Rate Trends">
        {partnerTrends.length === 0 ? (
          <EmptyState title="No partner metrics yet" description="Onboard a partner and run a file to see error-rate trends." />
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            {partnerTrends.map(({ partner, runCount, errPct }) => (
              <div key={partner.id} style={{ display: 'grid', gridTemplateColumns: '220px 1fr 90px', alignItems: 'center', gap: 16 }}>
                <div>
                  <div style={{ fontWeight: 600, fontSize: 13 }}>{partner.name}</div>
                  <div style={{ fontSize: 11, color: 'var(--color-text-secondary)' }}>{runCount} runs</div>
                </div>
                <div style={{ height: 10, backgroundColor: '#e2e8f0', borderRadius: 6, overflow: 'hidden' }}>
                  <div
                    style={{
                      width: `${Math.min(errPct, 100)}%`,
                      height: '100%',
                      backgroundColor:
                        errPct >= 8 ? 'var(--color-danger)' : errPct >= 5 ? 'var(--color-warning)' : 'var(--color-primary)',
                      transition: 'width 250ms ease-in-out',
                    }}
                  />
                </div>
                <div style={{ textAlign: 'right', fontWeight: 600, fontSize: 13 }}>
                  {errPct.toFixed(1)}%
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>

      {/* Jobs Table (1 CSV = 1 Job) */}
      <Card
        title="Campaign Filtering Jobs (1 CSV = 1 Job)"
        action={
          <div style={{ width: 200 }}>
            <Select label="" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
              <option value="ALL">All Statuses</option>
              <option value="COMPLETED">COMPLETED</option>
              <option value="NEEDS_REVIEW">NEEDS_REVIEW</option>
              <option value="REJECTED_AT_INTAKE">REJECTED_AT_INTAKE</option>
              <option value="REJECTED_BY_REVIEW">REJECTED_BY_REVIEW</option>
            </Select>
          </div>
        }
      >
        {loading ? (
          <div style={{ padding: 24, color: 'var(--color-text-secondary)' }}>Loading jobs...</div>
        ) : filteredRuns.length === 0 ? (
          <EmptyState title="No jobs found" description="Upload a partner CSV/Excel file to start a new filtering job." />
        ) : (
          <div className="mf-table-wrap">
            <table className="mf-table">
              <thead>
                <tr>
                  <th>Job #</th>
                  <th>CSV File</th>
                  <th>Partner</th>
                  <th>Campaign</th>
                  <th>Stage</th>
                  <th>Status</th>
                  <th>In</th>
                  <th>Accepted</th>
                  <th>Rejected</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {filteredRuns.map((r) => (
                  <tr key={r.id}>
                    <td style={{ fontWeight: 600 }}>Job #{r.id}</td>
                    <td style={{ fontWeight: 500 }}>{r.file_name}</td>
                    <td>{partnerMap[r.partner_id] || `Partner #${r.partner_id}`}</td>
                    <td>{r.campaign_code}</td>
                    <td style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>{r.current_step}</td>
                    <td><StatusBadge status={r.status} /></td>
                    <td>{r.total_in.toLocaleString()}</td>
                    <td style={{ color: 'var(--color-success)', fontWeight: 600 }}>{r.total_mailable.toLocaleString()}</td>
                    <td style={{ color: 'var(--color-danger)', fontWeight: 600 }}>{r.total_rejected.toLocaleString()}</td>
                    <td>
                      <Link to={`/runs/${r.id}`} style={{ color: 'var(--color-primary)', fontWeight: 600, textDecoration: 'none' }}>
                        Open Job →
                      </Link>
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
