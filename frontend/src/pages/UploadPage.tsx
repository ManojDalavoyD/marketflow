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

interface RuleSetItem {
  id: number
  version: number
  name: string
  partner_id: number | null
  status: string
}

interface SuppressionListItem {
  id: number
  list_type: string
  version: number
  name: string
  product_code: string | null
  status: string
}

export function UploadPage() {
  const { notify } = useToast()
  const navigate = useNavigate()
  const [partners, setPartners] = useState<PartnerItem[]>([])
  const [partnerId, setPartnerId] = useState('')
  const [layouts, setLayouts] = useState<LayoutItem[]>([])
  const [ruleSets, setRuleSets] = useState<RuleSetItem[]>([])
  const [suppLists, setSuppLists] = useState<SuppressionListItem[]>([])
  const [campaignCode, setCampaignCode] = useState('CAMP2026_Q4')
  const [productCode, setProductCode] = useState('TERM_LIFE')
  const [receivedDate, setReceivedDate] = useState(new Date().toISOString().slice(0, 10))

  // AWS-style RuleSet selector (existing vs new)
  const [ruleMode, setRuleMode] = useState<'existing' | 'new'>('existing')
  const [selectedRuleSetId, setSelectedRuleSetId] = useState('')
  const [jobRuleName, setJobRuleName] = useState('Job Custom Rules')
  const [minAge, setMinAge] = useState('18')
  const [maxAge, setMaxAge] = useState('85')
  const [valStopPct, setValStopPct] = useState('7')
  const [cassStopPct, setCassStopPct] = useState('8')
  const [dedupeStopPct, setDedupeStopPct] = useState('15')
  const [dedupeLevel, setDedupeLevel] = useState<'household' | 'individual'>('household')
  const [maxMailQty, setMaxMailQty] = useState('')

  // AWS-style Suppression selector (existing vs new; global DNM/Deceased always ON)
  const [suppMode, setSuppMode] = useState<'existing' | 'new'>('existing')
  const [suppressExisting, setSuppressExisting] = useState(true)
  const [suppressPrior, setSuppressPrior] = useState(true)
  const [selectedSuppId, setSelectedSuppId] = useState('')
  const [newSuppType, setNewSuppType] = useState<'EXISTING_CUSTOMER' | 'PRIOR_RESPONDER'>('EXISTING_CUSTOMER')
  const [newSuppName, setNewSuppName] = useState('Job Custom Suppression')
  const [newSuppEntries, setNewSuppEntries] = useState('')
  const [file, setFile] = useState<File | null>(null)
  const [uploading, setUploading] = useState(false)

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
    apiRequest<RuleSetItem[]>('/api/v1/rules/rule-sets')
      .then((rs) => setRuleSets(rs.filter((r) => r.status === 'ACTIVE')))
      .catch(() => setRuleSets([]))
    apiRequest<SuppressionListItem[]>('/api/v1/suppression/lists')
      .then((sl) => setSuppLists(sl.filter((s) => s.status === 'ACTIVE')))
      .catch(() => setSuppLists([]))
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
      fd.append('suppress_existing_customers', String(suppressExisting))
      fd.append('suppress_prior_responders', String(suppressPrior))
      if (ruleMode === 'existing' && selectedRuleSetId) {
        fd.append('rule_set_id', selectedRuleSetId)
      } else if (ruleMode === 'new') {
        fd.append(
          'job_rule_set_json',
          JSON.stringify({
            name: jobRuleName,
            min_age: Number(minAge) || 18,
            max_age: Number(maxAge) || 85,
            val_stop_pct: Number(valStopPct) || 7,
            cass_stop_pct: Number(cassStopPct) || 8,
            dedupe_stop_pct: Number(dedupeStopPct) || 15,
            dedupe_level: dedupeLevel,
            max_mail_quantity: maxMailQty.trim() ? Number(maxMailQty) : null,
          }),
        )
      }
      if (suppMode === 'existing' && selectedSuppId) {
        fd.append('job_suppression_list_id', selectedSuppId)
      } else if (suppMode === 'new' && newSuppEntries.trim()) {
        const parsedEntries = newSuppEntries
          .split('\n')
          .map((l) => l.trim())
          .filter(Boolean)
          .map((l) => {
            const [fn, ln, addr, zip5] = l.split(',').map((s) => s.trim())
            return { std_first_name: fn, std_last_name: ln, std_address_line_1: addr, zip5 }
          })
          .filter((e) => e.std_first_name && e.std_last_name && e.std_address_line_1 && e.zip5)
        if (parsedEntries.length > 0) {
          fd.append(
            'job_suppression_json',
            JSON.stringify({ list_type: newSuppType, name: newSuppName, entries: parsedEntries }),
          )
        }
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
            <div
              style={{
                padding: 12,
                borderRadius: 8,
                border: '1px solid var(--color-border)',
                backgroundColor: 'var(--color-bg)',
                display: 'flex',
                flexDirection: 'column',
                gap: 10,
              }}
            >
              <Select
                label="RuleSet & Tolerances"
                value={ruleMode}
                onChange={(e) => setRuleMode(e.target.value as 'existing' | 'new')}
              >
                <option value="existing">Select existing RuleSet</option>
                <option value="new">Create new RuleSet for this job</option>
              </Select>
              {ruleMode === 'existing' ? (
                <Select
                  label="Active RuleSet"
                  value={selectedRuleSetId}
                  onChange={(e) => setSelectedRuleSetId(e.target.value)}
                >
                  <option value="">Auto (Active Partner / Global RuleSet)</option>
                  {ruleSets.map((r) => (
                    <option key={r.id} value={r.id}>
                      #{r.id} · {r.name} (v{r.version})
                    </option>
                  ))}
                </Select>
              ) : (
                <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
                  <Input label="Job RuleSet Name" value={jobRuleName} onChange={(e) => setJobRuleName(e.target.value)} />
                  <Input label="Max Mail Cap (optional)" type="number" value={maxMailQty} onChange={(e) => setMaxMailQty(e.target.value)} />
                  <Input label="Min Age" type="number" value={minAge} onChange={(e) => setMinAge(e.target.value)} />
                  <Input label="Max Age" type="number" value={maxAge} onChange={(e) => setMaxAge(e.target.value)} />
                  <Input label="Validation Stop %" type="number" value={valStopPct} onChange={(e) => setValStopPct(e.target.value)} />
                  <Input label="CASS Stop %" type="number" value={cassStopPct} onChange={(e) => setCassStopPct(e.target.value)} />
                  <Input label="Dedupe Stop %" type="number" value={dedupeStopPct} onChange={(e) => setDedupeStopPct(e.target.value)} />
                  <Select label="Deduplication" value={dedupeLevel} onChange={(e) => setDedupeLevel(e.target.value as 'household' | 'individual')}>
                    <option value="household">Household (1 per roof)</option>
                    <option value="individual">Individual only</option>
                  </Select>
                </div>
              )}
            </div>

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
              <div style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>
                Global Compliance (DO_NOT_MAIL &amp; DECEASED): <strong>Always Active</strong>
              </div>
              <Select
                label="Job Suppression Lists"
                value={suppMode}
                onChange={(e) => setSuppMode(e.target.value as 'existing' | 'new')}
              >
                <option value="existing">Use existing suppression lists</option>
                <option value="new">Create new suppression list for this job</option>
              </Select>
              {suppMode === 'existing' ? (
                <>
                  <label style={{ fontSize: 12, display: 'flex', alignItems: 'center', gap: 8, cursor: 'pointer' }}>
                    <input
                      type="checkbox"
                      checked={suppressExisting}
                      onChange={(e) => setSuppressExisting(e.target.checked)}
                    />
                    Apply Existing Customer suppression (product-scoped)
                  </label>
                  <label style={{ fontSize: 12, display: 'flex', alignItems: 'center', gap: 8, cursor: 'pointer' }}>
                    <input
                      type="checkbox"
                      checked={suppressPrior}
                      onChange={(e) => setSuppressPrior(e.target.checked)}
                    />
                    Apply Prior Responder suppression (product-scoped)
                  </label>
                  <Select
                    label="Optional Specific Active List"
                    value={selectedSuppId}
                    onChange={(e) => setSelectedSuppId(e.target.value)}
                  >
                    <option value="">All matching active lists</option>
                    {suppLists.map((s) => (
                      <option key={s.id} value={s.id}>
                        #{s.id} · {s.list_type} — {s.name} ({s.product_code || 'Global'})
                      </option>
                    ))}
                  </Select>
                </>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
                  <Select
                    label="Suppression Type"
                    value={newSuppType}
                    onChange={(e) => setNewSuppType(e.target.value as 'EXISTING_CUSTOMER' | 'PRIOR_RESPONDER')}
                  >
                    <option value="EXISTING_CUSTOMER">EXISTING_CUSTOMER</option>
                    <option value="PRIOR_RESPONDER">PRIOR_RESPONDER</option>
                  </Select>
                  <Input label="List Name" value={newSuppName} onChange={(e) => setNewSuppName(e.target.value)} />
                  <Input
                    label="Entries (FIRST,LAST,ADDRESS,ZIP5)"
                    placeholder="ELENA,REYES,4200 SUNSET BLVD STE 300,90028"
                    value={newSuppEntries}
                    onChange={(e) => setNewSuppEntries(e.target.value)}
                  />
                </div>
              )}
            </div>
            <FileDropzone file={file} onFileSelect={setFile} />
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
