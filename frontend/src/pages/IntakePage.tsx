import { useEffect, useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { ArrowRight, CheckCircle2, FileCheck2, Sparkles, XCircle } from 'lucide-react'
import { apiRequest } from '../api/client'
import { Button, Card, FileDropzone, Input, Select, StatusBadge, useToast } from '../components/ui'
import { WorkflowStepper } from '../components/WorkflowStepper'

interface PartnerOption {
  id: number
  code: string
  name: string
}

interface CampaignOption {
  id: number
  campaign_code: string
  name: string
  product_code: string
}

interface IntakeCheckItem {
  check: string
  passed: boolean
  detail: string
}

interface IntakeCheckResult {
  id: number
  partner_id: number
  campaign_code: string | null
  file_name: string
  file_size_bytes: number
  encoding: string
  delimiter: string
  column_count: number
  row_count_preview: number
  detected_headers: string[]
  sha256_hash: string
  status: 'READY_FOR_INTAKE' | 'REJECTED'
  message: string
  checks_json: IntakeCheckItem[]
  created_at: string
}

interface LayoutItem {
  id: number
  version: number
  name: string
  file_format: string
  column_map: Record<string, string>
  is_active: boolean
}

export function IntakePage() {
  const { notify } = useToast()
  const navigate = useNavigate()
  const [partners, setPartners] = useState<PartnerOption[]>([])
  const [campaigns, setCampaigns] = useState<CampaignOption[]>([])
  const [partnerId, setPartnerId] = useState('')
  const [campaignCode, setCampaignCode] = useState('')
  const [file, setFile] = useState<File | null>(null)
  const [checking, setChecking] = useState(false)
  const [result, setResult] = useState<IntakeCheckResult | null>(null)
  const [recent, setRecent] = useState<IntakeCheckResult[]>([])

  // Partner Layout & AI Auto-Map state (moved here from New Job so mapping happens at Intake)
  const [layouts, setLayouts] = useState<LayoutItem[]>([])
  const [layoutName, setLayoutName] = useState('Standard Partner CSV')
  const [detectedHeaders, setDetectedHeaders] = useState<string[]>([])
  const [suggestedMap, setSuggestedMap] = useState<Record<string, string>>({})
  const [visualMap, setVisualMap] = useState<Record<string, string>>({})
  const [colMapJson, setColMapJson] = useState(
    JSON.stringify(
      {
        ID: 'external_customer_id',
        FNAME: 'first_name',
        LNAME: 'last_name',
        ADDR1: 'address_line_1',
        CITY: 'city',
        ST: 'state',
        ZIP: 'zip',
        DOB: 'dob',
      },
      null,
      2,
    ),
  )

  function guessCanonicalField(header: string): string {
    const h = header.trim().toLowerCase()
    if (['id', 'cust_id', 'customer_id', 'external_customer_id'].includes(h)) return 'external_customer_id'
    if (['fname', 'first_name', 'firstname', 'first'].includes(h)) return 'first_name'
    if (['lname', 'last_name', 'lastname', 'last', 'surname'].includes(h)) return 'last_name'
    if (['addr1', 'address', 'address_line_1', 'street', 'street_addr', 'addr'].includes(h)) return 'address_line_1'
    if (['city', 'town'].includes(h)) return 'city'
    if (['st', 'state', 'state_code'].includes(h)) return 'state'
    if (['zip', 'zipcode', 'zip5', 'postal_code', 'postal'].includes(h)) return 'zip'
    if (['dob', 'birth_date', 'birthdate', 'date_of_birth'].includes(h)) return 'dob'
    return ''
  }

  function applyHeadersToMapper(headers: string[]) {
    if (headers.length > 0) {
      setDetectedHeaders(headers)
      const nextMap: Record<string, string> = {}
      for (const hdr of headers) {
        const guessed = guessCanonicalField(hdr)
        if (guessed) nextMap[hdr] = guessed
      }
      setSuggestedMap(nextMap)
      apiRequest<{ auto_map: Record<string, string> }>('/api/v1/intake/ai-map', {
        method: 'POST',
        body: JSON.stringify({ headers }),
      })
        .then((res) => {
          if (res.auto_map && Object.keys(res.auto_map).length > 0) {
            setSuggestedMap(res.auto_map)
          }
        })
        .catch(() => {})
    } else {
      setDetectedHeaders([])
      setSuggestedMap({})
    }
  }

  async function handleSaveLayout() {
    if (!partnerId) return
    try {
      const parsed = JSON.parse(colMapJson) as Record<string, string>
      await apiRequest(`/api/v1/partners/${partnerId}/layouts`, {
        method: 'POST',
        body: JSON.stringify({
          name: layoutName,
          file_format: 'csv',
          column_map: parsed,
          mandatory_source_columns: Object.keys(parsed).filter((k) =>
            ['first_name', 'last_name', 'address_line_1', 'city', 'state', 'zip'].includes(parsed[k]),
          ),
        }),
      })
      notify('success', 'Saved reusable partner layout map')
      const updated = await apiRequest<LayoutItem[]>(`/api/v1/partners/${partnerId}/layouts`)
      setLayouts(updated)
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Invalid layout JSON')
    }
  }

  function loadHistory() {
    apiRequest<IntakeCheckResult[]>('/api/v1/intake/checks?limit=30')
      .then(setRecent)
      .catch(() => setRecent([]))
  }

  useEffect(() => {
    apiRequest<PartnerOption[]>('/api/v1/partners').then((list) => {
      setPartners(list)
      if (list.length > 0) {
        setPartnerId(String(list[0].id))
      }
    })
    loadHistory()
    apiRequest<CampaignOption[]>('/api/v1/campaigns')
      .then(setCampaigns)
      .catch(() => setCampaigns([]))
  }, [])

  useEffect(() => {
    if (!partnerId) return
    apiRequest<LayoutItem[]>(`/api/v1/partners/${partnerId}/layouts`)
      .then((res) => {
        setLayouts(res)
        const active = res.find((l) => l.is_active)
        if (active) {
          setLayoutName(active.name)
          setVisualMap(active.column_map || {})
          setColMapJson(JSON.stringify(active.column_map || {}, null, 2))
        }
      })
      .catch(() => setLayouts([]))
  }, [partnerId])

  async function handlePreCheck(e: FormEvent) {
    e.preventDefault()
    if (!partnerId || !file) {
      notify('error', 'Select a partner bank and a CSV/Excel file to validate')
      return
    }
    setChecking(true)
    try {
      const fd = new FormData()
      fd.append('partner_id', partnerId)
      if (campaignCode) fd.append('campaign_code', campaignCode)
      fd.append('file', file)
      const res = await apiRequest<IntakeCheckResult>('/api/v1/intake/check', {
        method: 'POST',
        body: fd,
      })
      setResult(res)
      loadHistory()
      if (res.detected_headers?.length > 0) {
        applyHeadersToMapper(res.detected_headers)
      }
      if (res.status === 'READY_FOR_INTAKE') {
        notify('success', 'File ready for intake')
      } else {
        notify('error', res.message)
      }
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Intake check failed')
    } finally {
      setChecking(false)
    }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>
      <div>
        <h1>Step 1: File Intake &amp; Staging</h1>
        <p style={{ color: 'var(--color-text-secondary)', fontSize: 13, marginTop: 4 }}>
          Upload a partner prospect file to validate format, structure, and duplicate checksum before creating a job
        </p>
      </div>

      <WorkflowStepper
        currentStep={3}
        purpose="Upload a bank's raw CSV or Excel file here first. MarketFlow validates format, encoding, columns, and SHA-256 duplicate checksum. Once 'File Ready for Intake' appears, click 'Create Job' to move to Step 4."
      />

      <Card title="What Happens at File Intake (5 Automated Gate Checks)">
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: 12, fontSize: 12 }}>
          <div><strong>1. Format Check</strong><div style={{ color: 'var(--color-text-secondary)' }}>Verifies .csv or .xlsx container</div></div>
          <div><strong>2. Size &amp; Rows</strong><div style={{ color: 'var(--color-text-secondary)' }}>Ensures non-empty &le; 250 MB</div></div>
          <div><strong>3. Encoding &amp; Delimiter</strong><div style={{ color: 'var(--color-text-secondary)' }}>Auto-detects UTF-8/Latin-1 &amp; separator</div></div>
          <div><strong>4. Column Extraction</strong><div style={{ color: 'var(--color-text-secondary)' }}>Reads headers for Auto-Map</div></div>
          <div><strong>5. SHA-256 &amp; Staging</strong><div style={{ color: 'var(--color-text-secondary)' }}>Blocks duplicates &amp; stages for New Job</div></div>
        </div>
      </Card>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(380px, 1fr))', gap: 24 }}>
        <Card title="Validate & Stage Partner File">
          <form onSubmit={handlePreCheck} style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
            <Select
              label="Partner Bank"
              value={partnerId}
              onChange={(e) => setPartnerId(e.target.value)}
              required
            >
              {partners.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} ({p.code})
                </option>
              ))}
            </Select>

            <Select
              label="Target Campaign (Optional)"
              value={campaignCode}
              onChange={(e) => setCampaignCode(e.target.value)}
            >
              <option value="">Any / Select at Job Creation</option>
              {campaigns.map((c) => (
                <option key={c.id} value={c.campaign_code}>
                  {c.campaign_code} — {c.name} ({c.product_code})
                </option>
              ))}
            </Select>

            <FileDropzone file={file} onFileSelect={setFile} />

            <Button type="submit" loading={checking}>
              <FileCheck2 size={15} /> Validate &amp; Stage for Intake
            </Button>
          </form>
        </Card>

        <Card title="Intake Validation Result">
          {!result ? (
            <div style={{ color: 'var(--color-text-secondary)', fontSize: 13 }}>
              Upload a CSV or Excel file and click <strong>Validate &amp; Stage for Intake</strong>. Validated files appear in the{' '}
              <strong>New Job</strong> dropdown automatically.
            </div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
              <div
                style={{
                  padding: 16,
                  borderRadius: 'var(--radius-md)',
                  border: `1px solid ${result.status === 'READY_FOR_INTAKE' ? 'var(--color-success)' : 'var(--color-danger)'}`,
                  backgroundColor:
                    result.status === 'READY_FOR_INTAKE' ? 'var(--color-success-bg)' : 'var(--color-danger-bg)',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  gap: 12,
                  flexWrap: 'wrap',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                  {result.status === 'READY_FOR_INTAKE' ? (
                    <CheckCircle2 size={20} color="var(--color-success)" />
                  ) : (
                    <XCircle size={20} color="var(--color-danger)" />
                  )}
                  <div>
                    <div style={{ fontWeight: 700, fontSize: 15 }}>
                      {result.status === 'READY_FOR_INTAKE' ? 'File Ready for Intake' : 'Rejected at Intake'}
                    </div>
                    <div style={{ fontSize: 12, color: 'var(--color-text-secondary)', marginTop: 2 }}>
                      {result.message}
                    </div>
                  </div>
                </div>
                {result.status === 'READY_FOR_INTAKE' && (
                  <Button
                    type="button"
                    onClick={() => navigate(`/upload?partner_id=${result.partner_id}&intake_id=${result.id}`)}
                  >
                    Create Job <ArrowRight size={14} />
                  </Button>
                )}
              </div>

              <div className="mf-table-wrap">
                <table className="mf-table">
                  <thead>
                    <tr>
                      <th>Check</th>
                      <th>Status</th>
                      <th>Detail</th>
                    </tr>
                  </thead>
                  <tbody>
                    {result.checks_json.map((c) => (
                      <tr key={c.check}>
                        <td style={{ fontWeight: 600 }}>{c.check}</td>
                        <td>
                          <StatusBadge status={c.passed ? 'OK' : 'STOP'} />
                        </td>
                        <td style={{ fontSize: 12 }}>{c.detail}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {result.detected_headers.length > 0 && (
                <div>
                  <div style={{ fontSize: 12, fontWeight: 600, marginBottom: 6 }}>
                    Detected Columns ({result.column_count})
                  </div>
                  <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                    {result.detected_headers.map((h) => (
                      <span
                        key={h}
                        style={{
                          padding: '3px 8px',
                          borderRadius: 6,
                          backgroundColor: 'var(--color-bg)',
                          border: '1px solid var(--color-border)',
                          fontFamily: 'monospace',
                          fontSize: 12,
                        }}
                      >
                        {h}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </Card>
      </div>

      <Card
        title="Partner Layout & AI Auto-Map (Configured at Intake)"
        action={
          <span style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>
            Active layout: <strong>{layouts.find((l) => l.is_active)?.name || 'None configured yet'}</strong>
          </span>
        }
      >
        <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: 12, alignItems: 'end' }}>
            <Input label="Layout Name" value={layoutName} onChange={(e) => setLayoutName(e.target.value)} />
            <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
              {detectedHeaders.length > 0 && (
                <>
                  <Button
                    type="button"
                    variant="secondary"
                    onClick={() => {
                      setVisualMap(suggestedMap)
                      setColMapJson(JSON.stringify(suggestedMap, null, 2))
                      notify('success', 'Applied AI auto-map suggestions to layout JSON')
                    }}
                  >
                    <Sparkles size={14} /> Auto-Map Suggested ({Object.keys(suggestedMap).length}/{detectedHeaders.length})
                  </Button>
                  <Button type="button" variant="secondary" onClick={() => setVisualMap({})}>
                    Manual Config
                  </Button>
                </>
              )}
              <Button type="button" onClick={handleSaveLayout}>
                Save New Layout Version
              </Button>
            </div>
          </div>

          {detectedHeaders.length > 0 ? (
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(340px, 1fr))', gap: 16 }}>
              <div
                style={{
                  padding: 12,
                  borderRadius: 8,
                  border: '1px solid var(--color-border)',
                  backgroundColor: 'var(--color-bg)',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: 8,
                  maxHeight: 280,
                  overflowY: 'auto',
                }}
              >
                <div style={{ fontSize: 12, fontWeight: 600 }}>
                  Detected CSV Headers → Canonical Field Mapping
                </div>
                {detectedHeaders.map((hdr) => (
                  <div key={hdr} style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8, alignItems: 'center' }}>
                    <div>
                      <span style={{ fontSize: 12, fontFamily: 'monospace' }}>{hdr}</span>
                      {suggestedMap[hdr] && (
                        <div style={{ fontSize: 11, color: 'var(--color-primary)' }}>
                          Suggested: {suggestedMap[hdr]}
                        </div>
                      )}
                    </div>
                    <select
                      className="mf-select"
                      value={visualMap[hdr] || ''}
                      onChange={(e) => {
                        const val = e.target.value
                        const updated = { ...visualMap }
                        if (val) updated[hdr] = val
                        else delete updated[hdr]
                        setVisualMap(updated)
                        setColMapJson(JSON.stringify(updated, null, 2))
                      }}
                    >
                      <option value="">(Ignore)</option>
                      <option value="external_customer_id">external_customer_id</option>
                      <option value="first_name">first_name</option>
                      <option value="last_name">last_name</option>
                      <option value="address_line_1">address_line_1</option>
                      <option value="city">city</option>
                      <option value="state">state</option>
                      <option value="zip">zip</option>
                      <option value="dob">dob</option>
                    </select>
                  </div>
                ))}
              </div>
              <div className="mf-field">
                <label className="mf-label">Column Mapping JSON (source_column → standard_field)</label>
                <textarea
                  className="mf-textarea"
                  rows={10}
                  style={{ fontFamily: 'monospace', fontSize: 12 }}
                  value={colMapJson}
                  onChange={(e) => setColMapJson(e.target.value)}
                />
              </div>
            </div>
          ) : (
            <div className="mf-field">
              <label className="mf-label">Column Mapping JSON (source_column → standard_field) — Upload a file or click "Map Columns" below to auto-detect headers</label>
              <textarea
                className="mf-textarea"
                rows={7}
                style={{ fontFamily: 'monospace', fontSize: 12 }}
                value={colMapJson}
                onChange={(e) => setColMapJson(e.target.value)}
              />
            </div>
          )}
        </div>
      </Card>

      <Card title="Staged & Checked Files">
        <div className="mf-table-wrap">
          <table className="mf-table">
            <thead>
              <tr>
                <th>ID</th>
                <th>Partner</th>
                <th>File</th>
                <th>Campaign</th>
                <th>Rows</th>
                <th>Cols</th>
                <th>Status</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {recent.map((r) => {
                const p = partners.find((item) => item.id === r.partner_id)
                return (
                <tr key={r.id}>
                  <td>#{r.id}</td>
                  <td>{p ? p.code : `#${r.partner_id}`}</td>
                  <td style={{ fontWeight: 600 }}>{r.file_name}</td>
                  <td>{r.campaign_code || 'Any'}</td>
                  <td>{r.row_count_preview.toLocaleString()}</td>
                  <td>{r.column_count}</td>
                  <td>
                    <StatusBadge status={r.status === 'READY_FOR_INTAKE' ? 'COMPLETED' : 'FAILED'} />
                  </td>
                  <td>
                    {r.status === 'READY_FOR_INTAKE' ? (
                      <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={() => {
                            setPartnerId(String(r.partner_id))
                            applyHeadersToMapper(r.detected_headers || [])
                            notify('success', `Loaded ${r.detected_headers?.length || 0} headers from ${r.file_name}`)
                          }}
                        >
                          Map Columns
                        </Button>
                        <Button
                          size="sm"
                          onClick={() => navigate(`/upload?partner_id=${r.partner_id}&intake_id=${r.id}`)}
                        >
                          Use in New Job →
                        </Button>
                      </div>
                    ) : (
                      <span style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>—</span>
                    )}
                  </td>
                </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  )
}
