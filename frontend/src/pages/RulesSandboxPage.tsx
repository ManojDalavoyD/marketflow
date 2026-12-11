import { useEffect, useState, type FormEvent } from 'react'
import { apiRequest } from '../api/client'
import { Button, Card, EmptyState, Input, Select, StatusBadge, useToast } from '../components/ui'

interface RuleSetItem {
  id: number
  version: number
  name: string
  partner_id: number | null
  effective_from: string
  status: string
  tolerances: Array<{ step_name: string; metric_name: string; warn_pct: number; stop_pct: number }>
}

interface SandboxResult {
  run_id: number
  baseline_mailable: number
  sandbox_mailable: number
  mailable_delta: number
  sandbox_would_pause: boolean
  sandbox_steps: Array<{ step_name: string; in_count: number; rejected_count: number; tolerance_status: string }>
}

interface JobOption {
  id: number
  partner_id: number
  campaign_code: string
  file_name: string
  total_in: number
  total_mailable: number
  status: string
}

export function RulesSandboxPage() {
  const { notify } = useToast()
  const today = new Date().toLocaleDateString('en-CA')
  const [ruleSets, setRuleSets] = useState<RuleSetItem[]>([])
  const [partners, setPartners] = useState<Array<{ id: number; code: string; name: string }>>([])
  const [jobs, setJobs] = useState<JobOption[]>([])
  const [partnerId, setPartnerId] = useState('')
  const [name, setName] = useState('Standard Rules v2')
  const [effectiveFrom, setEffectiveFrom] = useState(today)
  const [dedupeLevel, setDedupeLevel] = useState<'household' | 'individual'>('household')
  const [matchKeyPreset, setMatchKeyPreset] = useState<'strict' | 'standard' | 'relaxed'>('strict')
  const [survivorship, setSurvivorship] = useState<'most_recent_then_most_complete' | 'most_complete' | 'highest_propensity'>('most_recent_then_most_complete')
  const [ncoaWindow, setNcoaWindow] = useState('48')
  const [rejectMissingUnit, setRejectMissingUnit] = useState(false)
  const [stopPct, setStopPct] = useState('8.0')
  const [sandboxRunId, setSandboxRunId] = useState('')
  const [sandboxQtyCap, setSandboxQtyCap] = useState('1')
  const [sandboxResult, setSandboxResult] = useState<SandboxResult | null>(null)

  function load() {
    apiRequest<RuleSetItem[]>('/api/v1/rules/rule-sets').then(setRuleSets)
    apiRequest<Array<{ id: number; code: string; name: string }>>('/api/v1/partners')
      .then(setPartners)
      .catch(() => setPartners([]))
    apiRequest<JobOption[]>('/api/v1/runs')
      .then((data) => {
        setJobs(data)
        if (data.length > 0 && !sandboxRunId) {
          setSandboxRunId(String(data[0].id))
        }
      })
      .catch(() => setJobs([]))
  }

  useEffect(load, [])

  async function createRules(e: FormEvent) {
    e.preventDefault()
    try {
      await apiRequest('/api/v1/rules/rule-sets', {
        method: 'POST',
        body: JSON.stringify({
          name,
          partner_id: partnerId ? Number(partnerId) : null,
          effective_from: effectiveFrom,
          config: {
            deduplication: {
              level: dedupeLevel,
              match_key_preset: matchKeyPreset,
              survivorship,
            },
            postal: {
              ncoa_move_window_months: Number(ncoaWindow),
              reject_missing_unit: rejectMissingUnit,
            },
          },
          tolerances: [
            { step_name: 'postal_cass', metric_name: 'not_deliverable_pct', warn_pct: 5.0, stop_pct: Number(stopPct) },
          ],
          submit_for_approval: true,
        }),
      })
      notify('success', 'Draft RuleSet submitted for maker-checker approval')
      load()
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Failed to create RuleSet')
    }
  }

  async function runSandbox(e: FormEvent) {
    e.preventDefault()
    try {
      const res = await apiRequest<SandboxResult>('/api/v1/rules/sandbox', {
        method: 'POST',
        body: JSON.stringify({
          run_id: Number(sandboxRunId),
          draft_config: { selection: { max_mail_quantity: Number(sandboxQtyCap) } },
        }),
      })
      setSandboxResult(res)
      notify('info', 'Sandbox dry-run completed (no production data modified)')
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Sandbox failed')
    }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>
      <div>
        <h1>Business Rules, Tolerances & Sandbox</h1>
        <p style={{ color: 'var(--color-text-secondary)', fontSize: 13, marginTop: 4 }}>
          Versioned, effective-dated rules & thresholds with dry-run what-if testing before go-live
        </p>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(360px, 1fr))', gap: 24 }}>
        <Card title="Create RuleSet & Tolerance Version">
          <form onSubmit={createRules} style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            <Input label="RuleSet Name" value={name} onChange={(e) => setName(e.target.value)} required />
            <Select label="Partner Scope" value={partnerId} onChange={(e) => setPartnerId(e.target.value)}>
              <option value="">Global (All Partners)</option>
              {partners.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} ({p.code})
                </option>
              ))}
            </Select>
            <Input
              label="Effective From (past dates disabled for audit integrity)"
              type="date"
              min={today}
              value={effectiveFrom}
              onChange={(e) => setEffectiveFrom(e.target.value)}
              required
            />
            <Select
              label="Deduplication Mode"
              value={dedupeLevel}
              onChange={(e) => setDedupeLevel(e.target.value as 'household' | 'individual')}
            >
              <option value="household">Household (1 mail per roof / address)</option>
              <option value="individual">Individual (exact person only)</option>
            </Select>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10 }}>
              <Select
                label="Match Key Preset"
                value={matchKeyPreset}
                onChange={(e) => setMatchKeyPreset(e.target.value as 'strict' | 'standard' | 'relaxed')}
              >
                <option value="strict">Strict (Name + Address + ZIP9)</option>
                <option value="standard">Standard (Name + Address + ZIP5)</option>
                <option value="relaxed">Relaxed (Last + First Initial + ZIP5)</option>
              </Select>
              <Select
                label="Household Winner (Survivorship)"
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
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 10, alignItems: 'center' }}>
              <Select
                label="NCOA Lookback Window"
                value={ncoaWindow}
                onChange={(e) => setNcoaWindow(e.target.value)}
              >
                <option value="18">18 months (Strict)</option>
                <option value="24">24 months</option>
                <option value="36">36 months</option>
                <option value="48">48 months (USPS Default)</option>
              </Select>
              <label style={{ fontSize: 12, display: 'flex', alignItems: 'center', gap: 8, cursor: 'pointer', marginTop: 18 }}>
                <input
                  type="checkbox"
                  checked={rejectMissingUnit}
                  onChange={(e) => setRejectMissingUnit(e.target.checked)}
                />
                Reject missing Apt / Suite (DPV)
              </label>
            </div>
            <Input label="CASS Not-Deliverable Stop % (warn=5%)" type="number" step="0.5" value={stopPct} onChange={(e) => setStopPct(e.target.value)} required />
            <Button type="submit">Submit for Approval</Button>
          </form>
        </Card>

        <Card title="Rules Sandbox (Dry-Run Comparison)">
          <form onSubmit={runSandbox} style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            <Select
              label="Baseline Job"
              value={sandboxRunId}
              onChange={(e) => setSandboxRunId(e.target.value)}
              required
            >
              {jobs.length === 0 ? (
                <option value="">No jobs available yet</option>
              ) : (
                jobs.map((j) => {
                  const p = partners.find((pt) => pt.id === j.partner_id)
                  const pLabel = p ? p.code : `Partner #${j.partner_id}`
                  return (
                    <option key={j.id} value={j.id}>
                      Job #{j.id} · {pLabel} · {j.campaign_code} ({j.total_in} in → {j.total_mailable} mailable)
                    </option>
                  )
                })
              )}
            </Select>
            <Input label="Test Mail Quantity Cap" type="number" value={sandboxQtyCap} onChange={(e) => setSandboxQtyCap(e.target.value)} required />
            <Button type="submit" variant="secondary" disabled={!sandboxRunId}>Run What-If Sandbox</Button>
          </form>

          {sandboxResult && (
            <div style={{ marginTop: 16, padding: 12, backgroundColor: '#f8fafc', borderRadius: 8, fontSize: 13 }}>
              <div><strong>Baseline Mailable:</strong> {sandboxResult.baseline_mailable}</div>
              <div><strong>Sandbox Mailable:</strong> {sandboxResult.sandbox_mailable} (Delta: {sandboxResult.mailable_delta})</div>
              <div><strong>Would Pause:</strong> {sandboxResult.sandbox_would_pause ? 'Yes' : 'No'}</div>
            </div>
          )}
        </Card>
      </div>

      <Card title="Versioned RuleSets">
        {ruleSets.length === 0 ? (
          <EmptyState title="No rule sets" description="Create your first versioned rule set above." />
        ) : (
          <div className="mf-table-wrap">
            <table className="mf-table">
              <thead>
                <tr><th>Version</th><th>Name</th><th>Effective From</th><th>Status</th><th>Tolerances</th></tr>
              </thead>
              <tbody>
                {ruleSets.map((rs) => (
                  <tr key={rs.id}>
                    <td>v{rs.version}</td>
                    <td style={{ fontWeight: 600 }}>{rs.name}</td>
                    <td>{rs.effective_from}</td>
                    <td><StatusBadge status={rs.status} /></td>
                    <td style={{ fontSize: 12 }}>
                      {rs.tolerances.map((t) => `${t.step_name}: warn ${t.warn_pct}% / stop ${t.stop_pct}%`).join('; ') || '—'}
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
