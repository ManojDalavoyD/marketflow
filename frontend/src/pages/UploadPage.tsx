import { useEffect, useState, type FormEvent } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { apiRequest } from '../api/client'
import { Button, Card, Input, Select, StatusBadge, useToast } from '../components/ui'
import { WorkflowStepper } from '../components/WorkflowStepper'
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
  const [searchParams] = useSearchParams()
  const [partners, setPartners] = useState<PartnerItem[]>([])
  const [partnerId, setPartnerId] = useState(searchParams.get('partner_id') || '')
  const [readyFiles, setReadyFiles] = useState<
    Array<{ id: number; partner_id: number; file_name: string; configured_name?: string | null; expires_at?: string | null; campaign_code: string | null; row_count_preview: number; column_count: number; detected_headers: string[] }>
  >([])
  const [allReadyFiles, setAllReadyFiles] = useState<
    Array<{ id: number; partner_id: number; file_name: string; configured_name?: string | null; expires_at?: string | null; campaign_code: string | null; row_count_preview: number; column_count: number; detected_headers: string[] }>
  >([])
  const [runMode, setRunMode] = useState<'single' | 'batch'>('single')
  const [batchSelectedIds, setBatchSelectedIds] = useState<number[]>([])
  const [batchResult, setBatchResult] = useState<{
    elapsed_seconds: number
    count: number
    runs: Array<{ id: number; partner_id: number; file_name: string; status: string; total_in: number; total_mailable: number; total_rejected: number }>
  } | null>(null)
  const [selectedIntakeId, setSelectedIntakeId] = useState(searchParams.get('intake_id') || '')
  interface PipelineNodeSummary {
    widget_key: string
    enabled: boolean
    settings_override?: Record<string, unknown>
  }
  const [partnerPipelines, setPartnerPipelines] = useState<
    Array<{ id: number; name: string; version: number; status: string; activeCount: number; nodes_json: PipelineNodeSummary[] }>
  >([])
  const [selectedPipelineId, setSelectedPipelineId] = useState('')
  const [layouts, setLayouts] = useState<LayoutItem[]>([])
  const [layoutsLoading, setLayoutsLoading] = useState(true)
  const [loadingReady, setLoadingReady] = useState(true)
  const [ruleSets, setRuleSets] = useState<RuleSetItem[]>([])
  const [suppLists, setSuppLists] = useState<SuppressionListItem[]>([])
  const [campaigns, setCampaigns] = useState<
    Array<{ id: number; partner_id?: number | null; campaign_code: string; name: string; product_code: string; remaining_volume: number | null; status: string }>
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
  const [overrideForJob, setOverrideForJob] = useState(false)
  const [selectedActiveSuppIds, setSelectedActiveSuppIds] = useState<number[]>([])
  const [jobOnlySupps, setJobOnlySupps] = useState<JobOnlySuppDraft[]>([])
  const [uploading, setUploading] = useState(false)

  useEffect(() => {
    apiRequest<PartnerItem[]>('/api/v1/partners').then((list) => {
      setPartners(list)
      if (!partnerId && list.length > 0) setPartnerId(String(list[0].id))
    })
    apiRequest<
      Array<{ id: number; partner_id: number; file_name: string; campaign_code: string | null; row_count_preview: number; column_count: number; detected_headers: string[] }>
    >('/api/v1/intake/ready')
      .then(setAllReadyFiles)
      .catch(() => setAllReadyFiles([]))
    apiRequest<RuleSetItem[]>('/api/v1/rules/rule-sets')
      .then((rs) => setRuleSets(rs.filter((r) => r.status === 'ACTIVE')))
      .catch(() => setRuleSets([]))
    apiRequest<SuppressionListItem[]>('/api/v1/suppression/lists')
      .then((sl) => setSuppLists(sl.filter((s) => s.status === 'ACTIVE')))
      .catch(() => setSuppLists([]))
    apiRequest<
      Array<{ id: number; partner_id?: number | null; campaign_code: string; name: string; product_code: string; remaining_volume: number | null; status: string }>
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

    apiRequest<Array<{ id: number; name: string; version: number; status: string; nodes_json: PipelineNodeSummary[] }>>(
      `/api/v1/pipelines?partner_id=${partnerId}`,
    )
      .then((pipes) => {
        if (cancelled) return
        const mapped = pipes.map((p) => ({
          id: p.id,
          name: p.name,
          version: p.version,
          status: p.status,
          activeCount: (p.nodes_json || []).filter((n) => n.enabled).length,
          nodes_json: p.nodes_json || [],
        }))
        setPartnerPipelines(mapped)
        setSelectedPipelineId('')
        const pub = mapped.find((p) => p.status === 'PUBLISHED') || mapped[0]
        if (pub) applyPipelineDefaults(pub.nodes_json)
      })
      .catch(() => {
        if (!cancelled) {
          setPartnerPipelines([])
          setSelectedPipelineId('')
        }
      })

    const partnerCampaigns = campaigns.filter(
    (c) => !partnerId || c.partner_id === Number(partnerId) || c.partner_id == null,
  )

  useEffect(() => {
    if (!partnerId) return
    const first = campaigns.find((c) => c.partner_id === Number(partnerId))
    if (selectedCampaignId) {
      const stillValid = campaigns.some(
        (c) => String(c.id) === selectedCampaignId && (c.partner_id === Number(partnerId) || c.partner_id == null),
      )
      if (!stillValid) {
        setSelectedCampaignId(first ? String(first.id) : '')
        if (first) {
          setCampaignCode(first.campaign_code)
          setProductCode(first.product_code)
        }
      }
    } else if (first && !searchParams.get('intake_id')) {
      setSelectedCampaignId(String(first.id))
      setCampaignCode(first.campaign_code)
      setProductCode(first.product_code)
    }
  }, [partnerId, campaigns])

  return () => {
      cancelled = true
    }
  }, [partnerId])

  function applyPipelineDefaults(nodesJson: PipelineNodeSummary[]) {
    const byKey = new Map(nodesJson.map((n) => [n.widget_key, n]))
    const cs = byKey.get('client_suppression')
    if (cs) {
      const cfg = cs.settings_override || {}
      setSuppressExisting(cs.enabled && cfg.suppress_existing_customers !== false)
      setSuppressPrior(cs.enabled && cfg.suppress_prior_responders !== false)
    }
    const ded = byKey.get('deduplication')
    if (ded && ded.settings_override) {
      const cfg = ded.settings_override
      if (cfg.match_key_preset === 'strict' || cfg.match_key_preset === 'standard' || cfg.match_key_preset === 'relaxed') {
        setMatchKeyPreset(cfg.match_key_preset)
      }
      if (cfg.dedupe_level === 'household' || cfg.dedupe_level === 'individual') {
        setDedupeLevel(cfg.dedupe_level)
      } else if (typeof cfg.household_mode === 'boolean') {
        setDedupeLevel(cfg.household_mode ? 'household' : 'individual')
      }
      if (
        cfg.survivorship === 'most_recent_then_most_complete' ||
        cfg.survivorship === 'most_complete' ||
        cfg.survivorship === 'highest_propensity'
      ) {
        setSurvivorship(cfg.survivorship)
      }
    }
    const ncoa = byKey.get('post_hygiene_audit')
    if (ncoa?.settings_override?.ncoa_window_months != null) {
      setNcoaWindow(String(ncoa.settings_override.ncoa_window_months))
    }
    const hyg = byKey.get('address_hygiene')
    if (typeof hyg?.settings_override?.reject_missing_unit === 'boolean') {
      setRejectMissingUnit(hyg.settings_override.reject_missing_unit)
    }
    const sel = byKey.get('selection')
    if (sel?.settings_override?.max_mail_quantity != null && sel.settings_override.max_mail_quantity !== '') {
      setMaxMailQty(String(sel.settings_override.max_mail_quantity))
    } else {
      setMaxMailQty('')
    }
  }

  function selectIntakeFile(picked: { id: number; campaign_code: string | null; detected_headers: string[] }) {
    setSelectedIntakeId(String(picked.id))
    if (picked.campaign_code) {
      setCampaignCode(picked.campaign_code)
      const matched = campaigns.find((c) => c.campaign_code === picked.campaign_code)
      if (matched) {
        setSelectedCampaignId(String(matched.id))
        setProductCode(matched.product_code)
      }
    }
  }

  useEffect(() => {
    if (!partnerId) return
    setLoadingReady(true)
    apiRequest<
      Array<{ id: number; partner_id: number; file_name: string; campaign_code: string | null; row_count_preview: number; column_count: number; detected_headers: string[] }>
    >(`/api/v1/intake/ready?partner_id=${partnerId}`)
      .then((files) => {
        setReadyFiles(files)
        const paramId = searchParams.get('intake_id')
        const chosen =
          (paramId && files.find((f) => String(f.id) === paramId)) ||
          files.find((f) => String(f.id) === selectedIntakeId) ||
          files[0]
        if (chosen) {
          selectIntakeFile(chosen)
        } else {
          setSelectedIntakeId('')
        }
      })
      .catch(() => setReadyFiles([]))
      .finally(() => setLoadingReady(false))
  }, [partnerId])

  const batchHasActiveRuns = Boolean(
    batchResult?.runs.some((r) => r.status === 'RUNNING' || r.status === 'PENDING'),
  )

  useEffect(() => {
    if (!batchHasActiveRuns || !batchResult) return
    const timer = window.setInterval(async () => {
      try {
        const updated = await Promise.all(
          batchResult.runs.map((r) =>
            apiRequest<{
              id: number
              partner_id: number
              file_name: string
              status: string
              total_in: number
              total_mailable: number
              total_rejected: number
            }>(`/api/v1/runs/${r.id}`).catch(() => r),
          ),
        )
        setBatchResult((prev) => (prev ? { ...prev, runs: updated } : prev))
      } catch {
        // Ignore transient poll errors
      }
    }, 2500)
    const partnerCampaigns = campaigns.filter(
    (c) => !partnerId || c.partner_id === Number(partnerId) || c.partner_id == null,
  )

  useEffect(() => {
    if (!partnerId) return
    const first = campaigns.find((c) => c.partner_id === Number(partnerId))
    if (selectedCampaignId) {
      const stillValid = campaigns.some(
        (c) => String(c.id) === selectedCampaignId && (c.partner_id === Number(partnerId) || c.partner_id == null),
      )
      if (!stillValid) {
        setSelectedCampaignId(first ? String(first.id) : '')
        if (first) {
          setCampaignCode(first.campaign_code)
          setProductCode(first.product_code)
        }
      }
    } else if (first && !searchParams.get('intake_id')) {
      setSelectedCampaignId(String(first.id))
      setCampaignCode(first.campaign_code)
      setProductCode(first.product_code)
    }
  }, [partnerId, campaigns])

  return () => window.clearInterval(timer)
  }, [batchHasActiveRuns, batchResult])

  async function handleUpload(e: FormEvent) {
    e.preventDefault()
    if (!selectedIntakeId || !partnerId) {
      notify('error', 'Select a partner and an intake-ready file (stage a file in File Intake first).')
      return
    }
    setUploading(true)
    try {
      const fd = new FormData()
      fd.append('intake_check_id', selectedIntakeId)
      fd.append('partner_id', partnerId)
      fd.append('campaign_code', campaignCode)
      fd.append('product_code', productCode)
      fd.append('received_date', receivedDate)
      fd.append('suppress_existing_customers', String(suppressExisting))
      fd.append('suppress_prior_responders', String(suppressPrior))
      if (selectedPipelineId) {
        fd.append('pipeline_id', selectedPipelineId)
      }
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
      const run = await apiRequest<{ id: number; status: string }>('/api/v1/runs/from-intake', {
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

  async function handleBatchLaunch() {
    if (batchSelectedIds.length === 0) {
      notify('error', 'Select at least one staged intake-ready file for parallel execution')
      return
    }
    setUploading(true)
    setBatchResult(null)
    try {
      const fd = new FormData()
      fd.append('intake_check_ids_json', JSON.stringify(batchSelectedIds))
      fd.append('campaign_code', campaignCode)
      fd.append('product_code', productCode)
      fd.append('received_date', receivedDate)
      fd.append('suppress_existing_customers', String(suppressExisting))
      fd.append('suppress_prior_responders', String(suppressPrior))
      if (selectedPipelineId) {
        fd.append('pipeline_id', selectedPipelineId)
      }
      if (ruleMode === 'existing' && selectedRuleSetId) {
        fd.append('rule_set_id', selectedRuleSetId)
      }
      const res = await apiRequest<{
        elapsed_seconds: number
        count: number
        runs: Array<{ id: number; partner_id: number; file_name: string; status: string; total_in: number; total_mailable: number; total_rejected: number }>
      }>('/api/v1/runs/batch-from-intake', { method: 'POST', body: fd })
      setBatchResult(res)
      const stillRunning = res.runs.some((r) => r.status === 'RUNNING' || r.status === 'PENDING')
      notify(
        'success',
        stillRunning
          ? `Launched ${res.count} parallel jobs in background — tracking live status`
          : `Executed ${res.count} parallel jobs in ${res.elapsed_seconds}s`,
      )
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Parallel batch launch failed')
    } finally {
      setUploading(false)
    }
  }

  const partnerCampaigns = campaigns.filter(
    (c) => !partnerId || c.partner_id === Number(partnerId) || c.partner_id == null,
  )

  useEffect(() => {
    if (!partnerId) return
    const first = campaigns.find((c) => c.partner_id === Number(partnerId))
    if (selectedCampaignId) {
      const stillValid = campaigns.some(
        (c) => String(c.id) === selectedCampaignId && (c.partner_id === Number(partnerId) || c.partner_id == null),
      )
      if (!stillValid) {
        setSelectedCampaignId(first ? String(first.id) : '')
        if (first) {
          setCampaignCode(first.campaign_code)
          setProductCode(first.product_code)
        }
      }
    } else if (first && !searchParams.get('intake_id')) {
      setSelectedCampaignId(String(first.id))
      setCampaignCode(first.campaign_code)
      setProductCode(first.product_code)
    }
  }, [partnerId, campaigns])

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 12 }}>
        <div>
          <h1>Create Campaign Job</h1>
          <p style={{ color: 'var(--color-text-secondary)', fontSize: 13, marginTop: 4 }}>
            Run a single staged intake file or launch multiple jobs in parallel across partners
          </p>
        </div>
        <div style={{ display: 'flex', gap: 8 }}>
          <Button
            type="button"
            variant={runMode === 'single' ? 'primary' : 'secondary'}
            onClick={() => setRunMode('single')}
          >
            Single Job
          </Button>
          <Button
            type="button"
            variant={runMode === 'batch' ? 'primary' : 'secondary'}
            onClick={() => setRunMode('batch')}
          >
            Parallel Batch ({allReadyFiles.length} Ready)
          </Button>
        </div>
      </div>

      <WorkflowStepper
        currentStep={4}
        purpose="Pick a Partner Bank, select a validated file from File Intake, verify Auto-Map column mappings if needed, and launch a Single Job or Parallel Batch. Every job executes that partner's active Pipeline Designer flowchart."
      />

      {runMode === 'batch' && (
        <Card title="Parallel Batch Execution (Multi-Job Concurrent Runner)">
          <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
            <p style={{ fontSize: 13, color: 'var(--color-text-secondary)' }}>
              Select multiple staged intake-ready files (same or different partner banks) and execute them concurrently using each partner&apos;s published pipeline flowchart.
            </p>
            {allReadyFiles.length === 0 ? (
              <div style={{ fontSize: 13, color: 'var(--color-text-secondary)' }}>
                No staged intake files available yet. Go to <strong>File Intake</strong> to validate files first.
              </div>
            ) : (
              <div className="mf-table-wrap">
                <table className="mf-table">
                  <thead>
                    <tr>
                      <th>Select</th>
                      <th>Intake #</th>
                      <th>Partner</th>
                      <th>File</th>
                      <th>Campaign</th>
                      <th>Rows</th>
                    </tr>
                  </thead>
                  <tbody>
                    {allReadyFiles.map((rf) => {
                      const checked = batchSelectedIds.includes(rf.id)
                      const pName = partners.find((p) => p.id === rf.partner_id)?.code || `#${rf.partner_id}`
                      const partnerCampaigns = campaigns.filter(
    (c) => !partnerId || c.partner_id === Number(partnerId) || c.partner_id == null,
  )

  useEffect(() => {
    if (!partnerId) return
    const first = campaigns.find((c) => c.partner_id === Number(partnerId))
    if (selectedCampaignId) {
      const stillValid = campaigns.some(
        (c) => String(c.id) === selectedCampaignId && (c.partner_id === Number(partnerId) || c.partner_id == null),
      )
      if (!stillValid) {
        setSelectedCampaignId(first ? String(first.id) : '')
        if (first) {
          setCampaignCode(first.campaign_code)
          setProductCode(first.product_code)
        }
      }
    } else if (first && !searchParams.get('intake_id')) {
      setSelectedCampaignId(String(first.id))
      setCampaignCode(first.campaign_code)
      setProductCode(first.product_code)
    }
  }, [partnerId, campaigns])

  return (
                        <tr key={rf.id}>
                          <td>
                            <input
                              type="checkbox"
                              checked={checked}
                              onChange={() =>
                                setBatchSelectedIds((prev) =>
                                  checked ? prev.filter((x) => x !== rf.id) : [...prev, rf.id],
                                )
                              }
                            />
                          </td>
                          <td>#{rf.id}</td>
                          <td style={{ fontWeight: 600 }}>{pName}</td>
                          <td>{rf.file_name}</td>
                          <td>{rf.campaign_code || campaignCode}</td>
                          <td>{rf.row_count_preview.toLocaleString()}</td>
                        </tr>
                      )
                    })}
                  </tbody>
                </table>
              </div>
            )}
            <div style={{ display: 'flex', gap: 10 }}>
              <Button
                type="button"
                variant="secondary"
                onClick={() => setBatchSelectedIds(allReadyFiles.map((f) => f.id))}
                disabled={allReadyFiles.length === 0}
              >
                Select All ({allReadyFiles.length})
              </Button>
              <Button
                type="button"
                loading={uploading}
                disabled={batchSelectedIds.length === 0}
                onClick={handleBatchLaunch}
              >
                Launch {batchSelectedIds.length} Parallel Jobs
              </Button>
            </div>

            {batchResult && (
              <div style={{ marginTop: 8 }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 10, marginBottom: 8, flexWrap: 'wrap' }}>
                  <div style={{ fontWeight: 700, fontSize: 14 }}>
                    {batchResult.runs.some((r) => r.status === 'RUNNING' || r.status === 'PENDING')
                      ? `Running ${batchResult.count} parallel jobs in background (live status updating)...`
                      : `Completed ${batchResult.count} parallel jobs`}
                  </div>
                  <Button size="sm" variant="secondary" onClick={() => navigate('/')}>
                    Open Jobs Overview →
                  </Button>
                </div>
                <div className="mf-table-wrap">
                  <table className="mf-table">
                    <thead>
                      <tr>
                        <th>Job #</th>
                        <th>File</th>
                        <th>Status</th>
                        <th>In</th>
                        <th>Mailable</th>
                        <th>Rejected</th>
                        <th>Action</th>
                      </tr>
                    </thead>
                    <tbody>
                      {batchResult.runs.map((r) => (
                        <tr key={r.id}>
                          <td style={{ fontWeight: 700 }}>#{r.id}</td>
                          <td>{r.file_name}</td>
                          <td><StatusBadge status={r.status} /></td>
                          <td>{r.total_in.toLocaleString()}</td>
                          <td style={{ color: 'var(--color-success)', fontWeight: 600 }}>{r.total_mailable.toLocaleString()}</td>
                          <td style={{ color: 'var(--color-danger)', fontWeight: 600 }}>{r.total_rejected.toLocaleString()}</td>
                          <td>
                            <Button size="sm" variant="secondary" onClick={() => navigate(`/runs/${r.id}`)}>
                              Inspect Job →
                            </Button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </div>
        </Card>
      )}

      {runMode === 'single' && (
      <form onSubmit={handleUpload} style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(400px, 1fr))', gap: 24, alignItems: 'start' }}>
        <Card title="1. Job Setup: Partner, File &amp; Pipeline">
          <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
            <Select label="Partner" value={partnerId} onChange={(e) => setPartnerId(e.target.value)} required>
              {partners.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} ({p.code})
                </option>
              ))}
            </Select>
            {!layoutsLoading && partnerId && !layouts.some((l) => l.is_active) ? (
              <div
                style={{
                  padding: '10px 12px',
                  borderRadius: 8,
                  border: '1px solid #f59e0b',
                  backgroundColor: '#fffbeb',
                  color: '#92400e',
                  fontSize: 12,
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  gap: 8,
                  flexWrap: 'wrap',
                }}
              >
                <span>
                  <strong>Missing Active Layout:</strong> Map columns in File Intake before running.
                </span>
                <Button type="button" size="sm" variant="secondary" onClick={() => navigate('/intake')}>
                  Map in File Intake →
                </Button>
              </div>
            ) : (
              partnerId && (
                <div style={{ fontSize: 12, color: 'var(--color-text-secondary)', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <span>
                    Active Layout: <strong>{layouts.find((l) => l.is_active)?.name || 'Default'}</strong>
                  </span>
                  <button
                    type="button"
                    onClick={() => navigate('/intake')}
                    style={{ border: 'none', background: 'transparent', color: 'var(--color-primary)', cursor: 'pointer', fontSize: 12, fontWeight: 600 }}
                  >
                    Edit Layout in File Intake →
                  </button>
                </div>
              )
            )}

            {loadingReady ? (
              <div style={{ fontSize: 12, color: 'var(--color-text-secondary)', padding: '8px 0' }}>
                Checking staged intake-ready files...
              </div>
            ) : readyFiles.length === 0 ? (
              <div
                style={{
                  padding: 14,
                  borderRadius: 8,
                  border: '1px solid var(--color-warning)',
                  backgroundColor: 'var(--color-warning-bg)',
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  gap: 12,
                  flexWrap: 'wrap',
                }}
              >
                <div style={{ fontSize: 12 }}>
                  No intake-ready files staged for this partner yet. Validate &amp; map a file in <strong>File Intake</strong> first.
                </div>
                <Button type="button" size="sm" onClick={() => navigate('/intake')}>
                  Go to File Intake →
                </Button>
              </div>
            ) : (
              <Select
                label="Staged Intake-Ready File *"
                value={selectedIntakeId}
                onChange={(e) => {
                  const picked = readyFiles.find((f) => String(f.id) === e.target.value)
                  if (picked) {
                    selectIntakeFile(picked)
                  } else {
                    setSelectedIntakeId(e.target.value)
                  }
                }}
                required
              >
                {readyFiles.map((rf) => (
                  <option key={rf.id} value={rf.id}>
                    #{rf.id} — {rf.configured_name || rf.file_name} ({rf.row_count_preview.toLocaleString()} rows, {rf.column_count} cols
                    {rf.campaign_code ? `, ${rf.campaign_code}` : ''}
                    {rf.expires_at ? `, exp ${new Date(rf.expires_at).toLocaleString()}` : ''})
                  </option>
                ))}
              </Select>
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
              {partnerCampaigns.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.campaign_code} — {c.name} ({c.product_code}
                  {c.remaining_volume !== null ? `, ${c.remaining_volume.toLocaleString()} left` : ''})
                </option>
              ))}
            </Select>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 10 }}>
              <Input label="Campaign Code" value={campaignCode} onChange={(e) => setCampaignCode(e.target.value)} required />
              <Input label="Product Code" value={productCode} onChange={(e) => setProductCode(e.target.value)} required />
              <Input label="Received Date" type="date" value={receivedDate} onChange={(e) => setReceivedDate(e.target.value)} required />
            </div>

            <div
              style={{
                padding: 12,
                borderRadius: 8,
                border: '1px solid var(--color-border)',
                backgroundColor: 'var(--color-bg)',
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'flex-end',
                gap: 12,
                flexWrap: 'wrap',
              }}
            >
              <div style={{ flex: 1, minWidth: 220 }}>
                <Select
                  label="Partner Pipeline Flowchart"
                  value={selectedPipelineId}
                  onChange={(e) => {
                    const nextId = e.target.value
                    setSelectedPipelineId(nextId)
                    const chosenPipe =
                      partnerPipelines.find((p) => String(p.id) === nextId) ||
                      partnerPipelines.find((p) => p.status === 'PUBLISHED') ||
                      partnerPipelines[0]
                    if (chosenPipe) applyPipelineDefaults(chosenPipe.nodes_json)
                  }}
                >
                  <option value="">
                    {(() => {
                      const pub = partnerPipelines.find((p) => p.status === 'PUBLISHED')
                      return pub
                        ? `Auto (Active: ${pub.name} v${pub.version} · ${pub.activeCount} widgets)`
                        : 'Auto (Default 7-Stage Pipeline)'
                    })()}
                  </option>
                  {partnerPipelines.map((p) => (
                    <option key={p.id} value={p.id}>
                      #{p.id} · {p.name} (v{p.version} · {p.status} · {p.activeCount} widgets)
                    </option>
                  ))}
                </Select>
              </div>
              <Button type="button" size="sm" variant="secondary" onClick={() => navigate('/pipeline-designer')}>
                Customize Flowchart
              </Button>
            </div>

            {(() => {
              const effPipe =
                partnerPipelines.find((p) => String(p.id) === selectedPipelineId) ||
                partnerPipelines.find((p) => p.status === 'PUBLISHED') ||
                partnerPipelines[0]
              if (!effPipe) return null
              const activeNodes = effPipe.nodes_json.filter((n) => n.enabled)
              const skippedNodes = effPipe.nodes_json.filter((n) => !n.enabled)
              const partnerCampaigns = campaigns.filter(
    (c) => !partnerId || c.partner_id === Number(partnerId) || c.partner_id == null,
  )

  useEffect(() => {
    if (!partnerId) return
    const first = campaigns.find((c) => c.partner_id === Number(partnerId))
    if (selectedCampaignId) {
      const stillValid = campaigns.some(
        (c) => String(c.id) === selectedCampaignId && (c.partner_id === Number(partnerId) || c.partner_id == null),
      )
      if (!stillValid) {
        setSelectedCampaignId(first ? String(first.id) : '')
        if (first) {
          setCampaignCode(first.campaign_code)
          setProductCode(first.product_code)
        }
      }
    } else if (first && !searchParams.get('intake_id')) {
      setSelectedCampaignId(String(first.id))
      setCampaignCode(first.campaign_code)
      setProductCode(first.product_code)
    }
  }, [partnerId, campaigns])

  return (
                <div
                  style={{
                    padding: '10px 12px',
                    borderRadius: 8,
                    border: '1px solid #BFDBFE',
                    backgroundColor: '#EFF6FF',
                    fontSize: 12,
                    color: '#1E3A8A',
                    display: 'flex',
                    flexDirection: 'column',
                    gap: 4,
                  }}
                >
                  <div>
                    <strong>Active Flowchart ({effPipe.name} v{effPipe.version}):</strong>{' '}
                    {activeNodes.length} enabled step(s)
                    {skippedNodes.length > 0 && (
                      <span style={{ color: '#92400E', marginLeft: 6 }}>
                        · Skipped: {skippedNodes.map((s) => s.widget_key).join(', ')}
                      </span>
                    )}
                  </div>
                  <div style={{ fontSize: 11, color: '#1E40AF' }}>
                    Pipeline defaults are synced to the right. Any Rule Set or Suppression edits apply <strong>only to this run</strong>.
                  </div>
                </div>
              )
            })()}

            <Button type="submit" loading={uploading} disabled={readyFiles.length === 0}>
              Run MarketFlow Pipeline
            </Button>
          </div>
        </Card>

        <Card title="2. Pipeline Rules &amp; Suppression">
          <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            <div
              style={{
                padding: '10px 12px',
                borderRadius: 8,
                border: '1px solid var(--color-border)',
                backgroundColor: '#F8FAFC',
                fontSize: 12,
                display: 'flex',
                flexDirection: 'column',
                gap: 4,
              }}
            >
              <div>
                <strong>Inherited from Pipeline:</strong>
              </div>
              <div style={{ color: 'var(--color-text-secondary)' }}>
                RuleSet: <strong>{ruleMode === 'new' ? `Temp Override (${jobRuleName})` : selectedRuleSetId ? `RuleSet #${selectedRuleSetId}` : 'Partner / Global Active'}</strong> ·
                Dedupe: <strong>{dedupeLevel} ({matchKeyPreset})</strong> ·
                NCOA: <strong>{ncoaWindow}m</strong>
              </div>
              <div style={{ color: 'var(--color-text-secondary)' }}>
                Global Compliance (DNM &amp; Deceased): <strong>ON</strong> ·
                Existing Customers: <strong>{suppressExisting ? 'ON' : 'OFF'}</strong> ·
                Prior Responders: <strong>{suppressPrior ? 'ON' : 'OFF'}</strong>
              </div>
            </div>

            <label
              style={{
                fontSize: 13,
                fontWeight: 600,
                display: 'flex',
                alignItems: 'center',
                gap: 8,
                cursor: 'pointer',
                padding: '8px 10px',
                borderRadius: 6,
                border: '1px solid #CBD5E1',
                backgroundColor: overrideForJob ? '#EFF6FF' : '#FFFFFF',
              }}
            >
              <input
                type="checkbox"
                checked={overrideForJob}
                onChange={(e) => {
                  const checked = e.target.checked
                  setOverrideForJob(checked)
                  if (!checked) {
                    setRuleMode('existing')
                    setSelectedRuleSetId('')
                    setSelectedActiveSuppIds([])
                    setJobOnlySupps([])
                  }
                }}
              />
              Override rules &amp; suppression for this run?
            </label>

            {overrideForJob && (
            <>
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
                      #{r.id} · {r.name} (v{r.version}) [{r.status}]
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
                        const partnerCampaigns = campaigns.filter(
    (c) => !partnerId || c.partner_id === Number(partnerId) || c.partner_id == null,
  )

  useEffect(() => {
    if (!partnerId) return
    const first = campaigns.find((c) => c.partner_id === Number(partnerId))
    if (selectedCampaignId) {
      const stillValid = campaigns.some(
        (c) => String(c.id) === selectedCampaignId && (c.partner_id === Number(partnerId) || c.partner_id == null),
      )
      if (!stillValid) {
        setSelectedCampaignId(first ? String(first.id) : '')
        if (first) {
          setCampaignCode(first.campaign_code)
          setProductCode(first.product_code)
        }
      }
    } else if (first && !searchParams.get('intake_id')) {
      setSelectedCampaignId(String(first.id))
      setCampaignCode(first.campaign_code)
      setProductCode(first.product_code)
    }
  }, [partnerId, campaigns])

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
            </>
            )}
          </div>
        </Card>
      </form>
      )}
    </div>
  )
}
