import { useEffect, useState, type FormEvent } from 'react'
import { Blocks, CheckCircle2, Plus } from 'lucide-react'
import { apiRequest } from '../api/client'
import { Button, Card, Input, Select, StatCard, StatusBadge, useToast } from '../components/ui'
import { WorkflowStepper } from '../components/WorkflowStepper'
import { isWriteRole } from '../config/rbac'
import { useAuth } from '../context/AuthContext'

interface WidgetItem {
  id: number
  key: string
  name: string
  stage_number: number
  stage_name: string
  description: string
  inputs_summary: string
  outputs_summary: string
  data_owner: string
  execution_mode: 'BUILTIN' | 'PYTHON' | 'SQL'
  settings_schema_json: Array<{ key: string; label: string; field_type: string; options?: string[] }>
  default_settings_json: Record<string, unknown>
  custom_code: string | null
  version: number
  status: 'DRAFT' | 'PUBLISHED' | 'ARCHIVED'
  is_active_default: boolean
}

const STAGES = [
  '1: Intake',
  '2: Rules and hygiene',
  '3: Linking and universe',
  '4: Match and split',
  '5: Suppression',
  '6: Selection and build',
  '7: Output',
]

export function WidgetsPage() {
  const { user } = useAuth()
  const { notify } = useToast()
  const canEdit = isWriteRole(user?.role)
  const [widgets, setWidgets] = useState<WidgetItem[]>([])
  const [stageFilter, setStageFilter] = useState<string>('ALL')
  const [showBuilder, setShowBuilder] = useState(false)

  // No-code Widget Builder form state
  const [key, setKey] = useState('')
  const [name, setName] = useState('')
  const [stageVal, setStageVal] = useState(STAGES[4])
  const [description, setDescription] = useState('')
  const [inputsSummary, setInputsSummary] = useState('')
  const [outputsSummary, setOutputsSummary] = useState('')
  const [dataOwner, setDataOwner] = useState('MarketFlow Platform')
  const [execMode, setExecMode] = useState<'BUILTIN' | 'PYTHON' | 'SQL'>('BUILTIN')
  const [customCode, setCustomCode] = useState('')
  const [schemaJson, setSchemaJson] = useState(
    '[\n  {"key": "threshold", "label": "Threshold", "field_type": "number"}\n]',
  )
  const [defaultsJson, setDefaultsJson] = useState('{\n  "threshold": 10\n}')

  function load() {
    apiRequest<WidgetItem[]>('/api/v1/widgets').then(setWidgets)
  }

  useEffect(load, [])

  async function handleCreateWidget(e: FormEvent) {
    e.preventDefault()
    try {
      const [numStr, sName] = stageVal.split(': ')
      const parsedSchema = JSON.parse(schemaJson || '[]')
      const parsedDefaults = JSON.parse(defaultsJson || '{}')
      await apiRequest('/api/v1/widgets', {
        method: 'POST',
        body: JSON.stringify({
          key,
          name,
          stage_number: Number(numStr),
          stage_name: sName,
          description,
          inputs_summary: inputsSummary,
          outputs_summary: outputsSummary,
          data_owner: dataOwner,
          execution_mode: execMode,
          settings_schema_json: parsedSchema,
          default_settings_json: parsedDefaults,
          custom_code: execMode === 'BUILTIN' ? null : customCode,
        }),
      })
      notify('success', 'Widget draft created in Registry')
      setKey('')
      setName('')
      setDescription('')
      load()
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Failed to create widget')
    }
  }

  async function handlePublish(id: number) {
    try {
      await apiRequest(`/api/v1/widgets/${id}/publish`, { method: 'POST' })
      notify('success', 'Widget published')
      load()
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Publish failed')
    }
  }

  const visibleWidgets = widgets.filter(
    (w) => stageFilter === 'ALL' || String(w.stage_number) === stageFilter,
  )

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 12 }}>
        <div>
          <h1>Widget Registry &amp; No-Code Builder</h1>
          <p style={{ color: 'var(--color-text-secondary)', fontSize: 13, marginTop: 4 }}>
            Reusable catalog of standard &amp; custom direct-mail building blocks used by Pipeline Designer
          </p>
        </div>
        {canEdit && (
          <Button type="button" variant={showBuilder ? 'secondary' : 'primary'} onClick={() => setShowBuilder((s) => !s)}>
            <Plus size={15} /> {showBuilder ? 'Close Widget Builder' : 'Create Custom Widget'}
          </Button>
        )}
      </div>

      <WorkflowStepper
        currentStep={1}
        purpose="Browse the 19 reusable direct-mail processing widgets (App Store catalog) or build a custom Python/SQL widget for special client rules. Next, go to Pipeline Designer to assemble a bank's flowchart."
      />

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: 16 }}>
        <StatCard label="Total Widgets" value={widgets.length} accent="primary" />
        <StatCard label="Published" value={widgets.filter((w) => w.status === 'PUBLISHED').length} accent="success" />
        <StatCard label="Drafts" value={widgets.filter((w) => w.status === 'DRAFT').length} accent="warning" />
      </div>

      {canEdit && showBuilder && (
        <Card title="Widget Builder (Create Draft Widget / New Version)">
          <form onSubmit={handleCreateWidget} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))', gap: 12 }}>
              <Input
                label="Widget Key"
                placeholder="e.g. infogroup_enrichment"
                value={key}
                onChange={(e) => setKey(e.target.value)}
                required
              />
              <Input
                label="Display Name"
                placeholder="e.g. Infogroup Enrichment"
                value={name}
                onChange={(e) => setName(e.target.value)}
                required
              />
              <Select label="Pipeline Stage" value={stageVal} onChange={(e) => setStageVal(e.target.value)}>
                {STAGES.map((s) => (
                  <option key={s} value={s}>
                    Stage {s}
                  </option>
                ))}
              </Select>
              <Select
                label="Execution Mode"
                value={execMode}
                onChange={(e) => setExecMode(e.target.value as 'BUILTIN' | 'PYTHON' | 'SQL')}
              >
                <option value="BUILTIN">BUILTIN (Configurable)</option>
                <option value="PYTHON">PYTHON (Custom Script)</option>
                <option value="SQL">SQL (Warehouse Query)</option>
              </Select>
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: 12 }}>
              <Input
                label="Inputs"
                placeholder="Candidate rows + enrichment table"
                value={inputsSummary}
                onChange={(e) => setInputsSummary(e.target.value)}
              />
              <Input
                label="Outputs"
                placeholder="Scored records"
                value={outputsSummary}
                onChange={(e) => setOutputsSummary(e.target.value)}
              />
              <Input
                label="Data Owner"
                value={dataOwner}
                onChange={(e) => setDataOwner(e.target.value)}
              />
            </div>

            <Input
              label="Plain-English Description"
              placeholder="What this widget does..."
              value={description}
              onChange={(e) => setDescription(e.target.value)}
            />

            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12 }}>
              <div className="mf-field">
                <label className="mf-label">Settings Schema JSON (Auto-generates UI controls)</label>
                <textarea
                  className="mf-textarea"
                  rows={4}
                  style={{ fontFamily: 'monospace', fontSize: 12 }}
                  value={schemaJson}
                  onChange={(e) => setSchemaJson(e.target.value)}
                />
              </div>
              <div className="mf-field">
                <label className="mf-label">Default Settings JSON</label>
                <textarea
                  className="mf-textarea"
                  rows={4}
                  style={{ fontFamily: 'monospace', fontSize: 12 }}
                  value={defaultsJson}
                  onChange={(e) => setDefaultsJson(e.target.value)}
                />
              </div>
            </div>

            {execMode !== 'BUILTIN' && (
              <div className="mf-field">
                <label className="mf-label">Custom {execMode} Logic (Audited)</label>
                <textarea
                  className="mf-textarea"
                  rows={5}
                  style={{ fontFamily: 'monospace', fontSize: 12 }}
                  placeholder={execMode === 'PYTHON' ? 'def transform(df, settings):\n    return df' : 'SELECT * FROM ...'}
                  value={customCode}
                  onChange={(e) => setCustomCode(e.target.value)}
                />
              </div>
            )}

            <div>
              <Button type="submit">
                <Plus size={15} /> Save Widget Draft
              </Button>
            </div>
          </form>
        </Card>
      )}

      <Card
        title={`Widget Catalog (${visibleWidgets.length})`}
        action={
          <Select label="Filter by Stage" value={stageFilter} onChange={(e) => setStageFilter(e.target.value)}>
            <option value="ALL">All 7 Stages</option>
            {STAGES.map((s) => {
              const num = s.split(':')[0]
              return (
                <option key={num} value={num}>
                  Stage {s}
                </option>
              )
            })}
          </Select>
        }
      >
        <div className="mf-table-wrap">
          <table className="mf-table">
            <thead>
              <tr>
                <th>Stage</th>
                <th>Widget</th>
                <th>Mode</th>
                <th>Inputs / Outputs</th>
                <th>Data Owner</th>
                <th>Version</th>
                <th>Status</th>
                {canEdit && <th>Action</th>}
              </tr>
            </thead>
            <tbody>
              {visibleWidgets.map((w) => (
                <tr key={w.id}>
                  <td style={{ fontSize: 12, fontWeight: 600 }}>
                    {w.stage_number}. {w.stage_name}
                  </td>
                  <td>
                    <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontWeight: 600 }}>
                      <Blocks size={14} color="var(--color-primary)" /> {w.name}
                    </div>
                    <div style={{ fontSize: 11, color: 'var(--color-text-secondary)', marginTop: 2 }}>
                      <code>{w.key}</code> — {w.description}
                    </div>
                  </td>
                  <td>{w.execution_mode}</td>
                  <td style={{ fontSize: 11 }}>
                    <div><strong>In:</strong> {w.inputs_summary || '—'}</div>
                    <div><strong>Out:</strong> {w.outputs_summary || '—'}</div>
                  </td>
                  <td style={{ fontSize: 12 }}>{w.data_owner}</td>
                  <td>v{w.version}</td>
                  <td>
                    <StatusBadge status={w.status} />
                  </td>
                  {canEdit && (
                    <td>
                      {w.status === 'DRAFT' ? (
                        <Button size="sm" onClick={() => handlePublish(w.id)}>
                          <CheckCircle2 size={13} /> Publish
                        </Button>
                      ) : (
                        <span style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>—</span>
                      )}
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  )
}
