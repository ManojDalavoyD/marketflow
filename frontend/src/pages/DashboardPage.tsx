import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { apiRequest } from '../api/client'
import { Button, Card, EmptyState, Input, Select, StatCard, StatusBadge } from '../components/ui'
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
  pipeline_id?: number | null
  pipeline_name?: string | null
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
  const [searchQuery, setSearchQuery] = useState('')
  const [dateFrom, setDateFrom] = useState('')
  const [dateTo, setDateTo] = useState('')
  const [page, setPage] = useState(1)
  const [loading, setLoading] = useState(true)
  const PAGE_SIZE = 9

  function fetchAll() {
    Promise.all([
      apiRequest<RunItem[]>('/api/v1/runs?limit=50'),
      apiRequest<PartnerItem[]>('/api/v1/partners'),
    ])
      .then(([r, p]) => {
        setRuns(r)
        setPartners(p)
      })
      .finally(() => setLoading(false))
  }

  useEffect(() => {
    fetchAll()
  }, [])

  const hasActiveJobs = runs.some((r) => r.status === 'PENDING' || r.status === 'RUNNING')
  useEffect(() => {
    if (!hasActiveJobs) return
    const timer = window.setInterval(fetchAll, 2000)
    return () => window.clearInterval(timer)
  }, [hasActiveJobs])

  const partnerMap = Object.fromEntries(partners.map((p) => [p.id, `${p.name} (${p.code})`]))

  const totalIn = runs.reduce((acc, r) => acc + r.total_in, 0)
  const totalMailable = runs.reduce((acc, r) => acc + r.total_mailable, 0)
  const totalRejected = runs.reduce((acc, r) => acc + r.total_rejected, 0)
  const completedJobs = runs.filter((r) => r.status === 'COMPLETED').length
  const runningJobs = runs.filter((r) => r.status === 'PENDING' || r.status === 'RUNNING').length
  const needsReview = runs.filter((r) => r.status === 'NEEDS_REVIEW').length
  const activeCampaigns = new Set(runs.map((r) => r.campaign_code)).size

  const filteredRuns = runs.filter((r) => {
    if (statusFilter === 'ACTIVE_QUEUE') {
      if (r.status !== 'QUEUED' && r.status !== 'RUNNING') return false
    } else if (statusFilter !== 'ALL' && r.status !== statusFilter) {
      return false
    }
    if (dateFrom && r.received_date < dateFrom) return false
    if (dateTo && r.received_date > dateTo) return false
    if (searchQuery.trim()) {
      const q = searchQuery.toLowerCase()
      const pName = (partnerMap[r.partner_id] || '').toLowerCase()
      const hay = `${r.id} ${r.file_name} ${r.campaign_code} ${r.product_code} ${pName}`.toLowerCase()
      if (!hay.includes(q)) return false
    }
    return true
  })
  const totalPages = Math.max(1, Math.ceil(filteredRuns.length / PAGE_SIZE))
  const safePage = Math.min(page, totalPages)
  const pagedRuns = filteredRuns.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE)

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
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
          <Button variant="secondary" onClick={fetchAll}>
            Refresh
          </Button>
          {isWriteRole(user?.role) && (
            <>
              <Link to="/intake" style={{ textDecoration: 'none' }}>
                <Button variant="secondary">1. File Intake</Button>
              </Link>
              <Link to="/upload" style={{ textDecoration: 'none' }}>
                <Button>2. New Job</Button>
              </Link>
              <Link to="/pipeline-designer" style={{ textDecoration: 'none' }}>
                <Button variant="secondary">3. Pipeline Designer</Button>
              </Link>
            </>
          )}
        </div>
      </div>

      {/* KPI Stat Cards */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))',
          gap: 16,
        }}
      >
        <StatCard
          label="Campaign Jobs"
          value={runs.length}
          subtext={`${runningJobs} running · ${completedJobs} completed · ${activeCampaigns} campaigns`}
        />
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

      {/* Campaign Jobs Grid */}
      <Card
        title="Campaign Jobs"
        action={
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
            <div style={{ width: 190 }}>
              <Input
                label=""
                placeholder="Search job, file, campaign..."
                value={searchQuery}
                onChange={(e) => {
                  setSearchQuery(e.target.value)
                  setPage(1)
                }}
              />
            </div>
            <div style={{ width: 140 }}>
              <Input
                label=""
                type="date"
                title="From received date"
                aria-label="From received date"
                max={dateTo || undefined}
                value={dateFrom}
                onChange={(e) => {
                  const nextFrom = e.target.value
                  setDateFrom(nextFrom)
                  if (dateTo && nextFrom && nextFrom > dateTo) {
                    setDateTo('')
                  }
                  setPage(1)
                }}
              />
            </div>
            <div style={{ width: 140 }}>
              <Input
                label=""
                type="date"
                title="To received date"
                aria-label="To received date"
                min={dateFrom || undefined}
                value={dateTo}
                onChange={(e) => {
                  const nextTo = e.target.value
                  if (dateFrom && nextTo && nextTo < dateFrom) return
                  setDateTo(nextTo)
                  setPage(1)
                }}
              />
            </div>
            <div style={{ width: 180 }}>
              <Select
                label=""
                value={statusFilter}
                onChange={(e) => {
                  setStatusFilter(e.target.value)
                  setPage(1)
                }}
              >
                <option value="ALL">All Statuses</option>
                <option value="ACTIVE_QUEUE">QUEUED &amp; RUNNING</option>
                <option value="QUEUED">QUEUED</option>
                <option value="RUNNING">RUNNING</option>
                <option value="COMPLETED">COMPLETED</option>
                <option value="NEEDS_REVIEW">NEEDS_REVIEW</option>
                <option value="FAILED">FAILED</option>
                <option value="REJECTED_AT_INTAKE">REJECTED_AT_INTAKE</option>
                <option value="REJECTED_BY_REVIEW">REJECTED_BY_REVIEW</option>
              </Select>
            </div>
          </div>
        }
      >
        {loading ? (
          <div style={{ padding: 24, color: 'var(--color-text-secondary)' }}>Loading jobs...</div>
        ) : filteredRuns.length === 0 ? (
          <EmptyState title="No jobs found" description="Create a new job by uploading a partner CSV or Excel file." />
        ) : (
          <>
            <div
              style={{
                display: 'grid',
                gridTemplateColumns: 'repeat(auto-fill, minmax(310px, 1fr))',
                gap: 16,
              }}
            >
            {pagedRuns.map((r) => {
              const errPct = r.total_in > 0 ? ((r.total_rejected / r.total_in) * 100).toFixed(1) : '0.0'
              return (
                <Link
                  key={r.id}
                  to={`/runs/${r.id}`}
                  style={{
                    textDecoration: 'none',
                    color: 'inherit',
                    display: 'flex',
                    flexDirection: 'column',
                    justifyContent: 'space-between',
                    gap: 12,
                    padding: 16,
                    backgroundColor: '#FFFFFF',
                    border: '1px solid var(--color-border)',
                    borderRadius: 10,
                    boxShadow: '0 1px 3px rgba(15, 23, 42, 0.06)',
                    transition: 'box-shadow 200ms ease-in-out, border-color 200ms ease-in-out',
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 8 }}>
                    <div style={{ minWidth: 0 }}>
                      <div style={{ fontSize: 12, fontWeight: 600, color: 'var(--color-primary)' }}>
                        Job #{r.id} · {partnerMap[r.partner_id] || `Partner #${r.partner_id}`}
                      </div>
                      <div
                        style={{
                          fontSize: 14,
                          fontWeight: 600,
                          color: 'var(--color-text)',
                          marginTop: 2,
                          overflow: 'hidden',
                          textOverflow: 'ellipsis',
                          whiteSpace: 'nowrap',
                        }}
                        title={r.file_name}
                      >
                        {r.file_name}
                      </div>
                      <div style={{ fontSize: 12, color: 'var(--color-text-secondary)', marginTop: 2 }}>
                        {r.campaign_code} · Stage: {r.current_step}
                        {(r.pipeline_name || r.pipeline_id) && (
                          <> · Pipeline: <strong>{r.pipeline_name || `#${r.pipeline_id}`}</strong></>
                        )}
                      </div>
                    </div>
                    <StatusBadge status={r.status} />
                  </div>

                  <div
                    style={{
                      display: 'grid',
                      gridTemplateColumns: 'repeat(4, 1fr)',
                      gap: 8,
                      paddingTop: 12,
                      borderTop: '1px solid var(--color-border)',
                    }}
                  >
                    <div>
                      <div style={{ fontSize: 11, color: 'var(--color-text-secondary)' }}>In</div>
                      <div style={{ fontSize: 14, fontWeight: 600 }}>{r.total_in.toLocaleString()}</div>
                    </div>
                    <div>
                      <div style={{ fontSize: 11, color: 'var(--color-text-secondary)' }}>Accepted</div>
                      <div style={{ fontSize: 14, fontWeight: 600, color: 'var(--color-success)' }}>
                        {r.total_mailable.toLocaleString()}
                      </div>
                    </div>
                    <div>
                      <div style={{ fontSize: 11, color: 'var(--color-text-secondary)' }}>Rejected</div>
                      <div style={{ fontSize: 14, fontWeight: 600, color: 'var(--color-danger)' }}>
                        {r.total_rejected.toLocaleString()}
                      </div>
                    </div>
                    <div>
                      <div style={{ fontSize: 11, color: 'var(--color-text-secondary)' }}>Error %</div>
                      <div style={{ fontSize: 14, fontWeight: 600 }}>{errPct}%</div>
                    </div>
                  </div>
                </Link>
              )
            })}
          </div>
          {totalPages > 1 && (
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: 16 }}>
              <span style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>
                Showing {(safePage - 1) * PAGE_SIZE + 1}–{Math.min(safePage * PAGE_SIZE, filteredRuns.length)} of{' '}
                {filteredRuns.length} jobs
              </span>
              <div style={{ display: 'flex', gap: 8 }}>
                <Button variant="secondary" disabled={safePage <= 1} onClick={() => setPage((p) => Math.max(1, p - 1))}>
                  Previous
                </Button>
                <Button
                  variant="secondary"
                  disabled={safePage >= totalPages}
                  onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                >
                  Next
                </Button>
              </div>
            </div>
          )}
          </>
        )}
      </Card>
    </div>
  )
}
