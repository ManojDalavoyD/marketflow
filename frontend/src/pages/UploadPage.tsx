import { useEffect, useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { apiRequest } from '../api/client'
import { Button, Card, FileDropzone, Input, Select, useToast } from '../components/ui'
import type { PartnerItem } from './DashboardPage'

interface LayoutItem {
  id: number
  version: number
  name: string
  file_format: string
  column_map: Record<string, string>
  is_active: boolean
}

export function UploadPage() {
  const { notify } = useToast()
  const navigate = useNavigate()
  const [partners, setPartners] = useState<PartnerItem[]>([])
  const [partnerId, setPartnerId] = useState('')
  const [layouts, setLayouts] = useState<LayoutItem[]>([])
  const [campaignCode, setCampaignCode] = useState('CAMP2026_Q4')
  const [productCode, setProductCode] = useState('TERM_LIFE_A')
  const [receivedDate, setReceivedDate] = useState(new Date().toISOString().slice(0, 10))
  const [file, setFile] = useState<File | null>(null)
  const [csvHeaders, setCsvHeaders] = useState<string[]>([])
  const [jobColMap, setJobColMap] = useState<Record<string, string>>({})
  const [useCustomMap, setUseCustomMap] = useState(false)
  const [uploading, setUploading] = useState(false)

  const CANONICAL_FIELDS = [
    { value: '', label: '— Ignore —' },
    { value: 'external_customer_id', label: 'Customer ID' },
    { value: 'first_name', label: 'First Name *' },
    { value: 'last_name', label: 'Last Name *' },
    { value: 'address_line_1', label: 'Address Line 1 *' },
    { value: 'city', label: 'City' },
    { value: 'state', label: 'State' },
    { value: 'zip', label: 'ZIP Code' },
    { value: 'dob', label: 'Date of Birth' },
  ]

  function guessCanonicalField(header: string, activeMap: Record<string, string>): string {
    if (activeMap[header]) return activeMap[header]
    const h = header.trim().toLowerCase().replace(/[^a-z0-9]/g, '')
    if (['id', 'customerid', 'externalcustomerid', 'custid'].includes(h)) return 'external_customer_id'
    if (['fname', 'firstname', 'first', 'givenname'].includes(h)) return 'first_name'
    if (['lname', 'lastname', 'last', 'surname', 'familyname'].includes(h)) return 'last_name'
    if (['addr1', 'address', 'addressline1', 'street', 'streetaddress'].includes(h)) return 'address_line_1'
    if (['city', 'town'].includes(h)) return 'city'
    if (['st', 'state', 'statecode'].includes(h)) return 'state'
    if (['zip', 'zipcode', 'zip5', 'postal', 'postalcode'].includes(h)) return 'zip'
    if (['dob', 'dateofbirth', 'birthdate'].includes(h)) return 'dob'
    return ''
  }

  async function handleFileSelect(selected: File | null) {
    setFile(selected)
    if (!selected || !selected.name.toLowerCase().endsWith('.csv')) {
      setCsvHeaders([])
      setUseCustomMap(false)
      return
    }
    try {
      const slice = await selected.slice(0, 8192).text()
      const firstLine = slice.split(/\r?\n/)[0] || ''
      const headers = firstLine
        .split(',')
        .map((c) => c.replace(/^"|"$/g, '').trim())
        .filter(Boolean)
      setCsvHeaders(headers)
      const activeLayout = layouts.find((l) => l.is_active)
      const activeMap = activeLayout?.column_map || {}
      const nextMap: Record<string, string> = {}
      let differs = !activeLayout
      for (const h of headers) {
        const mapped = guessCanonicalField(h, activeMap)
        if (mapped) nextMap[h] = mapped
        if (!activeMap[h]) differs = true
      }
      setJobColMap(nextMap)
      setUseCustomMap(differs)
    } catch {
      setCsvHeaders([])
    }
  }

  // Quick Layout Mapper state
  const [layoutName, setLayoutName] = useState('Standard Partner CSV')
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

  useEffect(() => {
    apiRequest<PartnerItem[]>('/api/v1/partners').then((list) => {
      setPartners(list)
      if (list.length > 0) setPartnerId(String(list[0].id))
    })
  }, [])

  useEffect(() => {
    if (!partnerId) return
    apiRequest<LayoutItem[]>(`/api/v1/partners/${partnerId}/layouts`).then(setLayouts).catch(() => setLayouts([]))
  }, [partnerId])

  async function handleUpload(e: FormEvent) {
    e.preventDefault()
    if (!file || !partnerId) {
      notify('error', 'Select a partner and a CSV/Excel file.')
      return
    }
    setUploading(true)
    try {
      const fd = new FormData()
      fd.append('partner_id', partnerId)
      fd.append('campaign_code', campaignCode)
      fd.append('product_code', productCode)
      fd.append('received_date', receivedDate)
      if (useCustomMap && Object.keys(jobColMap).length > 0) {
        const cleanMap = Object.fromEntries(
          Object.entries(jobColMap).filter(([, target]) => Boolean(target)),
        )
        fd.append('column_map_json', JSON.stringify(cleanMap))
      }
      fd.append('file', file)
      const run = await apiRequest<{ id: number; status: string }>('/api/v1/runs/upload', {
        method: 'POST',
        body: fd,
      })
      notify('success', `Run #${run.id} finished with status ${run.status}`)
      navigate(`/runs/${run.id}`)
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Upload failed')
    } finally {
      setUploading(false)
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

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>
      <div>
        <h1>Create Campaign Job</h1>
        <p style={{ color: 'var(--color-text-secondary)', fontSize: 13, marginTop: 4 }}>
          Select a partner, upload a prospect file, or configure partner column mapping
        </p>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(380px, 1fr))', gap: 24 }}>
        <Card title="New Filtering Job">
          <form onSubmit={handleUpload} style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
            <Select label="Partner" value={partnerId} onChange={(e) => setPartnerId(e.target.value)} required>
              {partners.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} ({p.code})
                </option>
              ))}
            </Select>
            <Input label="Campaign Code" value={campaignCode} onChange={(e) => setCampaignCode(e.target.value)} required />
            <Input label="Product Code" value={productCode} onChange={(e) => setProductCode(e.target.value)} required />
            <Input label="Received Date" type="date" value={receivedDate} onChange={(e) => setReceivedDate(e.target.value)} required />
            <FileDropzone file={file} onFileSelect={handleFileSelect} />
            {csvHeaders.length > 0 && (
              <div
                style={{
                  padding: 12,
                  borderRadius: 8,
                  border: '1px solid var(--color-border)',
                  backgroundColor: 'var(--color-bg)',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: 8,
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <span style={{ fontSize: 13, fontWeight: 600 }}>
                    Detected CSV Columns ({csvHeaders.length})
                  </span>
                  <label style={{ fontSize: 12, display: 'flex', alignItems: 'center', gap: 6, cursor: 'pointer' }}>
                    <input
                      type="checkbox"
                      checked={useCustomMap}
                      onChange={(e) => setUseCustomMap(e.target.checked)}
                    />
                    Override column mapping for this job
                  </label>
                </div>
                {useCustomMap && (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 6, marginTop: 4 }}>
                    {csvHeaders.map((h) => (
                      <div key={h} style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8, alignItems: 'center' }}>
                        <span style={{ fontSize: 12, fontWeight: 500 }}>{h}</span>
                        <select
                          className="mf-input"
                          style={{ height: 32, padding: '4px 8px', fontSize: 12 }}
                          value={jobColMap[h] || ''}
                          onChange={(e) =>
                            setJobColMap((prev) => ({ ...prev, [h]: e.target.value }))
                          }
                        >
                          {CANONICAL_FIELDS.map((f) => (
                            <option key={f.value} value={f.value}>
                              {f.label}
                            </option>
                          ))}
                        </select>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
            <Button type="submit" loading={uploading}>
              Run MarketFlow Pipeline
            </Button>
          </form>
        </Card>

        <Card title="Partner Layout Map (Reusable)">
          <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
            <div style={{ fontSize: 13, color: 'var(--color-text-secondary)' }}>
              Active layout:{' '}
              <strong>{layouts.find((l) => l.is_active)?.name || 'None configured yet'}</strong>
            </div>
            <Input label="Layout Name" value={layoutName} onChange={(e) => setLayoutName(e.target.value)} />
            <div className="mf-field">
              <label className="mf-label">Column Mapping JSON (source_column → standard_field)</label>
              <textarea
                className="mf-textarea"
                rows={9}
                style={{ fontFamily: 'monospace', fontSize: 12 }}
                value={colMapJson}
                onChange={(e) => setColMapJson(e.target.value)}
              />
            </div>
            <Button variant="secondary" type="button" onClick={handleSaveLayout}>
              Save New Layout Version
            </Button>
          </div>
        </Card>
      </div>
    </div>
  )
}
