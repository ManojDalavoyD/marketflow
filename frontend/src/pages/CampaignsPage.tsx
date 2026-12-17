import { useEffect, useState, type FormEvent } from 'react'
import { apiRequest, getStoredToken } from '../api/client'
import { Button, Card, EmptyState, Input, Select, StatCard, StatusBadge, useToast } from '../components/ui'
import { isWriteRole } from '../config/rbac'
import { useAuth } from '../context/AuthContext'

const US_STATES = [
  'AL', 'AK', 'AZ', 'AR', 'CA', 'CO', 'CT', 'DE', 'DC', 'FL', 'GA', 'HI', 'ID', 'IL', 'IN', 'IA',
  'KS', 'KY', 'LA', 'ME', 'MD', 'MA', 'MI', 'MN', 'MS', 'MO', 'MT', 'NE', 'NV', 'NH', 'NJ', 'NM',
  'NY', 'NC', 'ND', 'OH', 'OK', 'OR', 'PA', 'RI', 'SC', 'SD', 'TN', 'TX', 'UT', 'VT', 'VA', 'WA',
  'WV', 'WI', 'WY',
]

interface CampaignItem {
  id: number
  campaign_code: string
  name: string
  partner_id: number | null
  product_code: string
  offer_code: string | null
  spoken_key: string | null
  start_date: string | null
  end_date: string | null
  target_mail_volume: number | null
  budget_usd: number | null
  cost_per_piece_usd: number
  control_holdout_pct: number
  allowed_states: string[]
  status: string
  run_count: number
  mailed_count: number
  remaining_volume: number | null
  estimated_spend_usd: number
}

