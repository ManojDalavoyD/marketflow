import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import {
  ArrowDown,
  ArrowRight,
  ArrowUp,
  CheckCircle2,
  Play,
  Plus,
  Save,
  Settings2,
  Trash2,
} from 'lucide-react'
import { apiRequest } from '../api/client'
import { Button, Card, Input, Select, StatCard, StatusBadge, useToast } from '../components/ui'
import { WorkflowStepper } from '../components/WorkflowStepper'
import { isWriteRole } from '../config/rbac'
import { useAuth } from '../context/AuthContext'

interface PartnerOption {
  id: number
  code: string
  name: string
}

interface WidgetSettingField {
  key: string
  label: string
  field_type: string
  options?: string[]
}

interface WidgetDef {
  id: number
  key: string
  name: string
  stage_number: number
  stage_name: string
  description: string
  inputs_summary: string
  outputs_summary: string
  data_owner: string
  settings_schema_json: WidgetSettingField[]
  default_settings_json: Record<string, unknown>
  status: string
}

interface FlowNode {
  node_id: string
  widget_key: string
  enabled: boolean
  order: number
  settings_override: Record<string, unknown>
}

interface PipelineVersion {
  id: number
  partner_id: number
  name: string
  version: number
  status: 'DRAFT' | 'PUBLISHED' | 'ARCHIVED'
  nodes_json: FlowNode[]
  created_at: string
  published_at: string | null
}

interface CsiFlag {
  id: number
  partner_id: number
  flag_key: string
  flag_value: unknown
  description: string
  version: number
}

const STAGE_ACCENTS: Record<number, { color: string; bg: string }> = {
  1: { color: '#2563EB', bg: '#EFF6FF' },
  2: { color: '#0891B2', bg: '#ECFEFF' },
  3: { color: '#7C3AED', bg: '#F5F3FF' },
  4: { color: '#9333EA', bg: '#FAF5FF' },
  5: { color: '#DC2626', bg: '#FEF2F2' },
  6: { color: '#059669', bg: '#ECFDF5' },
  7: { color: '#142B4A', bg: '#F1F5F9' },
}

