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
  const [layoutsLoading, setLayoutsLoading] = useState(true)
  const [ruleSets, setRuleSets] = useState<RuleSetItem[]>([])
  const [suppLists, setSuppLists] = useState<SuppressionListItem[]>([])
  const [campaigns, setCampaigns] = useState<
    Array<{ id: number; campaign_code: string; name: string; product_code: string; remaining_volume: number | null; status: string }>
  >([])
  const [selectedCampaignId, setSelectedCampaignId] = useState('')
  const [campaignCode, setCampaignCode] = useState('CAMP2026_Q4')
  const [productCode, setProductCode] = useState('TERM_LIFE')
  const [receivedDate, setReceivedDate] = useState(new Date().toLocaleDateString('en-CA'))

  // AWS-style RuleSet selector (existing vs new)
  const [ruleMode, setRuleMode] = useState<'existing' | 'new'>('existing')
  const [selectedRuleSetId, setSelectedRuleSetId] = useState('')
  const [jobRuleName, setJobRuleName] = useState('Job Custom Rules')
  const [valStopPct, setValStopPct] = useState('7')
  const [cassStopPct, setCassStopPct] = useState('8')
  const [dedupeStopPct, setDedupeStopPct] = useState('15')
  const [dedupeLevel, setDedupeLevel] = useState<'household' | 'individual'>('household')
  const [matchKeyPreset, setMatchKeyPreset] = useState<'strict' | 'standard' | 'relaxed'>('strict')
  const [survivorship, setSurvivorship] = useState<'most_recent_then_most_complete' | 'most_complete' | 'highest_propensity'>('most_recent_then_most_complete')
  const [ncoaWindow, setNcoaWindow] = useState('48')
  const [rejectMissingUnit, setRejectMissingUnit] = useState(false)
  const [maxMailQty, setMaxMailQty] = useState('')

  // Job Suppression selector (global DNM/Deceased always ON + active lists + unlimited job-only DB/CSV/Manual lists)
  interface JobOnlySuppDraft {
    key: number
    listType: 'EXISTING_CUSTOMER' | 'PRIOR_RESPONDER'
    sourceMode: 'database' | 'csv' | 'entries'
    name: string
    file: File | null
    entriesText: string
  }
  const [suppressExisting, setSuppressExisting] = useState(true)
  const [suppressPrior, setSuppressPrior] = useState(true)
  const [selectedActiveSuppIds, setSelectedActiveSuppIds] = useState<number[]>([])
  const [jobOnlySupps, setJobOnlySupps] = useState<JobOnlySuppDraft[]>([])
  const [file, setFile] = useState<File | null>(null)
  const [uploading, setUploading] = useState(false)

  // Quick Layout Mapper state (Suggestions + Manual Visual + JSON)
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
    apiRequest<
      Array<{ id: number; campaign_code: string; name: string; product_code: string; remaining_volume: number | null; status: string }>
    >('/api/v1/campaigns')
      .then((cs) => setCampaigns(cs.filter((c) => c.status === 'ACTIVE')))
      .catch(() => setCampaigns([]))
  }, [])

  useEffect(() => {
    if (!partnerId) return
    let cancelled = false
    setLayoutsLoading(true)
    apiRequest<LayoutItem[]>(`/api/v1/partners/${partnerId}/layouts`)
      .then((res) => {
        if (!cancelled) setLayouts(res)
      })
      .catch(() => {
        if (!cancelled) setLayouts([])
      })
      .finally(() => {
        if (!cancelled) setLayoutsLoading(false)
      })
    return () => {
      cancelled = true
    }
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
            val_stop_pct: Number(valStopPct) || 7,
            cass_stop_pct: Number(cassStopPct) || 8,
            dedupe_stop_pct: Number(dedupeStopPct) || 15,
            dedupe_level: dedupeLevel,
            match_key_preset: matchKeyPreset,
            survivorship,
            ncoa_move_window_months: Number(ncoaWindow),
            reject_missing_unit: rejectMissingUnit,
            max_mail_quantity: maxMailQty.trim() ? Number(maxMailQty) : null,
          }),
        )
      }
      const extraSuppIds: number[] = [...selectedActiveSuppIds]
      for (const draft of jobOnlySupps) {
        if (draft.sourceMode === 'csv' && !draft.file) {
          notify('error', `Please attach a CSV file for job-only suppression "${draft.name}".`)
          setUploading(false)
          return
        }
        if (draft.sourceMode === 'entries' && !draft.entriesText.trim()) {
          notify('error', `Please enter at least one line for job-only suppression "${draft.name}".`)
          setUploading(false)
          return
        }
        const sfd = new FormData()
        sfd.append('list_type', draft.listType)
        sfd.append('name', draft.name || `Job-Only ${draft.listType}`)
        sfd.append('source_mode', draft.sourceMode)
        if (productCode.trim()) sfd.append('product_code', productCode.trim().toUpperCase())
        if (draft.sourceMode === 'csv' && draft.file) {
          sfd.append('file', draft.file)
        } else if (draft.sourceMode === 'entries') {
          sfd.append('entries_text', draft.entriesText)
        }
        const created = await apiRequest<{ id: number }>('/api/v1/suppression/job-only', {
          method: 'POST',
          body: sfd,
        })
        extraSuppIds.push(created.id)
      }
      if (extraSuppIds.length > 0) {
        fd.append('job_suppression_list_ids_json', JSON.stringify(extraSuppIds))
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

  function guessCanonicalField(header: string): string {
    const h = header.trim().toLowerCase()
    if (['id', 'cust_id', 'customer_id', 'external_customer_id'].includes(h)) return 'external_customer_id'
    if (['fname', 'first_name', 'firstname', 'first'].includes(h)) return 'first_name'
    if (['lname', 'last_name', 'lastname', 'last'].includes(h)) return 'last_name'
    if (['addr1', 'address', 'address_line_1', 'street', 'addr'].includes(h)) return 'address_line_1'
    if (['city', 'town'].includes(h)) return 'city'
    if (['st', 'state', 'state_code'].includes(h)) return 'state'
    if (['zip', 'zipcode', 'zip5', 'postal_code'].includes(h)) return 'zip'
    if (['dob', 'birth_date', 'birthdate', 'date_of_birth'].includes(h)) return 'dob'
    return ''
  }

  function handleFilePicked(picked: File | null) {
    setFile(picked)
    if (!picked || !picked.name.toLowerCase().endsWith('.csv')) {
      setDetectedHeaders([])
      setSuggestedMap({})
      return
    }
    const reader = new FileReader()
    reader.onload = () => {
      const text = String(reader.result || '')
      const firstLine = text.split(/\r?\n/)[0] || ''
      const headers = firstLine.split(',').map((s) => s.trim().replace(/^"|"$/g, '')).filter(Boolean)
      if (headers.length > 0) {
        setDetectedHeaders(headers)
        const nextMap: Record<string, string> = {}
        for (const hdr of headers) {
          const guessed = guessCanonicalField(hdr)
          if (guessed) nextMap[hdr] = guessed
        }
        setSuggestedMap(nextMap)
      }
    }
    reader.readAsText(picked.slice(0, 8192))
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
            {!layoutsLoading && partnerId && !layouts.some((l) => l.is_active) && (
              <div
                style={{
                  padding: '10px 12px',
                  borderRadius: 8,
                  border: '1px solid #f59e0b',
                  backgroundColor: '#fffbeb',
                  color: '#92400e',
                  fontSize: 12,
                  lineHeight: 1.5,
                }}
              >
                <strong>Missing Active Layout:</strong> This partner has no active column layout map yet. Save a layout
                on the right before running, or intake will fail.
              </div>
            )}
            <Select
              label="Managed Campaign (Optional — pools mailed records & enforces cap)"
              value={selectedCampaignId}
              onChange={(e) => {
                const cid = e.target.value
                setSelectedCampaignId(cid)
                const found = campaigns.find((c) => String(c.id) === cid)
                if (found) {
                  setCampaignCode(found.campaign_code)
                  setProductCode(found.product_code)
                }
              }}
            >
              <option value="">Custom / Ad-hoc Campaign Code</option>
              {campaigns.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.campaign_code} — {c.name} ({c.product_code}
                  {c.remaining_volume !== null ? `, ${c.remaining_volume.toLocaleString()} left` : ''})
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
                  <Input label="Validation Stop %" type="number" value={valStopPct} onChange={(e) => setValStopPct(e.target.value)} />
                  <Input label="CASS Stop %" type="number" value={cassStopPct} onChange={(e) => setCassStopPct(e.target.value)} />
                  <Input label="Dedupe Stop %" type="number" value={dedupeStopPct} onChange={(e) => setDedupeStopPct(e.target.value)} />
                  <Select label="Deduplication" value={dedupeLevel} onChange={(e) => setDedupeLevel(e.target.value as 'household' | 'individual')}>
                    <option value="household">Household (1 per roof)</option>
                    <option value="individual">Individual only</option>
                  </Select>
                  <Select
                    label="Match Key Preset"
                    value={matchKeyPreset}
                    onChange={(e) => setMatchKeyPreset(e.target.value as 'strict' | 'standard' | 'relaxed')}
                  >
                    <option value="strict">Strict (Name + Addr + ZIP9)</option>
                    <option value="standard">Standard (Name + Addr + ZIP5)</option>
                    <option value="relaxed">Relaxed (Last + 1st Init + ZIP5)</option>
                  </Select>
                  <Select
                    label="Household Winner"
                    value={survivorship}
                    onChange={(e) =>
                      setSurvivorship(
                        e.target.value as 'most_recent_then_most_complete' | 'most_complete' | 'highest_propensity',
                      )
                    }
                  >
                    <option value="most_recent_then_most_complete">Most Recent, then Complete</option>
                    <option value="most_complete">Most Complete Record</option>
                    <option value="highest_propensity">Highest Propensity Score</option>
                  </Select>
                  <Select label="NCOA Lookback Window" value={ncoaWindow} onChange={(e) => setNcoaWindow(e.target.value)}>
                    <option value="18">18 months (Strict)</option>
                    <option value="24">24 months</option>
                    <option value="36">36 months</option>
                    <option value="48">48 months (Default)</option>
                  </Select>
                  <label style={{ gridColumn: '1 / -1', fontSize: 12, display: 'flex', alignItems: 'center', gap: 8, cursor: 'pointer', marginTop: 2 }}>
                    <input
                      type="checkbox"
                      checked={rejectMissingUnit}
                      onChange={(e) => setRejectMissingUnit(e.target.checked)}
                    />
                    Reject records missing Apt / Suite (DPV Missing Unit)
                  </label>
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
                gap: 10,
              }}
            >
              <div style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>
                Global Compliance (DO_NOT_MAIL &amp; DECEASED): <strong>Always Active</strong>
              </div>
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

              {suppLists.filter((s) => s.list_type === 'EXISTING_CUSTOMER' || s.list_type === 'PRIOR_RESPONDER').length > 0 && (
                <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
                  <div style={{ fontSize: 12, fontWeight: 500, color: 'var(--color-text-primary)' }}>
                    Optional Specific Active Lists (multi-select)
                  </div>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: 4, maxHeight: 110, overflowY: 'auto' }}>
                    {suppLists
                      .filter((s) => s.list_type === 'EXISTING_CUSTOMER' || s.list_type === 'PRIOR_RESPONDER')
                      .map((s) => {
                        const checked = selectedActiveSuppIds.includes(s.id)
                        return (
                          <label
                            key={s.id}
                            style={{ fontSize: 12, display: 'flex', alignItems: 'center', gap: 8, cursor: 'pointer' }}
                          >
                            <input
                              type="checkbox"
                              checked={checked}
                              onChange={() =>
                                setSelectedActiveSuppIds((prev) =>
                                  checked ? prev.filter((id) => id !== s.id) : [...prev, s.id],
                                )
                              }
                            />
                            #{s.id} · {s.list_type} — {s.name} ({s.product_code || 'Global'})
                          </label>
                        )
                      })}
                  </div>
                </div>
              )}

              <div
                style={{
                  borderTop: '1px solid var(--color-border)',
                  paddingTop: 10,
                  display: 'flex',
                  flexDirection: 'column',
                  gap: 8,
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <span style={{ fontSize: 12, fontWeight: 600, color: 'var(--color-text-primary)' }}>
                    Job-Only Suppressions (Isolated to This Job)
                  </span>
                  <Button
                    type="button"
                    variant="secondary"
                    onClick={() =>
                      setJobOnlySupps((prev) => [
                        ...prev,
                        {
                          key: Date.now() + prev.length,
                          listType: 'EXISTING_CUSTOMER',
                          sourceMode: 'database',
                          name: `Job Suppression #${prev.length + 1}`,
                          file: null,
                          entriesText: '',
                        },
                      ])
                    }
                  >
                    + Add Suppression List
                  </Button>
                </div>

                {jobOnlySupps.length === 0 ? (
                  <div style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>
                    Optional: add one or more job-only Existing Customer / Prior Responder lists (pulled from LBG CRM DB, CSV upload, or manual lines).
                  </div>
                ) : (
                  jobOnlySupps.map((draft, idx) => (
                    <div
                      key={draft.key}
                      style={{
                        padding: 10,
                        borderRadius: 6,
                        border: '1px solid var(--color-border)',
                        backgroundColor: 'var(--color-surface)',
                        display: 'flex',
                        flexDirection: 'column',
                        gap: 8,
                      }}
                    >
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                        <span style={{ fontSize: 12, fontWeight: 600 }}>Job-Only List #{idx + 1}</span>
                        <button
                          type="button"
                          onClick={() => setJobOnlySupps((prev) => prev.filter((item) => item.key !== draft.key))}
                          style={{
                            fontSize: 12,
                            color: 'var(--color-danger)',
                            background: 'transparent',
                            border: 'none',
                            cursor: 'pointer',
                          }}
                        >
                          Remove
                        </button>
                      </div>
                      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 8 }}>
                        <Select
                          label="Suppression Type"
                          value={draft.listType}
                          onChange={(e) =>
                            setJobOnlySupps((prev) =>
                              prev.map((item) =>
                                item.key === draft.key
                                  ? { ...item, listType: e.target.value as 'EXISTING_CUSTOMER' | 'PRIOR_RESPONDER' }
                                  : item,
                              ),
                            )
                          }
                        >
                          <option value="EXISTING_CUSTOMER">EXISTING_CUSTOMER</option>
                          <option value="PRIOR_RESPONDER">PRIOR_RESPONDER</option>
                        </Select>
                        <Select
                          label="Source"
                          value={draft.sourceMode}
                          onChange={(e) =>
                            setJobOnlySupps((prev) =>
                              prev.map((item) =>
                                item.key === draft.key
                                  ? { ...item, sourceMode: e.target.value as 'database' | 'csv' | 'entries' }
                                  : item,
                              ),
                            )
                          }
                        >
                          <option value="database">Pull from LBG CRM RDS (Database)</option>
                          <option value="csv">Upload CSV File</option>
                          <option value="entries">Manual Entries</option>
                        </Select>
                      </div>
                      <Input
                        label="List Name"
                        value={draft.name}
                        onChange={(e) =>
                          setJobOnlySupps((prev) =>
                            prev.map((item) => (item.key === draft.key ? { ...item, name: e.target.value } : item)),
                          )
                        }
                      />
                      {draft.sourceMode === 'database' && (
                        <div style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>
                          Pulls matching <strong>{draft.listType}</strong> records for product{' '}
                          <strong>{productCode || 'ALL'}</strong> from LBG CRM RDS for this job only.
                        </div>
                      )}
                      {draft.sourceMode === 'csv' && (
                        <div className="mf-field">
                          <label className="mf-label">Suppression CSV (FIRST_NAME,LAST_NAME,ADDRESS_LINE_1,ZIP5)</label>
                          <input
                            type="file"
                            accept=".csv"
                            onChange={(e) => {
                              const picked = e.target.files?.[0] || null
                              setJobOnlySupps((prev) =>
                                prev.map((item) => (item.key === draft.key ? { ...item, file: picked } : item)),
                              )
                            }}
                          />
                        </div>
                      )}
                      {draft.sourceMode === 'entries' && (
                        <div className="mf-field">
                          <label className="mf-label">Entries (one per line: FIRST,LAST,ADDRESS,ZIP5)</label>
                          <textarea
                            className="mf-textarea"
                            rows={3}
                            placeholder="ELENA,REYES,4200 SUNSET BLVD STE 300,90028"
                            value={draft.entriesText}
                            onChange={(e) =>
                              setJobOnlySupps((prev) =>
                                prev.map((item) =>
                                  item.key === draft.key ? { ...item, entriesText: e.target.value } : item,
                                ),
                              )
                            }
                          />
                        </div>
                      )}
                    </div>
                  ))
                )}
              </div>
            </div>
            <FileDropzone file={file} onFileSelect={handleFilePicked} />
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
            {detectedHeaders.length > 0 && (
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
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                  <div style={{ fontSize: 12, fontWeight: 600 }}>
                    Auto-Map Suggestions ({Object.keys(suggestedMap).length}/{detectedHeaders.length} detected)
                  </div>
                  <div style={{ display: 'flex', gap: 6 }}>
                    <Button
                      type="button"
                      variant="secondary"
                      onClick={() => {
                        setVisualMap(suggestedMap)
                        setColMapJson(JSON.stringify(suggestedMap, null, 2))
                        notify('success', 'Applied auto-map suggestions to layout JSON')
                      }}
                    >
                      Auto-Map Suggested
                    </Button>
                    <Button
                      type="button"
                      variant="secondary"
                      onClick={() => {
                        setVisualMap({})
                      }}
                    >
                      Manual Config
                    </Button>
                  </div>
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
            )}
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
