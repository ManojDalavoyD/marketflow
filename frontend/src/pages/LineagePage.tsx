import { useEffect, useState, type FormEvent } from 'react'
import { apiRequest } from '../api/client'
import { Button, Card, EmptyState, Input, StatusBadge } from '../components/ui'
import { explainReasonCode } from '../config/reasonCodes'

interface LineageItem {
  id: number
  run_id: number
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
  reason_explanation?: string | null
  propensity_score: number | null
  decile: number | null
  key_code: string | null
  step_trail: Array<Record<string, unknown>>
}

export function LineagePage() {
  const [runId, setRunId] = useState('')
  const [customerId, setCustomerId] = useState('')
  const [rows, setRows] = useState<LineageItem[]>([])
  const [selected, setSelected] = useState<LineageItem | null>(null)

  function fetchLineage() {
    const params = new URLSearchParams()
    if (runId) params.set('run_id', runId)
    if (customerId) params.set('external_customer_id', customerId)
    apiRequest<LineageItem[]>(`/api/v1/lineage?${params.toString()}`).then(setRows)
  }

  useEffect(fetchLineage, [])

  function handleSearch(e: FormEvent) {
    e.preventDefault()
    fetchLineage()
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>
      <div>
        <h1>Record-Level Lineage Explorer</h1>
        <p style={{ color: 'var(--color-text-secondary)', fontSize: 13, marginTop: 4 }}>
          Inspect any record&apos;s journey from raw intake through CASS, NCOA, Dedupe, Suppression & Selection (PII masked by role)
        </p>
      </div>

      <Card>
        <form onSubmit={handleSearch} style={{ display: 'flex', gap: 16, alignItems: 'flex-end', flexWrap: 'wrap' }}>
          <div style={{ width: 160 }}>
            <Input label="Run ID" placeholder="e.g. 1" value={runId} onChange={(e) => setRunId(e.target.value)} />
          </div>
          <div style={{ width: 220 }}>
            <Input
              label="External Customer ID"
              placeholder="e.g. C1"
              value={customerId}
              onChange={(e) => setCustomerId(e.target.value)}
            />
          </div>
          <Button type="submit">Search Lineage</Button>
        </form>
      </Card>

      <Card title="Records">
        {rows.length === 0 ? (
          <EmptyState title="No lineage records found" description="Run a file or adjust your search filters." />
        ) : (
          <div className="mf-table-wrap">
            <table className="mf-table">
              <thead>
                <tr>
                  <th>Run</th>
                  <th>Row</th>
                  <th>Customer ID</th>
                  <th>Name</th>
                  <th>Address</th>
                  <th>DPV</th>
                  <th>NCOA</th>
                  <th>Status</th>
                  <th>Reason / Key Code</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((r) => (
                  <tr
                    key={r.id}
                    onClick={() => setSelected(r)}
                    style={{ cursor: 'pointer', backgroundColor: selected?.id === r.id ? '#eff6ff' : undefined }}
                  >
                    <td>#{r.run_id}</td>
                    <td>{r.source_row_id}</td>
                    <td>{r.external_customer_id || '—'}</td>
                    <td>{r.first_name} {r.last_name}</td>
                    <td>{r.address_line_1}, {r.city} {r.state} {r.zip5}{r.zip4 ? `-${r.zip4}` : ''}</td>
                    <td>{r.dpv_status ? <StatusBadge status={r.dpv_status} /> : '—'}</td>
                    <td>{r.ncoa_updated ? <StatusBadge status="MOVED" /> : 'No'}</td>
                    <td><StatusBadge status={r.final_status} /></td>
                    <td style={{ fontSize: 12 }}>
                      {r.reason_code ? (
                        <div>
                          <div style={{ color: 'var(--color-danger)', fontWeight: 600 }}>{r.reason_code}</div>
                          <div style={{ fontSize: 11, color: 'var(--color-text-secondary)' }}>
                            {r.reason_explanation || explainReasonCode(r.reason_code)}
                          </div>
                        </div>
                      ) : (
                        r.key_code || '—'
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {selected && (
        <Card title={`Step Trail — Row #${selected.source_row_id} (Run #${selected.run_id})`}>
          <div className="mf-table-wrap">
            <table className="mf-table">
              <thead>
                <tr>
                  <th>Step</th>
                  <th>Outcome</th>
                  <th>Details</th>
                </tr>
              </thead>
              <tbody>
                {selected.step_trail.map((s, i) => (
                  <tr key={i}>
                    <td style={{ fontWeight: 600 }}>{String(s.step || '')}</td>
                    <td>{String(s.status || '')}</td>
                    <td style={{ fontFamily: 'monospace', fontSize: 12 }}>{JSON.stringify(s)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </div>
  )
}