export function CampaignsPage() {
  const { user } = useAuth()
  const { notify } = useToast()
  const [campaigns, setCampaigns] = useState<CampaignItem[]>([])
  const [partners, setPartners] = useState<Array<{ id: number; code: string; name: string }>>([])

  const [campaignCode, setCampaignCode] = useState('CAMP2027_SPRING')
  const [name, setName] = useState('Spring Term Life Pool')
  const [partnerId, setPartnerId] = useState('')
  const [productCode, setProductCode] = useState('TERM_LIFE')
  const [startDate, setStartDate] = useState(() => new Date().toLocaleDateString('en-CA'))
  const [endDate, setEndDate] = useState(() => {
    const d = new Date()
    d.setDate(d.getDate() + 180)
    return d.toLocaleDateString('en-CA')
  })
  const [targetVolume, setTargetVolume] = useState('25000')
  const [budgetUsd, setBudgetUsd] = useState('16250')
  const [holdoutPct, setHoldoutPct] = useState('5')
  const [allowedStates, setAllowedStates] = useState<string[]>([])
  const [statesOpen, setStatesOpen] = useState(false)
  const [showAllStatuses, setShowAllStatuses] = useState(false)
  const [hoveredPopup, setHoveredPopup] = useState<{ campaign: CampaignItem; top: number; left: number } | null>(null)

  const partnerMap = Object.fromEntries(partners.map((p) => [p.id, `${p.name} (${p.code})`]))

  function load() {
    apiRequest<CampaignItem[]>('/api/v1/campaigns').then(setCampaigns).catch(() => setCampaigns([]))
    apiRequest<Array<{ id: number; code: string; name: string }>>('/api/v1/partners')
      .then(setPartners)
      .catch(() => setPartners([]))
  }

  useEffect(load, [])

  async function handleCreate(e: FormEvent) {
    e.preventDefault()
    if (startDate && endDate && endDate < startDate) {
      notify('error', 'End Date cannot be earlier than Start Date')
      return
    }
    try {
      await apiRequest('/api/v1/campaigns', {
        method: 'POST',
        body: JSON.stringify({
          campaign_code: campaignCode,
          name,
          partner_id: partnerId ? Number(partnerId) : null,
          product_code: productCode,
          start_date: startDate || null,
          end_date: endDate || null,
          target_mail_volume: targetVolume ? Number(targetVolume) : null,
          budget_usd: budgetUsd ? Number(budgetUsd) : null,
          control_holdout_pct: Number(holdoutPct) || 0,
          allowed_states: allowedStates,
        }),
      })
      notify('success', `Campaign ${campaignCode.toUpperCase()} created`)
      load()
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Failed to create campaign')
    }
  }

  async function toggleStatus(c: CampaignItem) {
    const next = c.status === 'ACTIVE' ? 'PAUSED' : 'ACTIVE'
    try {
      await apiRequest(`/api/v1/campaigns/${c.id}/status`, {
        method: 'PATCH',
        body: JSON.stringify({ status: next }),
      })
      notify('success', `Campaign ${c.campaign_code} set to ${next}`)
      load()
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Status update failed')
    }
  }

  async function deleteCampaign(c: CampaignItem) {
    if (!window.confirm(`Delete campaign "${c.campaign_code}" (${c.name})?`)) return
    try {
      await apiRequest(`/api/v1/campaigns/${c.id}`, { method: 'DELETE' })
      notify('success', `Campaign ${c.campaign_code} deleted`)
      load()
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Failed to delete campaign')
    }
  }

  async function downloadPool(c: CampaignItem) {
    const token = getStoredToken()
    const res = await fetch(`/api/v1/campaigns/${c.id}/export`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    })
    if (!res.ok) {
      notify('error', 'Failed to export campaign mail pool')
      return
    }
    const blob = await res.blob()
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `${c.campaign_code}_mail_pool.csv`
    a.click()
    URL.revokeObjectURL(url)
  }

  const totalPooled = campaigns.reduce((s, c) => s + c.mailed_count, 0)
  const totalSpend = campaigns.reduce((s, c) => s + c.estimated_spend_usd, 0)
  const activeCount = campaigns.filter((c) => c.status === 'ACTIVE').length
  const visibleCampaigns = showAllStatuses ? campaigns : campaigns.filter((c) => c.status === 'ACTIVE')

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>
      <div>
        <h1>Campaigns &amp; Mailed Record Pools</h1>
        <p style={{ color: 'var(--color-text-secondary)', fontSize: 13, marginTop: 4 }}>
          Pool mailable records across multiple job waves, enforce cumulative volume caps &amp; state allow-lists, and export combined mail files
        </p>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))', gap: 16 }}>
        <StatCard label="Managed Campaigns" value={campaigns.length} subtext={`${activeCount} active`} />
        <StatCard label="Total Pooled Mailable" value={totalPooled.toLocaleString()} accent="success" subtext="Cross-wave deduped records" />
        <StatCard label="Estimated Mail Spend" value={`$${totalSpend.toLocaleString()}`} subtext="At $0.65 / mailpiece" />
      </div>

      {isWriteRole(user?.role) && (
        <Card title="Create Managed Campaign">
          <form onSubmit={handleCreate} style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 12 }}>
            <Input label="Campaign Code" value={campaignCode} onChange={(e) => setCampaignCode(e.target.value)} required />
            <Input label="Campaign Name" value={name} onChange={(e) => setName(e.target.value)} required />
            <Input label="Product Code" value={productCode} onChange={(e) => setProductCode(e.target.value)} required />
            <Select label="Partner Scope" value={partnerId} onChange={(e) => setPartnerId(e.target.value)}>
              <option value="">All Partners</option>
              {partners.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} ({p.code})
                </option>
              ))}
            </Select>
            <Input
              label="Start Date"
              type="date"
              value={startDate}
              onChange={(e) => {
                const nextStart = e.target.value
                setStartDate(nextStart)
                if (nextStart && endDate && endDate < nextStart) {
                  setEndDate(nextStart)
                }
              }}
            />
            <Input
              label="End Date"
              type="date"
              min={startDate || undefined}
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
            />
            <Input label="Target Mail Volume Cap" type="number" value={targetVolume} onChange={(e) => setTargetVolume(e.target.value)} />
            <Input label="Budget (USD)" type="number" value={budgetUsd} onChange={(e) => setBudgetUsd(e.target.value)} />
            <Input label="Control Holdout %" type="number" value={holdoutPct} onChange={(e) => setHoldoutPct(e.target.value)} />

            <div className="mf-field" style={{ gridColumn: '1 / -1' }}>
              <label className="mf-label">
                Allowed Licensed States ({allowedStates.length === 0 ? 'All US States except Regulatory Exclusions' : `${allowedStates.length} selected`})
              </label>
              <button
                type="button"
                className="mf-select"
                style={{ textAlign: 'left', cursor: 'pointer' }}
                onClick={() => setStatesOpen((o) => !o)}
              >
                {allowedStates.length === 0 ? 'All US States (click to restrict to specific licensed states)' : allowedStates.join(', ')}
              </button>
              {statesOpen && (
                <div style={{ marginTop: 6, padding: 10, border: '1px solid var(--color-border)', borderRadius: 8, backgroundColor: '#fff' }}>
                  <div style={{ display: 'flex', gap: 8, marginBottom: 8 }}>
                    <Button type="button" variant="secondary" onClick={() => setAllowedStates([])}>Reset to All States</Button>
                  </div>
                  <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(72px, 1fr))', gap: 6, maxHeight: 150, overflowY: 'auto' }}>
                    {US_STATES.map((st) => {
                      const checked = allowedStates.includes(st)
                      return (
                        <label key={st} style={{ fontSize: 12, display: 'flex', alignItems: 'center', gap: 4, cursor: 'pointer' }}>
                          <input
                            type="checkbox"
                            checked={checked}
                            onChange={() =>
                              setAllowedStates((prev) => (checked ? prev.filter((x) => x !== st) : [...prev, st]))
                            }
                          />
                          {st}
                        </label>
                      )
                    })}
                  </div>
                </div>
              )}
            </div>

            <div style={{ gridColumn: '1 / -1' }}>
              <Button type="submit">Create Campaign</Button>
            </div>
          </form>
        </Card>
      )}

      <Card
        title={showAllStatuses ? 'Campaign Mail Pools (All Statuses)' : 'Active Campaign Mail Pools'}
        action={
          <Button variant="secondary" onClick={() => setShowAllStatuses((v) => !v)}>
            {showAllStatuses ? 'Show Active Only' : `Show All (${campaigns.length})`}
          </Button>
        }
      >
        {visibleCampaigns.length === 0 ? (
          <EmptyState title="No active campaigns" description="Create an active campaign above or toggle Show All to view paused campaigns." />
        ) : (
          <div className="mf-table-wrap">
            <table className="mf-table">
              <thead>
                <tr>
                  <th>Campaign</th>
                  <th>Product</th>
                  <th>Waves</th>
                  <th>Pooled / Target Cap</th>
                  <th>Allowed States</th>
                  <th>Spend</th>
                  <th>Status</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {visibleCampaigns.map((c) => (
                  <tr key={c.id}>
                    <td>
                      <div
                        style={{ fontWeight: 600, color: 'var(--color-primary)', cursor: 'default', display: 'inline-block' }}
                        onMouseEnter={(e) => {
                          const rect = e.currentTarget.getBoundingClientRect()
                          setHoveredPopup({ campaign: c, top: rect.bottom + 6, left: rect.left })
                        }}
                        onMouseLeave={() => setHoveredPopup((prev) => (prev?.campaign.id === c.id ? null : prev))}
                      >
                        {c.campaign_code}
                      </div>
                      <div style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>{c.name}</div>
                      {(c.offer_code || c.spoken_key) && (
                        <div style={{ fontSize: 11, fontFamily: 'monospace', color: '#0F766E', marginTop: 2 }}>
                          {c.offer_code ? `Offer: ${c.offer_code}` : ''}
                          {c.offer_code && c.spoken_key ? ' · ' : ''}
                          {c.spoken_key ? `Spoken: ${c.spoken_key}` : ''}
                        </div>
                      )}
                    </td>
                    <td>{c.product_code}</td>
                    <td>{c.run_count} jobs</td>
                    <td>
                      <strong>{c.mailed_count.toLocaleString()}</strong>
                      {c.target_mail_volume ? ` / ${c.target_mail_volume.toLocaleString()}` : ' (No cap)'}
                    </td>
                    <td style={{ fontSize: 12 }}>
                      {c.allowed_states.length === 0 ? 'All (excl. blocked)' : c.allowed_states.join(', ')}
                    </td>
                    <td>${c.estimated_spend_usd.toLocaleString()}</td>
                    <td><StatusBadge status={c.status} /></td>
                    <td>
                      <div style={{ display: 'flex', gap: 6 }}>
                        <Button variant="secondary" onClick={() => downloadPool(c)}>
                          Export Pool CSV
                        </Button>
                        {isWriteRole(user?.role) && (
                          <>
                            <Button variant="secondary" onClick={() => toggleStatus(c)}>
                              {c.status === 'ACTIVE' ? 'Pause' : 'Activate'}
                            </Button>
                            <Button variant="danger" onClick={() => deleteCampaign(c)}>
                              Delete
                            </Button>
                          </>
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
      {hoveredPopup && (
        <div
          style={{
            position: 'fixed',
            top: hoveredPopup.top,
            left: hoveredPopup.left,
            zIndex: 50,
            width: 280,
            padding: 12,
            backgroundColor: '#FFFFFF',
            border: '1px solid var(--color-border)',
            borderRadius: 10,
            boxShadow: '0 8px 24px rgba(15, 23, 42, 0.14)',
            fontSize: 12,
            lineHeight: 1.5,
            pointerEvents: 'none',
          }}
        >
          <div style={{ fontWeight: 600, color: 'var(--color-navy)', marginBottom: 4 }}>
            {hoveredPopup.campaign.campaign_code} · {hoveredPopup.campaign.status}
          </div>
          <div>
            <strong>Partner:</strong>{' '}
            {hoveredPopup.campaign.partner_id
              ? partnerMap[hoveredPopup.campaign.partner_id] || `Partner #${hoveredPopup.campaign.partner_id}`
              : 'All Partners (Multi-Partner)'}
          </div>
          <div>
            <strong>Product:</strong> {hoveredPopup.campaign.product_code} · <strong>Holdout:</strong>{' '}
            {hoveredPopup.campaign.control_holdout_pct}%
          </div>
          <div>
            <strong>Remaining Cap:</strong>{' '}
            {hoveredPopup.campaign.remaining_volume !== null
              ? hoveredPopup.campaign.remaining_volume.toLocaleString()
              : 'Unlimited'}
          </div>
        </div>
      )}
    </div>
  )
}
