import { useEffect, useState } from 'react'
import { ArrowDown, ArrowUp, CheckCircle2, Plus, Save, Trash2 } from 'lucide-react'
import { apiRequest } from '../api/client'
import { Button, Card, Input, Select, StatusBadge, useToast } from '../components/ui'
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

export function PipelineDesignerPage() {
  const { user } = useAuth()
  const { notify } = useToast()
  const canPublish = isWriteRole(user?.role)
  const canEditDraft = user?.role === 'Admin' || user?.role === 'Data Operations' || user?.role === 'Analyst'

  const [partners, setPartners] = useState<PartnerOption[]>([])
  const [partnerId, setPartnerId] = useState('')
  const [widgets, setWidgets] = useState<WidgetDef[]>([])
  const [pipelines, setPipelines] = useState<PipelineVersion[]>([])
  const [activePipeId, setActivePipeId] = useState<number | null>(null)
  const [pipeName, setPipeName] = useState('Custom Partner Pipeline')
  const [nodes, setNodes] = useState<FlowNode[]>([])
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null)
  const [csiFlags, setCsiFlags] = useState<CsiFlag[]>([])
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    apiRequest<WidgetDef[]>('/api/v1/widgets').then((wList) => {
      // Keep latest version per key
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
        setSelectedNodeId(pub.nodes_json[0]?.node_id || null)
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
    const newNode: FlowNode = {
      node_id: `node_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`,
      widget_key: w.key,
      enabled: true,
      order: nodes.length + 1,
      settings_override: { ...w.default_settings_json },
    }
    const next = [...nodes, newNode]
    setNodes(next)
    setSelectedNodeId(newNode.node_id)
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
        notify('success', `Pipeline v${saved.version} saved & published`)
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

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: 12 }}>
        <div>
          <h1>Live Flowchart Pipeline Designer</h1>
          <p style={{ color: 'var(--color-text-secondary)', fontSize: 13, marginTop: 4 }}>
            Add, drop, reorder, or configure widgets per partner bank — save as Draft or Publish versioned pipelines
          </p>
        </div>

        <div style={{ display: 'flex', gap: 10, alignItems: 'center', flexWrap: 'wrap' }}>
          <Select label="Partner" value={partnerId} onChange={(e) => setPartnerId(e.target.value)}>
            {partners.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name} ({p.code})
              </option>
            ))}
          </Select>
          {currentPipe && <StatusBadge status={currentPipe.status} />}
          {canEditDraft && (
            <Button variant="secondary" loading={saving} onClick={() => saveDraft(false)}>
              <Save size={14} /> Save Draft
            </Button>
          )}
          {canPublish && (
            <Button loading={saving} onClick={() => saveDraft(true)}>
              <CheckCircle2 size={14} /> Save &amp; Publish
            </Button>
          )}
        </div>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: '280px 1fr 320px', gap: 20, alignItems: 'start' }}>
        {/* Left: Widget Library */}
        <Card title={`Widget Library (${widgets.length})`}>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 8, maxHeight: 620, overflowY: 'auto' }}>
            {widgets.map((w) => (
              <div
                key={w.key}
                style={{
                  padding: 10,
                  borderRadius: 'var(--radius-sm)',
                  border: '1px solid var(--color-border)',
                  backgroundColor: 'var(--color-bg)',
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
                {canEditDraft && (
                  <Button size="sm" variant="secondary" onClick={() => addWidgetToFlow(w)}>
                    <Plus size={12} /> Add
                  </Button>
                )}
              </div>
            ))}
          </div>
        </Card>

        {/* Center: Live Flowchart Canvas */}
        <Card
          title={`Live Pipeline Flowchart (${nodes.filter((n) => n.enabled).length} Active / ${nodes.length} Total)`}
          action={
            <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
              <Input
                label="Pipeline Name"
                value={pipeName}
                onChange={(e) => setPipeName(e.target.value)}
                style={{ width: 220 }}
              />
            </div>
          }
        >
          {nodes.length === 0 ? (
            <div style={{ padding: 24, textAlign: 'center', color: 'var(--color-text-secondary)', fontSize: 13 }}>
              No widgets in this flowchart yet. Click <strong>+ Add</strong> in the Widget Library to build the flow.
            </div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 6 }}>
              {nodes.map((node, idx) => {
                const def = widgetMap.get(node.widget_key)
                const isSelected = node.node_id === selectedNodeId
                return (
                  <div key={node.node_id} style={{ width: '100%', display: 'flex', flexDirection: 'column', alignItems: 'center' }}>
                    <div
                      onClick={() => setSelectedNodeId(node.node_id)}
                      style={{
                        width: '100%',
                        padding: '12px 14px',
                        borderRadius: 'var(--radius-md)',
                        border: isSelected
                          ? '2px solid var(--color-primary)'
                          : `1px solid ${node.enabled ? 'var(--color-border)' : '#cbd5e1'}`,
                        backgroundColor: node.enabled ? 'var(--color-surface)' : '#f8fafc',
                        opacity: node.enabled ? 1 : 0.65,
                        cursor: 'pointer',
                        display: 'flex',
                        justifyContent: 'space-between',
                        alignItems: 'center',
                        gap: 12,
                      }}
                    >
                      <div>
                        <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                          <span
                            style={{
                              fontSize: 11,
                              fontWeight: 700,
                              padding: '2px 7px',
                              borderRadius: 999,
                              backgroundColor: node.enabled ? 'var(--color-primary)' : '#94a3b8',
                              color: '#fff',
                            }}
                          >
                            #{idx + 1}
                          </span>
                          <span style={{ fontWeight: 700, fontSize: 13 }}>
                            {def?.name || node.widget_key}
                          </span>
                          <StatusBadge status={node.enabled ? 'ACTIVE' : 'ARCHIVED'} />
                        </div>
                        <div style={{ fontSize: 11, color: 'var(--color-text-secondary)', marginTop: 4 }}>
                          Stage {def?.stage_number ?? '?'}: {def?.stage_name ?? 'Custom'} ·{' '}
                          {def?.description || node.widget_key}
                        </div>
                      </div>

                      {canEditDraft && (
                        <div style={{ display: 'flex', gap: 4, flexShrink: 0 }} onClick={(e) => e.stopPropagation()}>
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
                            {node.enabled ? 'Disable' : 'Enable'}
                          </Button>
                          <Button size="sm" variant="danger" onClick={() => removeNode(node.node_id)}>
                            <Trash2 size={12} />
                          </Button>
                        </div>
                      )}
                    </div>

                    {idx < nodes.length - 1 && (
                      <div style={{ color: 'var(--color-primary)', fontWeight: 700, fontSize: 14, lineHeight: '18px' }}>
                        ↓
                      </div>
                    )}
                  </div>
                )
              })}
            </div>
          )}
        </Card>

        {/* Right: Auto-generated Node Settings + CSI Flags */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 20 }}>
          <Card
            title={selectedDef ? `${selectedDef.name} Settings` : 'Widget Settings'}
          >
            {!selectedNode || !selectedDef ? (
              <div style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>
                Click any widget node on the flowchart to edit its settings.
              </div>
            ) : selectedDef.settings_schema_json.length === 0 ? (
              <div style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>
                No configurable fields defined for this widget.
              </div>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
                {selectedDef.settings_schema_json.map((field) => {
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
                })}
              </div>
            )}
          </Card>

          <Card title="Client Special Instructions (CSI Flags)">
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
          </Card>
        </div>
      </div>
    </div>
  )
}
