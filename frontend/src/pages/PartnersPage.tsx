import { useEffect, useState, type FormEvent } from 'react'
import { apiRequest } from '../api/client'
import { Button, Card, EmptyState, Input, StatusBadge, useToast } from '../components/ui'
import { useAuth } from '../context/AuthContext'

interface PartnerRow {
  id: number
  code: string
  name: string
  contact_email: string | null
  s3_landing_prefix: string
  delivery_schedule_cron: string | null
  is_active: boolean
}

export function PartnersPage() {
  const { user } = useAuth()
  const { notify } = useToast()
  const [partners, setPartners] = useState<PartnerRow[]>([])
  const [code, setCode] = useState('BANK_NEW')
  const [name, setName] = useState('New Partner Credit Union')
  const [email, setEmail] = useState('dalavoymanoj610@gmail.com')
  const [cronExpr, setCronExpr] = useState('0 6 * * 1')

  function load() {
    apiRequest<PartnerRow[]>('/api/v1/partners').then(setPartners)
  }

  useEffect(load, [])

  async function onboardPartner(e: FormEvent) {
    e.preventDefault()
    try {
      await apiRequest('/api/v1/partners', {
        method: 'POST',
        body: JSON.stringify({
          code: code.toUpperCase(),
          name,
          contact_email: email,
          delivery_schedule_cron: cronExpr,
        }),
      })
      notify('success', 'Partner onboarded')
      load()
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Onboarding failed')
    }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>
      <div>
        <h1>Partners, Landing Zones & Run Calendar</h1>
        <p style={{ color: 'var(--color-text-secondary)', fontSize: 13, marginTop: 4 }}>
          Onboard partner banks, inspect S3/SFTP landing prefixes, and manage weekly delivery schedules
        </p>
      </div>

      {user?.role === 'Admin' && (
        <Card title="Onboard New Partner (Admin)">
          <form
            onSubmit={onboardPartner}
            style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: 16, alignItems: 'end' }}
          >
            <Input label="Partner Code" value={code} onChange={(e) => setCode(e.target.value)} required />
            <Input label="Partner Name" value={name} onChange={(e) => setName(e.target.value)} required />
            <Input
            label="Partner Contact Email *"
            type="email"
            placeholder="partner-ops@bank.com"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
          />
            <Input label="Delivery Cron" value={cronExpr} onChange={(e) => setCronExpr(e.target.value)} />
            <Button type="submit">Onboard Partner</Button>
          </form>
        </Card>
      )}

      <Card title="Active Partners">
        {partners.length === 0 ? (
          <EmptyState title="No partners" description="Onboard your first partner bank above." />
        ) : (
          <div className="mf-table-wrap">
            <table className="mf-table">
              <thead>
                <tr><th>ID</th><th>Code</th><th>Name</th><th>S3 Landing Prefix</th><th>Schedule</th><th>Status</th></tr>
              </thead>
              <tbody>
                {partners.map((p) => (
                  <tr key={p.id}>
                    <td>#{p.id}</td>
                    <td style={{ fontWeight: 600 }}>{p.code}</td>
                    <td>{p.name}</td>
                    <td style={{ fontFamily: 'monospace', fontSize: 12 }}>{p.s3_landing_prefix}</td>
                    <td>{p.delivery_schedule_cron || 'Manual / Event'}</td>
                    <td><StatusBadge status={p.is_active ? 'ACTIVE' : 'ARCHIVED'} /></td>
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