export function PipelineDesignerPage() {
  const { user } = useAuth()
  const { notify } = useToast()
  const navigate = useNavigate()
  const canPublish = isWriteRole(user?.role)
  const canEditDraft = user?.role === 'Admin' || user?.role === 'Data Operations' || user?.role === 'Analyst'

  const [partners, setPartners] = useState<PartnerOption[]>([])
  const [partnerId, setPartnerId] = useState('')
  const [widgets, setWidgets] = useState<WidgetDef[]>([])
  const [paletteSearch, setPaletteSearch] = useState('')
  const [pipelines, setPipelines] = useState<PipelineVersion[]>([])
  const [activePipeId, setActivePipeId] = useState<number | null>(null)
  const [pipeName, setPipeName] = useState('Custom Partner Pipeline')
  const [nodes, setNodes] = useState<FlowNode[]>([])
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null)
  const [inspectorTab, setInspectorTab] = useState<'settings' | 'csi'>('settings')
  const [csiFlags, setCsiFlags] = useState<CsiFlag[]>([])
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    apiRequest<WidgetDef[]>('/api/v1/widgets').then((wList) => {
      const byKey = new Map<string, WidgetDef>()
      for (const w of wList) byKey.set(w.key, w)
      setWidgets(Array.from(byKey.values()))
    })
    apiRequest<PartnerOption[]>('/api/v1/partners').then((pList) => {
      setPartners(pList)
      if (pList.length > 0) setPartnerId(String(pList[0].id))
    })
  }, [])

  function loadPartnerState(pid: string) {
    if (!pid) return
    apiRequest<PipelineVersion[]>(`/api/v1/pipelines?partner_id=${pid}`).then((list) => {
      setPipelines(list)
      const pub = list.find((p) => p.status === 'PUBLISHED') || list[0]
      if (pub) {
        setActivePipeId(pub.id)
        setPipeName(pub.name)
        setNodes(pub.nodes_json.map((n, i) => ({ ...n, order: i + 1 })))
        const preferred = pub.nodes_json.find((n) => n.widget_key === 'client_rules') || pub.nodes_json[0]
        setSelectedNodeId(preferred?.node_id || null)
      } else {
        setActivePipeId(null)
        setNodes([])
        setSelectedNodeId(null)
      }
    })
    apiRequest<CsiFlag[]>(`/api/v1/csi-flags?partner_id=${pid}`).then(setCsiFlags).catch(() => setCsiFlags([]))
  }

  useEffect(() => {
    if (partnerId) loadPartnerState(partnerId)
  }, [partnerId])

  const widgetMap = new Map(widgets.map((w) => [w.key, w]))
  const selectedNode = nodes.find((n) => n.node_id === selectedNodeId) || null
  const selectedDef = selectedNode ? widgetMap.get(selectedNode.widget_key) || null : null

  function addWidgetToFlow(w: WidgetDef) {
    if (nodes.some((n) => n.widget_key === w.key)) {
      notify('error', `"${w.name}" is already in this pipeline flowchart`)
      return
    }
    const newNode: FlowNode = {
      node_id: `node_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
      widget_key: w.key,
      enabled: true,
      order: nodes.length + 1,
      settings_override: { ...w.default_settings_json },
    }
    setNodes([...nodes, newNode])
    setSelectedNodeId(newNode.node_id)
    setInspectorTab('settings')
    notify('success', `Added "${w.name}" to flowchart`)
  }

  function removeNode(nodeId: string) {
    const next = nodes.filter((n) => n.node_id !== nodeId).map((n, i) => ({ ...n, order: i + 1 }))
    setNodes(next)
    if (selectedNodeId === nodeId) setSelectedNodeId(next[0]?.node_id || null)
  }

  function toggleNode(nodeId: string) {
    setNodes((prev) => prev.map((n) => (n.node_id === nodeId ? { ...n, enabled: !n.enabled } : n)))
  }

  function moveNode(index: number, dir: -1 | 1) {
    const target = index + dir
    if (target < 0 || target >= nodes.length) return
    const copy = [...nodes]
    const tmp = copy[index]
    copy[index] = copy[target]
    copy[target] = tmp
    setNodes(copy.map((n, i) => ({ ...n, order: i + 1 })))
  }

  function updateNodeSetting(nodeId: string, fieldKey: string, val: unknown) {
    setNodes((prev) =>
      prev.map((n) =>
        n.node_id === nodeId
          ? { ...n, settings_override: { ...n.settings_override, [fieldKey]: val } }
          : n,
      ),
    )
  }

  function resetToStandardFlow() {
    const standardNodes: FlowNode[] = widgets
      .filter((w) => w.status === 'PUBLISHED')
      .map((w, idx) => ({
        node_id: `node_std_${idx + 1}`,
        widget_key: w.key,
        enabled: true,
        order: idx + 1,
        settings_override: { ...w.default_settings_json },
      }))
    setNodes(standardNodes)
    setSelectedNodeId(standardNodes.find((n) => n.widget_key === 'client_rules')?.node_id || standardNodes[0]?.node_id || null)
    notify('success', 'Loaded standard 7-stage flowchart (click Save & Activate to apply)')
  }

  async function saveDraft(andPublish = false) {
    if (!partnerId) return
    setSaving(true)
    try {
      const saved = await apiRequest<PipelineVersion>('/api/v1/pipelines', {
        method: 'POST',
        body: JSON.stringify({
          partner_id: Number(partnerId),
          name: pipeName,
          nodes_json: nodes.map((n, i) => ({ ...n, order: i + 1 })),
        }),
      })
      if (andPublish) {
        await apiRequest(`/api/v1/pipelines/${saved.id}/publish`, { method: 'POST' })
        notify('success', `Pipeline v${saved.version} saved & activated for partner`)
      } else {
        notify('success', `Saved Pipeline Draft v${saved.version}`)
      }
      loadPartnerState(partnerId)
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Save failed')
    } finally {
      setSaving(false)
    }
  }

  async function saveCsiFlags() {
    if (!partnerId) return
    try {
      await apiRequest(`/api/v1/csi-flags/${partnerId}`, {
        method: 'PUT',
        body: JSON.stringify({
          flags: csiFlags.map((f) => ({
            flag_key: f.flag_key,
            flag_value: f.flag_value,
            description: f.description,
          })),
        }),
      })
      notify('success', 'Client Special Instructions (CSI) updated')
      loadPartnerState(partnerId)
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'CSI update failed')
    }
  }

  const currentPipe = pipelines.find((p) => p.id === activePipeId)
  const filteredPalette = widgets.filter((w) => {
    if (!paletteSearch.trim()) return true
    const q = paletteSearch.toLowerCase()
    return w.name.toLowerCase().includes(q) || w.stage_name.toLowerCase().includes(q) || w.key.toLowerCase().includes(q)
  })

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end', flexWrap: 'wrap', gap: 12 }}>
        <div>
          <h1>Visual Flowchart Pipeline Designer</h1>
          <p style={{ color: 'var(--color-text-secondary)', fontSize: 13, marginTop: 4 }}>
            Configure each partner bank&apos;s live execution graph — add, drop, reorder, and tune every widget
          </p>
        </div>

        <div style={{ display: 'flex', gap: 10, alignItems: 'end', flexWrap: 'wrap' }}>
          <Select label="Partner Bank" value={partnerId} onChange={(e) => setPartnerId(e.target.value)}>
            {partners.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name} ({p.code})
              </option>
            ))}
          </Select>
          {pipelines.length > 1 && (
            <Select
              label="Version"
              value={activePipeId ? String(activePipeId) : ''}
              onChange={(e) => {
                const picked = pipelines.find((p) => String(p.id) === e.target.value)
                if (picked) {
                  setActivePipeId(picked.id)
                  setPipeName(picked.name)
                  setNodes(picked.nodes_json.map((n, i) => ({ ...n, order: i + 1 })))
                  setSelectedNodeId(picked.nodes_json[0]?.node_id || null)
                }
              }}
            >
              {pipelines.map((p) => (
                <option key={p.id} value={p.id}>
                  v{p.version} — {p.status} ({p.nodes_json.filter((n) => n.enabled).length} active)
                </option>
              ))}
            </Select>
          )}
          {currentPipe && <StatusBadge status={currentPipe.status} />}
          {canEditDraft && (
            <Button variant="secondary" onClick={resetToStandardFlow}>
              Reset Standard
            </Button>
          )}
          {canEditDraft && (
            <Button variant="secondary" loading={saving} onClick={() => saveDraft(false)}>
              <Save size={14} /> Save Draft
            </Button>
          )}
          {canPublish && (
            <Button loading={saving} onClick={() => saveDraft(true)}>
              <CheckCircle2 size={14} /> Save &amp; Activate
            </Button>
          )}
          {partnerId && (
            <Button variant="secondary" onClick={() => navigate(`/upload?partner_id=${partnerId}`)}>
              Run Job <ArrowRight size={14} />
            </Button>
          )}
        </div>
      </div>

      <WorkflowStepper
        currentStep={2}
        purpose="Select a Partner Bank, add or remove widgets from the Widget Palette, click any node on the flowchart canvas to customize its settings, and click 'Save & Activate' so every job for that bank uses this exact graph."
      />

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))', gap: 14 }}>
        <StatCard label="Active Nodes" value={nodes.filter((n) => n.enabled).length} accent="primary" />
        <StatCard label="Bypassed Nodes" value={nodes.filter((n) => !n.enabled).length} accent="warning" />
        <StatCard
          label="Live Published"
          value={
            pipelines.find((p) => p.status === 'PUBLISHED')
              ? `v${pipelines.find((p) => p.status === 'PUBLISHED')?.version}`
              : 'None'
          }
          accent="success"
        />
        <StatCard label="CSI Flags" value={csiFlags.length} />
      </div>

      {/* 7-Stage Pipeline Overview Strip */}
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          gap: 6,
          flexWrap: 'wrap',
          padding: '10px 14px',
          borderRadius: 'var(--radius-md)',
          backgroundColor: 'var(--color-surface)',
          border: '1px solid var(--color-border)',
          fontSize: 12,
        }}
      >
        <strong style={{ color: 'var(--color-navy)', marginRight: 6 }}>7-Stage Flow:</strong>
        {[1, 2, 3, 4, 5, 6, 7].map((stNum, idx) => {
          const cnt = nodes.filter((n) => n.enabled && widgetMap.get(n.widget_key)?.stage_number === stNum).length
          const acc = STAGE_ACCENTS[stNum]
          const labels = ['Intake', 'Hygiene', 'Media', 'Match', 'Suppression', 'Selection', 'Output']
          return (
            <span key={stNum} style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
              <span
                style={{
                  padding: '3px 8px',
                  borderRadius: 999,
                  backgroundColor: cnt > 0 ? acc.bg : '#F1F5F9',
                  color: cnt > 0 ? acc.color : '#94A3B8',
                  fontWeight: 600,
                }}
              >
                {stNum}. {labels[idx]} ({cnt})
              </span>
              {idx < 6 && <span style={{ color: '#94A3B8' }}>→</span>}
            </span>
          )
        })}
      </div>

      {/* 3-Pane Studio Layout */}
      <div style={{ display: 'grid', gridTemplateColumns: '270px 1fr 330px', gap: 18, alignItems: 'start' }}>
        {/* Left Pane: Searchable Widget Palette */}
        <Card title={`Widget Palette (${filteredPalette.length})`}>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            <Input
              label="Filter widgets"
              placeholder="Search stage or name..."
              value={paletteSearch}
              onChange={(e) => setPaletteSearch(e.target.value)}
            />
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8, maxHeight: 620, overflowY: 'auto' }}>
              {filteredPalette.map((w) => {
                const accent = STAGE_ACCENTS[w.stage_number] || STAGE_ACCENTS[1]
                const inFlow = nodes.some((n) => n.widget_key === w.key)
                return (
                  <div
                    key={w.key}
                    style={{
                      padding: '10px 12px',
                      borderRadius: 'var(--radius-sm)',
                      border: '1px solid var(--color-border)',
                      borderLeft: `3px solid ${accent.color}`,
                      backgroundColor: 'var(--color-surface)',
                      display: 'flex',
                      justifyContent: 'space-between',
                      alignItems: 'center',
                      gap: 8,
                    }}
                  >
                    <div>
                      <div style={{ fontSize: 12, fontWeight: 600 }}>{w.name}</div>
                      <div style={{ fontSize: 11, color: 'var(--color-text-secondary)' }}>
                        Stage {w.stage_number}: {w.stage_name}
                      </div>
                    </div>
                    {canEditDraft &&
                      (inFlow ? (
                        <span
                          style={{
                            fontSize: 11,
                            fontWeight: 600,
                            color: 'var(--color-success)',
                            padding: '3px 7px',
                            borderRadius: 6,
                            backgroundColor: 'var(--color-success-bg)',
                            whiteSpace: 'nowrap',
                          }}
                        >
                          In Flow ✓
                        </span>
                      ) : (
                        <Button size="sm" variant="secondary" onClick={() => addWidgetToFlow(w)}>
                          <Plus size={12} /> Add
                        </Button>
                      ))}
                  </div>
                )
              })}
            </div>
          </div>
        </Card>

        {/* Center Pane: Dotted Visual Flowchart Canvas */}
        <div
          style={{
            borderRadius: 'var(--radius-md)',
            border: '1px solid var(--color-border)',
            backgroundColor: '#F8FAFC',
            backgroundImage: 'radial-gradient(#CBD5E1 1px, transparent 1px)',
            backgroundSize: '20px 20px',
            padding: 20,
            display: 'flex',
            flexDirection: 'column',
            gap: 16,
          }}
        >
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 10 }}>
            <div style={{ fontSize: 13, fontWeight: 700, color: 'var(--color-navy)' }}>
              Execution Flowchart ({nodes.filter((n) => n.enabled).length} active steps)
            </div>
            <Input
              label="Pipeline Name"
              value={pipeName}
              onChange={(e) => setPipeName(e.target.value)}
              style={{ width: 240, backgroundColor: '#FFFFFF' }}
            />
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 0 }}>
            {/* START Node */}
            <div
              style={{
                padding: '6px 16px',
                borderRadius: 999,
                backgroundColor: 'var(--color-navy)',
                color: '#FFFFFF',
                fontSize: 12,
                fontWeight: 700,
                display: 'inline-flex',
                alignItems: 'center',
                gap: 6,
                boxShadow: 'var(--shadow-sm)',
              }}
            >
              <Play size={12} /> START: Staged Intake File
            </div>

            {nodes.length === 0 ? (
              <div
                style={{
                  marginTop: 16,
                  padding: 28,
                  borderRadius: 'var(--radius-md)',
                  backgroundColor: '#FFFFFF',
                  border: '1px dashed var(--color-border)',
                  color: 'var(--color-text-secondary)',
                  fontSize: 13,
                }}
              >
                No widgets on canvas. Click <strong>+ Add</strong> in the Widget Palette to build this partner&apos;s flow.
              </div>
            ) : (
              nodes.map((node, idx) => {
                const def = widgetMap.get(node.widget_key)
                const accent = STAGE_ACCENTS[def?.stage_number ?? 1] || STAGE_ACCENTS[1]
                const isSelected = node.node_id === selectedNodeId
                const previewChips = Object.entries(node.settings_override || {})
                  .filter(([, v]) => v !== null && v !== undefined && v !== '' && !(Array.isArray(v) && v.length === 0))
                  .slice(0, 3)

                return (
                  <div key={node.node_id} style={{ width: '100%', maxWidth: 560, display: 'flex', flexDirection: 'column', alignItems: 'center' }}>
                    {/* SVG Connector Arrow */}
                    <svg width="24" height="24" viewBox="0 0 24 24" style={{ display: 'block' }}>
                      <line x1="12" y1="0" x2="12" y2="18" stroke="#94A3B8" strokeWidth="2" />
                      <polygon points="7,15 17,15 12,22" fill="#94A3B8" />
                    </svg>

                    {/* Flowchart Node Card */}
                    <div
                      onClick={() => {
                        setSelectedNodeId(node.node_id)
                        setInspectorTab('settings')
                      }}
                      style={{
                        width: '100%',
                        padding: '12px 14px',
                        borderRadius: 'var(--radius-md)',
                        border: isSelected ? `2px solid ${accent.color}` : '1px solid var(--color-border)',
                        borderLeft: `5px solid ${node.enabled ? accent.color : '#94A3B8'}`,
                        backgroundColor: node.enabled ? '#FFFFFF' : '#F1F5F9',
                        opacity: node.enabled ? 1 : 0.7,
                        boxShadow: isSelected ? '0 6px 18px rgba(23, 78, 166, 0.14)' : 'var(--shadow-sm)',
                        cursor: 'pointer',
                        transition: 'box-shadow 150ms ease, border-color 150ms ease',
                      }}
                    >
                      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 10 }}>
                        <div>
                          <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                            <span
                              style={{
                                fontSize: 11,
                                fontWeight: 700,
                                padding: '2px 8px',
                                borderRadius: 999,
                                backgroundColor: accent.bg,
                                color: accent.color,
                              }}
                            >
                              Stage {def?.stage_number ?? '?'} · {def?.stage_name ?? 'Step'}
                            </span>
                            <span style={{ fontWeight: 700, fontSize: 14, color: 'var(--color-navy)' }}>
                              {def?.name || node.widget_key}
                            </span>
                            {!node.enabled && (
                              <span style={{ fontSize: 11, fontWeight: 700, color: '#64748B' }}>BYPASSED</span>
                            )}
                          </div>
                          <div style={{ fontSize: 12, color: 'var(--color-text-secondary)', marginTop: 4 }}>
                            {def?.description || node.widget_key}
                          </div>
                          {previewChips.length > 0 && (
                            <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginTop: 8 }}>
                              {previewChips.map(([k, v]) => (
                                <span
                                  key={k}
                                  style={{
                                    fontSize: 11,
                                    padding: '2px 7px',
                                    borderRadius: 6,
                                    backgroundColor: '#F8FAFC',
                                    border: '1px solid var(--color-border)',
                                    fontFamily: 'monospace',
                                  }}
                                >
                                  {k}: {Array.isArray(v) ? v.join(',') : String(v)}
                                </span>
                              ))}
                            </div>
                          )}
                        </div>

                        {canEditDraft && (
                          <div style={{ display: 'flex', gap: 4, flexShrink: 0 }} onClick={(e) => e.stopPropagation()}>
                            <Button
                              size="sm"
                              variant={isSelected ? 'primary' : 'secondary'}
                              onClick={() => {
                                setSelectedNodeId(node.node_id)
                                setInspectorTab('settings')
                              }}
                            >
                              <Settings2 size={12} />
                            </Button>
                            <Button size="sm" variant="secondary" onClick={() => moveNode(idx, -1)} disabled={idx === 0}>
                              <ArrowUp size={12} />
                            </Button>
                            <Button
                              size="sm"
                              variant="secondary"
                              onClick={() => moveNode(idx, 1)}
                              disabled={idx === nodes.length - 1}
                            >
                              <ArrowDown size={12} />
                            </Button>
                            <Button size="sm" variant="secondary" onClick={() => toggleNode(node.node_id)}>
                              {node.enabled ? 'Skip' : 'On'}
                            </Button>
                            <Button size="sm" variant="danger" onClick={() => removeNode(node.node_id)}>
                              <Trash2 size={12} />
                            </Button>
                          </div>
                        )}
                      </div>
                    </div>
                  </div>
                )
              })
            )}

            {/* END Node */}
            <svg width="24" height="24" viewBox="0 0 24 24" style={{ display: 'block' }}>
              <line x1="12" y1="0" x2="12" y2="18" stroke="#94A3B8" strokeWidth="2" />
              <polygon points="7,15 17,15 12,22" fill="#94A3B8" />
            </svg>
            <div
              style={{
                padding: '6px 16px',
                borderRadius: 999,
                backgroundColor: '#059669',
                color: '#FFFFFF',
                fontSize: 12,
                fontWeight: 700,
                boxShadow: 'var(--shadow-sm)',
              }}
            >
              OUTPUT: Mail-Ready CSV + Rejects + Compliance PDF
            </div>
          </div>
        </div>

        {/* Right Pane: Tabbed Inspector (Node Settings | CSI Flags) */}
        <Card
          title={inspectorTab === 'settings' ? (selectedDef ? selectedDef.name : 'Node Inspector') : 'Partner CSI Flags'}
          action={
            <div style={{ display: 'flex', gap: 4 }}>
              <Button
                size="sm"
                variant={inspectorTab === 'settings' ? 'primary' : 'secondary'}
                onClick={() => setInspectorTab('settings')}
              >
                Node
              </Button>
              <Button
                size="sm"
                variant={inspectorTab === 'csi' ? 'primary' : 'secondary'}
                onClick={() => setInspectorTab('csi')}
              >
                CSI
              </Button>
            </div>
          }
        >
          {inspectorTab === 'settings' ? (
            !selectedNode || !selectedDef ? (
              <div style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>
                Click any widget node on the flowchart canvas to inspect and customize its settings.
              </div>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
                <div
                  style={{
                    padding: 10,
                    borderRadius: 'var(--radius-sm)',
                    backgroundColor: 'var(--color-bg)',
                    border: '1px solid var(--color-border)',
                    fontSize: 11,
                  }}
                >
                  <div><strong>Inputs:</strong> {selectedDef.inputs_summary || 'Upstream rows'}</div>
                  <div><strong>Outputs:</strong> {selectedDef.outputs_summary || 'Processed rows'}</div>
                  <div><strong>Data Source:</strong> {selectedDef.data_owner}</div>
                </div>

                {selectedDef.settings_schema_json.length === 0 ? (
                  <div style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>
                    No extra parameters needed for this widget.
                  </div>
                ) : (
                  selectedDef.settings_schema_json.map((field) => {
                    const rawVal =
                      selectedNode.settings_override[field.key] ??
                      selectedDef.default_settings_json[field.key] ??
                      ''
                    if (field.field_type === 'boolean') {
                      return (
                        <label
                          key={field.key}
                          style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: 12, cursor: 'pointer' }}
                        >
                          <input
                            type="checkbox"
                            checked={Boolean(rawVal)}
                            disabled={!canEditDraft}
                            onChange={(e) => updateNodeSetting(selectedNode.node_id, field.key, e.target.checked)}
                          />
                          {field.label}
                        </label>
                      )
                    }
                    if (field.field_type === 'select' && field.options) {
                      return (
                        <Select
                          key={field.key}
                          label={field.label}
                          value={String(rawVal)}
                          disabled={!canEditDraft}
                          onChange={(e) => updateNodeSetting(selectedNode.node_id, field.key, e.target.value)}
                        >
                          {field.options.map((opt) => (
                            <option key={opt} value={opt}>
                              {opt}
                            </option>
                          ))}
                        </Select>
                      )
                    }
                    if (field.field_type === 'list') {
                      const listStr = Array.isArray(rawVal) ? rawVal.join(',') : String(rawVal || '')
                      return (
                        <Input
                          key={field.key}
                          label={field.label}
                          value={listStr}
                          disabled={!canEditDraft}
                          onChange={(e) =>
                            updateNodeSetting(
                              selectedNode.node_id,
                              field.key,
                              e.target.value
                                .split(',')
                                .map((s) => s.trim().toUpperCase())
                                .filter(Boolean),
                            )
                          }
                        />
                      )
                    }
                    return (
                      <Input
                        key={field.key}
                        label={field.label}
                        type={field.field_type === 'number' ? 'number' : 'text'}
                        value={rawVal === null || rawVal === undefined ? '' : String(rawVal)}
                        disabled={!canEditDraft}
                        onChange={(e) =>
                          updateNodeSetting(
                            selectedNode.node_id,
                            field.key,
                            field.field_type === 'number'
                              ? e.target.value === ''
                                ? null
                                : Number(e.target.value)
                              : e.target.value,
                          )
                        }
                      />
                    )
                  })
                )}
              </div>
            )
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
              {csiFlags.map((flag, idx) => (
                <div key={flag.flag_key} style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
                  <div style={{ fontSize: 11, fontWeight: 700, fontFamily: 'monospace' }}>{flag.flag_key}</div>
                  {typeof flag.flag_value === 'boolean' ? (
                    <label style={{ fontSize: 12, display: 'flex', alignItems: 'center', gap: 8 }}>
                      <input
                        type="checkbox"
                        checked={flag.flag_value}
                        disabled={!canPublish}
                        onChange={(e) =>
                          setCsiFlags((prev) =>
                            prev.map((item, i) => (i === idx ? { ...item, flag_value: e.target.checked } : item)),
                          )
                        }
                      />
                      {flag.description}
                    </label>
                  ) : (
                    <Input
                      label={flag.description || flag.flag_key}
                      value={
                        Array.isArray(flag.flag_value)
                          ? flag.flag_value.join(',')
                          : String(flag.flag_value ?? '')
                      }
                      disabled={!canPublish}
                      onChange={(e) => {
                        const raw = e.target.value
                        const nextVal = Array.isArray(flag.flag_value)
                          ? raw
                              .split(',')
                              .map((s) => s.trim().toUpperCase())
                              .filter(Boolean)
                          : typeof flag.flag_value === 'number'
                            ? Number(raw)
                            : raw
                        setCsiFlags((prev) =>
                          prev.map((item, i) => (i === idx ? { ...item, flag_value: nextVal } : item)),
                        )
                      }}
                    />
                  )}
                </div>
              ))}
              {canPublish && csiFlags.length > 0 && (
                <Button variant="secondary" onClick={saveCsiFlags}>
                  Save CSI Flags
                </Button>
              )}
            </div>
          )}
        </Card>
      </div>
    </div>
  )
}
