import { useEffect, useRef, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import {
  ArrowDown,
  ArrowRight,
  ArrowUp,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Maximize2,
  Minus,
  Plus,
  Save,
  Settings2,
  ShieldCheck,
  Trash2,
} from 'lucide-react'
import { apiRequest } from '../api/client'
import { StateMultiSelect } from '../components/StateMultiSelect'
import { Button, Card, Input, Select, StatusBadge, useToast } from '../components/ui'
import { WorkflowStepper } from '../components/WorkflowStepper'
import { isWriteRole } from '../config/rbac'
import { useAuth } from '../context/AuthContext'

interface PartnerOption {
  id: number
  code: string
  name: string
  s3_landing_prefix?: string
  delivery_schedule_cron?: string | null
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
  execution_mode?: string
  settings_schema_json: WidgetSettingField[]
  default_settings_json: Record<string, unknown>
  status: string
}

interface FlowNode {
  node_id: string
  widget_key: string
  stage_number?: number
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

interface PartnerSourcesSummary {
  layouts: Array<{ id: number; name: string; version: number; is_active: boolean }>
  ruleSets: Array<{ id: number; name: string; version: number; status: string }>
  campaigns: Array<{ id: number; campaign_code: string; product_code: string; target_mail_volume: number | null }>
  suppressions: Array<{ id: number; name: string; list_type: string; version?: number; record_count: number }>
}

const STAGE_ACCENTS: Record<number, { color: string; bg: string; label: string }> = {
  1: { color: '#2563EB', bg: '#EFF6FF', label: '1. Intake' },
  2: { color: '#0891B2', bg: '#ECFEFF', label: '2. Rules & Hygiene (CASS/NCOA)' },
  3: { color: '#7C3AED', bg: '#F5F3FF', label: '3. Linking & Media' },
  4: { color: '#9333EA', bg: '#FAF5FF', label: '4. Match & Split' },
  5: { color: '#DC2626', bg: '#FEF2F2', label: '5. Suppression & Dedupe' },
  6: { color: '#059669', bg: '#ECFDF5', label: '6. Selection & Cap' },
  7: { color: '#142B4A', bg: '#F1F5F9', label: '7. Output & Reporting' },
}

const COLS = 3
const NODE_W = 224
const NODE_H = 100
const GAP_X = 64
const GAP_Y = 56
const PAD = 36

function getSnakeCoords(idx: number): { x: number; y: number } {
  const row = Math.floor(idx / COLS)
  const colInRow = idx % COLS
  const col = row % 2 === 0 ? colInRow : COLS - 1 - colInRow
  return {
    x: PAD + col * (NODE_W + GAP_X),
    y: PAD + row * (NODE_H + GAP_Y),
  }
}

export function PipelineDesignerPage() {
  const { user } = useAuth()
  const { notify } = useToast()
  const navigate = useNavigate()
  const canPublish = isWriteRole(user?.role)
  const canEditDraft = user?.role === 'Admin' || user?.role === 'Data Operations' || user?.role === 'Analyst'

  const [searchParams] = useSearchParams()
  const [partners, setPartners] = useState<PartnerOption[]>([])
  const [partnerId, setPartnerId] = useState(() => searchParams.get('partner_id') || '')
  const [widgets, setWidgets] = useState<WidgetDef[]>([])
  const [paletteSearch, setPaletteSearch] = useState('')
  const [openStages, setOpenStages] = useState<Record<number, boolean>>({ 1: true, 2: true, 3: true, 4: true, 5: true, 6: true, 7: true })
  const [pipelines, setPipelines] = useState<PipelineVersion[]>([])
  const [activePipeId, setActivePipeId] = useState<number | null>(null)
  const [pipeName, setPipeName] = useState('Standard Pipeline')
  const [nodes, setNodes] = useState<FlowNode[]>([])
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null)
  const [inspectorTab, setInspectorTab] = useState<'settings' | 'csi'>('settings')
  const [csiFlags, setCsiFlags] = useState<CsiFlag[]>([])
  const [saving, setSaving] = useState(false)

  // Bottom collapsible drawers
  const [showHistory, setShowHistory] = useState(false)
  const [showSources, setShowSources] = useState(false)
  const [sources, setSources] = useState<PartnerSourcesSummary>({ layouts: [], ruleSets: [], campaigns: [], suppressions: [] })

  // Interactive Zoom & Pan Canvas state
  const [zoom, setZoom] = useState(0.90)
  const [pan, setPan] = useState({ x: 16, y: 52 })
  const [dragging, setDragging] = useState(false)
  const dragStartRef = useRef<{ x: number; y: number } | null>(null)
  const [inspectPipeId, setInspectPipeId] = useState<number | null>(null)

  useEffect(() => {
    apiRequest<WidgetDef[]>('/api/v1/widgets').then((wList) => {
      const byKey = new Map<string, WidgetDef>()
      for (const w of wList) byKey.set(w.key, w)
      const deduped = Array.from(byKey.values())
      setWidgets(deduped)
      if (!searchParams.get('partner_id')) {
        const coreDefaults = deduped
          .filter((w) => w.execution_mode === 'BUILTIN')
          .sort((a, b) => a.stage_number - b.stage_number || a.id - b.id)
          .slice(0, 18)
          .map((w, idx) => ({
            node_id: `preview_${w.key}`,
            widget_key: w.key,
            enabled: true,
            order: idx + 1,
            settings_override: {},
          }))
        if (coreDefaults.length > 0) {
          setNodes(coreDefaults)
          setSelectedNodeId(coreDefaults[0].node_id)
        }
      }
    })
    apiRequest<PartnerOption[]>('/api/v1/partners').then((pList) => {
      setPartners(pList)
      const urlPid = searchParams.get('partner_id')
      if (urlPid && pList.some((p) => String(p.id) === urlPid)) {
        setPartnerId(urlPid)
      }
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
    Promise.all([
      apiRequest<Array<{ id: number; name: string; version: number; is_active: boolean }>>(`/api/v1/partners/${pid}/layouts`).catch(() => []),
      apiRequest<Array<{ id: number; name: string; version: number; status: string }>>('/api/v1/rules/rule-sets').catch(() => []),
      apiRequest<Array<{ id: number; campaign_code: string; product_code: string; target_mail_volume: number | null; status?: string }>>(`/api/v1/campaigns?partner_id=${pid}&active_only=true`)
        .then((cs) => cs.filter((c) => !c.status || c.status === 'ACTIVE'))
        .catch(() => []),
      apiRequest<Array<{ id: number; name: string; list_type: string; record_count: number }>>('/api/v1/suppression/lists').catch(() => []),
    ]).then(([layouts, ruleSets, campaigns, suppressions]) => {
      setSources({ layouts, ruleSets, campaigns, suppressions })
    })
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
      stage_number: w.stage_number,
      enabled: true,
      order: nodes.length + 1,
      settings_override: { ...w.default_settings_json },
    }
    // Insert right after the last node belonging to this stage or an earlier stage
    let insertIdx = nodes.length
    for (let i = nodes.length - 1; i >= 0; i--) {
      const nodeStage = nodes[i].stage_number ?? widgetMap.get(nodes[i].widget_key)?.stage_number ?? 7
      if (nodeStage <= w.stage_number) {
        insertIdx = i + 1
        break
      }
      if (i === 0) insertIdx = 0
    }
    const nextNodes = [...nodes.slice(0, insertIdx), newNode, ...nodes.slice(insertIdx)].map((n, i) => ({
      ...n,
      order: i + 1,
    }))
    setNodes(nextNodes)
    setSelectedNodeId(newNode.node_id)
    setInspectorTab('settings')
    notify('success', `Added "${w.name}" into Stage ${w.stage_number} (#${insertIdx + 1})`)
  }

  function removeNode(nodeId: string) {
    const target = nodes.find((n) => n.node_id === nodeId)
    if (target && (target.widget_key === 'file_upload' || target.widget_key === 'file_standardisation')) {
      notify('error', 'File Intake & Standardisation are mandatory and cannot be removed')
      return
    }
    const next = nodes.filter((n) => n.node_id !== nodeId).map((n, i) => ({ ...n, order: i + 1 }))
    setNodes(next)
    if (selectedNodeId === nodeId) setSelectedNodeId(next[0]?.node_id || null)
  }

  function toggleNode(nodeId: string) {
    const target = nodes.find((n) => n.node_id === nodeId)
    if (target && (target.widget_key === 'file_upload' || target.widget_key === 'file_standardisation')) {
      notify('error', 'File Intake & Standardisation are mandatory and always active')
      return
    }
    setNodes((prev) => prev.map((n) => (n.node_id === nodeId ? { ...n, enabled: !n.enabled } : n)))
  }

  function moveNode(index: number, dir: -1 | 1) {
    const target = index + dir
    if (target < 0 || target >= nodes.length) return
    const isLocked = (k: string) => k === 'file_upload' || k === 'file_standardisation'
    if (isLocked(nodes[index].widget_key) || isLocked(nodes[target].widget_key)) {
      notify('error', 'File Intake & Standardisation positions are locked at Stage 1')
      return
    }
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

  function validatePipelineGraph() {
    const enabled = nodes.filter((n) => n.enabled)
    if (enabled.length === 0) {
      notify('error', 'Validation failed: enable at least one stage/widget in the flowchart.')
      return
    }
    const unpublishedCustom = enabled
      .map((n) => widgetMap.get(n.widget_key))
      .filter((w) => w && w.status !== 'PUBLISHED')
    if (unpublishedCustom.length > 0) {
      notify('error', `Unpublished widget(s) in flow: ${unpublishedCustom.map((w) => w?.name).join(', ')}`)
      return
    }
    notify('success', `Pipeline valid: ${enabled.length} active widget(s) verified across stages.`)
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
    notify('success', 'Loaded standard 7-stage flowchart (click Publish Pipeline to apply)')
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
        notify('success', `Pipeline v${saved.version} published & activated`)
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

  // Compute SVG canvas dimensions for the 3-column snake grid
  const totalRows = Math.max(1, Math.ceil(nodes.length / COLS))
  const canvasW = PAD * 2 + COLS * NODE_W + (COLS - 1) * GAP_X
  const canvasH = PAD * 2 + totalRows * NODE_H + (totalRows - 1) * GAP_Y

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 18 }}>
      {/* Top Header Bar */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end', flexWrap: 'wrap', gap: 12 }}>
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
            <h1>Pipeline Designer</h1>
            {currentPipe && <StatusBadge status={currentPipe.status} />}
          </div>
          <p style={{ color: 'var(--color-text-secondary)', fontSize: 13, marginTop: 4 }}>
            Configure, zoom/pan, validate, and publish each partner bank&apos;s live mailing workflow
          </p>
        </div>

        <div style={{ display: 'flex', gap: 8, alignItems: 'end', flexWrap: 'wrap' }}>
          <Select label="Partner" value={partnerId} onChange={(e) => setPartnerId(e.target.value)}>
            <option value="">-- Select Partner Bank --</option>
            {partners.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name} ({p.code})
              </option>
            ))}
          </Select>
          <Input
            label="Pipeline Name"
            value={pipeName}
            onChange={(e) => setPipeName(e.target.value)}
            style={{ width: 190 }}
          />
          <Button variant="secondary" onClick={validatePipelineGraph}>
            <ShieldCheck size={14} /> Validate
          </Button>
          {canEditDraft && (
            <Button variant="secondary" onClick={resetToStandardFlow}>
              Reset
            </Button>
          )}
          {canEditDraft && (
            <Button variant="secondary" loading={saving} onClick={() => saveDraft(false)}>
              <Save size={14} /> Save Draft
            </Button>
          )}
          {canPublish && (
            <Button loading={saving} onClick={() => saveDraft(true)}>
              <CheckCircle2 size={14} /> Publish Pipeline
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
        purpose="Select a Partner, inspect or add stages/widgets on the left, pan & zoom the interactive canvas to click any node, tune its settings on the right, and click Publish Pipeline."
      />

      {/* 3-Pane Interactive Studio */}
      <div style={{ display: 'grid', gridTemplateColumns: '260px 1fr 330px', gap: 16, alignItems: 'stretch' }}>
        {/* Left Pane: Searchable Stage Accordion */}
        <Card title="Pipeline Stages">
          <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            <Input
              label=""
              placeholder="Search stages or widgets..."
              value={paletteSearch}
              onChange={(e) => setPaletteSearch(e.target.value)}
            />
            <div style={{ display: 'flex', flexDirection: 'column', gap: 6, maxHeight: 510, minHeight: 0, overflowY: 'auto' }}>
              {[1, 2, 3, 4, 5, 6, 7].map((stageNum) => {
                const stageInfo = STAGE_ACCENTS[stageNum]
                const stageWidgets = filteredPalette.filter((w) => w.stage_number === stageNum)
                if (stageWidgets.length === 0) return null
                const isOpen = openStages[stageNum] ?? true
                return (
                  <div
                    key={stageNum}
                    style={{
                      flexShrink: 0,
                      border: '1px solid var(--color-border)',
                      borderRadius: 8,
                      overflow: 'hidden',
                    }}
                  >
                    <button
                      type="button"
                      onClick={() => setOpenStages((p) => ({ ...p, [stageNum]: !isOpen }))}
                      style={{
                        width: '100%',
                        padding: '8px 10px',
                        backgroundColor: stageInfo.bg,
                        color: stageInfo.color,
                        border: 'none',
                        display: 'flex',
                        justifyContent: 'space-between',
                        alignItems: 'center',
                        fontSize: 12,
                        fontWeight: 700,
                        cursor: 'pointer',
                      }}
                    >
                      <span>{stageInfo.label}</span>
                      {isOpen ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
                    </button>
                    {isOpen && (
                      <div style={{ display: 'flex', flexDirection: 'column', gap: 4, padding: 6, backgroundColor: '#FFFFFF' }}>
                        {stageWidgets.map((w) => {
                          const existing = nodes.find((n) => n.widget_key === w.key)
                          const isSelected = existing?.node_id === selectedNodeId
                          return (
                            <div
                              key={w.key}
                              onClick={() => {
                                if (existing) {
                                  setSelectedNodeId(existing.node_id)
                                  setInspectorTab('settings')
                                }
                              }}
                              style={{
                                padding: '6px 8px',
                                borderRadius: 6,
                                border: isSelected ? `1px solid ${stageInfo.color}` : '1px solid transparent',
                                backgroundColor: isSelected ? stageInfo.bg : '#F8FAFC',
                                display: 'flex',
                                justifyContent: 'space-between',
                                alignItems: 'center',
                                gap: 6,
                                cursor: existing ? 'pointer' : 'default',
                              }}
                            >
                              <div style={{ minWidth: 0 }}>
                                <div style={{ fontSize: 12, fontWeight: 600, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                                  {w.name}
                                </div>
                                {w.execution_mode && w.execution_mode !== 'BUILTIN' && (
                                  <div style={{ fontSize: 10, color: stageInfo.color, fontWeight: 700 }}>
                                    {w.execution_mode}
                                  </div>
                                )}
                              </div>
                              {existing ? (
                                <span style={{ fontSize: 10, fontWeight: 700, color: existing.enabled ? '#166534' : '#64748B' }}>
                                  {existing.enabled ? 'Active' : 'Skip'}
                                </span>
                              ) : (
                                canEditDraft && (
                                  <Button size="sm" variant="secondary" onClick={() => addWidgetToFlow(w)}>
                                    <Plus size={11} />
                                  </Button>
                                )
                              )}
                            </div>
                          )
                        })}
                      </div>
                    )}
                  </div>
                )
              })}
            </div>
          </div>
        </Card>

        {/* Center Pane: Interactive Zoom & Pan Dot-Grid Canvas Sheet */}
        <div
          onMouseDown={(e) => {
            if ((e.target as HTMLElement).closest('[data-canvas-interactive="true"]')) return
            setDragging(true)
            dragStartRef.current = { x: e.clientX - pan.x, y: e.clientY - pan.y }
          }}
          onMouseMove={(e) => {
            if (!dragging || !dragStartRef.current) return
            setPan({ x: e.clientX - dragStartRef.current.x, y: e.clientY - dragStartRef.current.y })
          }}
          onMouseUp={() => {
            setDragging(false)
            dragStartRef.current = null
          }}
          onMouseLeave={() => {
            setDragging(false)
            dragStartRef.current = null
          }}
          onWheel={(e) => {
            if (e.ctrlKey || e.metaKey) {
              e.preventDefault()
              const delta = e.deltaY < 0 ? 0.08 : -0.08
              setZoom((z) => Math.max(0.5, Math.min(1.5, Number((z + delta).toFixed(2)))))
            }
          }}
          style={{
            position: 'relative',
            minHeight: 560,
            overflow: 'hidden',
            borderRadius: 'var(--radius-md)',
            border: '1px solid var(--color-border)',
            backgroundColor: '#F8FAFC',
            backgroundImage: 'radial-gradient(#CBD5E1 1.2px, transparent 1.2px)',
            backgroundSize: '20px 20px',
            cursor: dragging ? 'grabbing' : 'grab',
            userSelect: 'none',
          }}
        >
          {/* Top-left canvas badge */}
          <div
            data-canvas-interactive="true"
            style={{
              position: 'absolute',
              top: 12,
              left: 12,
              zIndex: 5,
              padding: '6px 12px',
              borderRadius: 999,
              backgroundColor: '#FFFFFF',
              border: '1px solid var(--color-border)',
              fontSize: 12,
              fontWeight: 600,
              boxShadow: 'var(--shadow-sm)',
            }}
          >
            {partners.find((p) => String(p.id) === partnerId)?.code || 'Partner'} · {nodes.filter((n) => n.enabled).length} active steps
          </div>

          {/* Bottom-left Zoom / Fit Controls */}
          <div
            data-canvas-interactive="true"
            style={{
              position: 'absolute',
              bottom: 12,
              left: 12,
              zIndex: 5,
              display: 'flex',
              alignItems: 'center',
              gap: 4,
              padding: 4,
              borderRadius: 8,
              backgroundColor: '#FFFFFF',
              border: '1px solid var(--color-border)',
              boxShadow: 'var(--shadow-sm)',
            }}
          >
            <Button size="sm" variant="secondary" title="Zoom in" onClick={() => setZoom((z) => Math.min(1.5, Number((z + 0.1).toFixed(2))))}>
              <Plus size={13} />
            </Button>
            <Button size="sm" variant="secondary" title="Zoom out" onClick={() => setZoom((z) => Math.max(0.5, Number((z - 0.1).toFixed(2))))}>
              <Minus size={13} />
            </Button>
            <Button
              size="sm"
              variant="secondary"
              title="Fit & Reset view"
              onClick={() => {
                setZoom(0.92)
                setPan({ x: 16, y: 12 })
              }}
            >
              <Maximize2 size={13} />
            </Button>
            <span style={{ fontSize: 11, fontWeight: 600, padding: '0 6px', color: 'var(--color-text-secondary)' }}>
              {Math.round(zoom * 100)}%
            </span>
          </div>

          {/* Transformed Canvas Sheet */}
          <div
            style={{
              transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`,
              transformOrigin: '0 0',
              width: canvasW,
              height: canvasH,
              position: 'relative',
            }}
          >
            {/* SVG Orthogonal Snake Connectors */}
            <svg
              width={canvasW}
              height={canvasH}
              style={{ position: 'absolute', top: 0, left: 0, pointerEvents: 'none' }}
            >
              <defs>
                <marker id="mf-arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">
                  <polygon points="0,1 8,4 0,7" fill="#64748B" />
                </marker>
              </defs>
              {nodes.map((_, idx) => {
                if (idx >= nodes.length - 1) return null
                const a = getSnakeCoords(idx)
                const b = getSnakeCoords(idx + 1)
                const sameRow = Math.floor(idx / COLS) === Math.floor((idx + 1) / COLS)
                let d = ''
                if (sameRow) {
                  const goingRight = b.x > a.x
                  const startX = goingRight ? a.x + NODE_W : a.x
                  const endX = goingRight ? b.x - 4 : b.x + NODE_W + 4
                  const midY = a.y + NODE_H / 2
                  d = `M ${startX} ${midY} L ${endX} ${midY}`
                } else {
                  const startX = a.x + NODE_W / 2
                  const startY = a.y + NODE_H
                  const endX = b.x + NODE_W / 2
                  const endY = b.y - 4
                  d = `M ${startX} ${startY} L ${endX} ${endY}`
                }
                return <path key={`edge-${idx}`} d={d} stroke="#94A3B8" strokeWidth="2" fill="none" markerEnd="url(#mf-arrow)" />
              })}
            </svg>

            {nodes.length === 0 ? (
              <div
                style={{
                  position: 'absolute',
                  top: 80,
                  left: 120,
                  padding: 24,
                  borderRadius: 10,
                  backgroundColor: '#FFFFFF',
                  border: '1px dashed var(--color-border)',
                  fontSize: 13,
                }}
              >
                No widgets on canvas. Click <strong>+</strong> in Pipeline Stages to add steps.
              </div>
            ) : (
              nodes.map((node, idx) => {
                const { x, y } = getSnakeCoords(idx)
                const def = widgetMap.get(node.widget_key)
                const accent = STAGE_ACCENTS[def?.stage_number ?? 1] || STAGE_ACCENTS[1]
                const isSelected = node.node_id === selectedNodeId
                const overrideCount = Object.keys(node.settings_override || {}).length

                return (
                  <div
                    key={node.node_id}
                    data-canvas-interactive="true"
                    onClick={() => {
                      setSelectedNodeId(node.node_id)
                      setInspectorTab('settings')
                    }}
                    style={{
                      position: 'absolute',
                      left: x,
                      top: y,
                      width: NODE_W,
                      height: NODE_H,
                      padding: '10px 12px',
                      borderRadius: 10,
                      border: isSelected ? '2px solid #059669' : '1px solid #CBD5E1',
                      backgroundColor: isSelected ? '#ECFDF5' : node.enabled ? '#FFFFFF' : '#F1F5F9',
                      opacity: node.enabled ? 1 : 0.65,
                      boxShadow: isSelected ? '0 8px 20px rgba(5, 150, 105, 0.18)' : '0 2px 6px rgba(15, 23, 42, 0.06)',
                      cursor: 'pointer',
                      display: 'flex',
                      flexDirection: 'column',
                      justifyContent: 'space-between',
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 6 }}>
                      <span
                        style={{
                          fontSize: 10,
                          fontWeight: 700,
                          padding: '2px 7px',
                          borderRadius: 999,
                          backgroundColor: accent.bg,
                          color: accent.color,
                        }}
                      >
                        Stage {def?.stage_number ?? '?'}
                      </span>
                      <span style={{ fontSize: 10, fontWeight: 700, color: node.enabled ? '#166534' : '#64748B' }}>
                        #{idx + 1} {node.enabled ? '' : '· SKIP'}
                      </span>
                    </div>

                    <div style={{ fontSize: 13, fontWeight: 700, color: 'var(--color-navy)', whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                      {def?.name || node.widget_key}
                    </div>

                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: 11, color: 'var(--color-text-secondary)' }}>
                      <span>{overrideCount > 0 ? `${overrideCount} config param(s)` : def?.execution_mode || 'BUILTIN'}</span>
                      {canEditDraft && (
                        <div style={{ display: 'flex', gap: 3 }} onClick={(e) => e.stopPropagation()}>
                          {node.widget_key === 'file_upload' || node.widget_key === 'file_standardisation' ? (
                            <span style={{ fontSize: 9, fontWeight: 700, padding: '1px 6px', borderRadius: 999, backgroundColor: '#EFF6FF', color: '#1D4ED8' }}>
                              Locked · Required
                            </span>
                          ) : (
                            <>
                              <button type="button" title="Move Up" disabled={idx === 0} onClick={() => moveNode(idx, -1)} style={{ border: 'none', background: 'transparent', cursor: 'pointer', padding: 2 }}>
                                <ArrowUp size={11} />
                              </button>
                              <button type="button" title="Move Down" disabled={idx === nodes.length - 1} onClick={() => moveNode(idx, 1)} style={{ border: 'none', background: 'transparent', cursor: 'pointer', padding: 2 }}>
                                <ArrowDown size={11} />
                              </button>
                              <button type="button" title="Toggle" onClick={() => toggleNode(node.node_id)} style={{ border: 'none', background: 'transparent', cursor: 'pointer', padding: 2, fontSize: 10, fontWeight: 700 }}>
                                {node.enabled ? 'Skip' : 'On'}
                              </button>
                              <button type="button" title="Remove" onClick={() => removeNode(node.node_id)} style={{ border: 'none', background: 'transparent', cursor: 'pointer', padding: 2, color: '#DC2626' }}>
                                <Trash2 size={11} />
                              </button>
                            </>
                          )}
                        </div>
                      )}
                    </div>
                  </div>
                )
              })
            )}
          </div>
        </div>

        {/* Right Pane: Stage & Widget Inspector + CSI Flags */}
        <Card
          title={inspectorTab === 'settings' ? (selectedDef ? selectedDef.name : 'Node Inspector') : 'Partner CSI Flags'}
          action={
            <div style={{ display: 'flex', gap: 4 }}>
              <Button size="sm" variant={inspectorTab === 'settings' ? 'primary' : 'secondary'} onClick={() => setInspectorTab('settings')}>
                <Settings2 size={12} /> Node
              </Button>
              <Button size="sm" variant={inspectorTab === 'csi' ? 'primary' : 'secondary'} onClick={() => setInspectorTab('csi')}>
                CSI
              </Button>
            </div>
          }
        >
          {inspectorTab === 'settings' ? (
            !selectedNode || !selectedDef ? (
              <div style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>
                Click any node on the canvas to inspect and tune its parameters.
              </div>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: 12, maxHeight: 510, overflowY: 'auto' }}>
                <p style={{ margin: 0, fontSize: 12, color: 'var(--color-text-secondary)', lineHeight: 1.5 }}>
                  {selectedDef.description || 'Configures this pipeline step for the selected partner.'}
                </p>

                <details
                  style={{
                    borderRadius: 'var(--radius-sm)',
                    backgroundColor: 'var(--color-bg)',
                    border: '1px solid var(--color-border)',
                    padding: '6px 10px',
                    fontSize: 11,
                  }}
                >
                  <summary style={{ cursor: 'pointer', fontWeight: 600, color: 'var(--color-navy)' }}>
                    ⓘ Stage {selectedDef.stage_number} ({selectedDef.stage_name}) · {selectedDef.data_owner}
                  </summary>
                  <div style={{ marginTop: 6, display: 'flex', flexDirection: 'column', gap: 3, color: 'var(--color-text-secondary)' }}>
                    <div><strong>Inputs:</strong> {selectedDef.inputs_summary || 'Upstream rows'}</div>
                    <div><strong>Outputs:</strong> {selectedDef.outputs_summary || 'Processed rows'}</div>
                  </div>
                </details>

                {selectedNode.widget_key === 'file_upload' && (() => {
                  const activePartner = partners.find((p) => String(p.id) === partnerId)
                  if (!activePartner) return null
                  return (
                    <div
                      style={{
                        borderRadius: 'var(--radius-sm)',
                        border: '1px solid var(--color-border)',
                        backgroundColor: 'var(--color-bg)',
                        padding: '8px 10px',
                        fontSize: 11,
                        display: 'flex',
                        flexDirection: 'column',
                        gap: 4,
                      }}
                    >
                      <div style={{ color: 'var(--color-text-secondary)', fontWeight: 600 }}>Landing Folder</div>
                      <div style={{ fontFamily: 'monospace', color: 'var(--color-navy)', wordBreak: 'break-all' }}>
                        {activePartner.s3_landing_prefix || `partners/${activePartner.code.toLowerCase()}/inbox/`}
                      </div>
                      <div style={{ color: 'var(--color-text-secondary)', fontWeight: 600, marginTop: 4 }}>Delivery Schedule</div>
                      <div style={{ fontFamily: 'monospace', color: 'var(--color-navy)' }}>
                        {activePartner.delivery_schedule_cron || '0 6 * * 1 (Weekly / On-Demand)'}
                      </div>
                    </div>
                  )
                })()}

                {selectedNode.widget_key === 'client_rules' && (
                  <Select
                    label="Predefined RuleSet Version (Optional)"
                    value={String(selectedNode.settings_override?.preset_rule_set_id ?? '')}
                    disabled={!canEditDraft}
                    onChange={(e) =>
                      updateNodeSetting(
                        selectedNode.node_id,
                        'preset_rule_set_id',
                        e.target.value ? Number(e.target.value) : null,
                      )
                    }
                  >
                    <option value="">Auto (Active Partner / Global RuleSet)</option>
                    {sources.ruleSets.map((r) => (
                      <option key={r.id} value={r.id}>
                        v{r.version} · {r.name} ({r.status})
                      </option>
                    ))}
                  </Select>
                )}
                {selectedNode.widget_key === 'client_suppression' && (
                  <Select
                    label="Predefined Suppression List Version (Optional)"
                    value={String(selectedNode.settings_override?.preset_suppression_list_id ?? '')}
                    disabled={!canEditDraft}
                    onChange={(e) =>
                      updateNodeSetting(
                        selectedNode.node_id,
                        'preset_suppression_list_id',
                        e.target.value ? Number(e.target.value) : null,
                      )
                    }
                  >
                    <option value="">Default Active Product Suppression Lists</option>
                    {sources.suppressions.map((s) => (
                      <option key={s.id} value={s.id}>
                        v{s.version ?? 1} · {s.name} ({s.list_type} · {s.record_count} rows)
                      </option>
                    ))}
                  </Select>
                )}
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
                      const arrVal = Array.isArray(rawVal)
                        ? rawVal.map((s) => String(s).trim().toUpperCase()).filter(Boolean)
                        : String(rawVal || '')
                            .split(',')
                            .map((s) => s.trim().toUpperCase())
                            .filter(Boolean)
                      if (field.key === 'states') {
                        return (
                          <StateMultiSelect
                            key={field.key}
                            label="Target US States"
                            value={arrVal}
                            disabled={!canEditDraft}
                            onChange={(next) => updateNodeSetting(selectedNode.node_id, field.key, next)}
                          />
                        )
                      }
                      const listStr = arrVal.join(',')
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
              <div
                style={{
                  padding: 8,
                  borderRadius: 'var(--radius-sm)',
                  backgroundColor: '#EFF6FF',
                  border: '1px solid #BFDBFE',
                  fontSize: 11,
                  color: '#1E3A8A',
                  lineHeight: 1.4,
                }}
              >
                <strong>Partner-Level CSI Flags:</strong> Shared across all stages &amp; custom Python/SQL widgets for this partner bank.
              </div>
              {csiFlags.map((flag, idx) => {
                const scopeLabel = flag.flag_key.includes('NCOA')
                  ? 'Stage 4 · NCOA'
                  : flag.flag_key.includes('STATE')
                    ? 'Stage 5 · State Filter'
                    : 'Partner-wide'
                return (
                <div key={flag.flag_key} style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 6 }}>
                    <span style={{ fontSize: 11, fontWeight: 700, fontFamily: 'monospace' }}>{flag.flag_key}</span>
                    <span style={{ fontSize: 10, padding: '1px 6px', borderRadius: 999, backgroundColor: '#F1F5F9', color: '#475569' }}>
                      {scopeLabel}
                    </span>
                  </div>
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
                  ) : Array.isArray(flag.flag_value) && flag.flag_key.includes('STATE') ? (
                    <StateMultiSelect
                      label={flag.description || flag.flag_key}
                      value={flag.flag_value.map((s) => String(s))}
                      disabled={!canPublish}
                      onChange={(nextVal) =>
                        setCsiFlags((prev) =>
                          prev.map((item, i) => (i === idx ? { ...item, flag_value: nextVal } : item)),
                        )
                      }
                    />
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
                )
              })}
              {canPublish && csiFlags.length > 0 && (
                <Button variant="secondary" onClick={saveCsiFlags}>
                  Save CSI Flags
                </Button>
              )}
            </div>
          )}
        </Card>
      </div>

      {/* Bottom Collapsible Drawer 1: Pipeline Version History */}
      <div className="mf-card" style={{ padding: 0 }}>
        <button
          type="button"
          onClick={() => setShowHistory((s) => !s)}
          style={{
            width: '100%',
            padding: '12px 16px',
            border: 'none',
            background: 'transparent',
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            fontWeight: 700,
            fontSize: 13,
            cursor: 'pointer',
          }}
        >
          <span>Pipeline version history ({pipelines.length})</span>
          {showHistory ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
        </button>
        {showHistory && (
          <div style={{ padding: '0 16px 14px', display: 'flex', flexDirection: 'column', gap: 10 }}>
            <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', alignItems: 'center' }}>
              {pipelines.map((p) => (
                <div
                  key={p.id}
                  style={{
                    padding: '8px 12px',
                    borderRadius: 8,
                    border: p.id === activePipeId ? '1px solid var(--color-primary)' : '1px solid var(--color-border)',
                    backgroundColor: 'var(--color-bg)',
                    fontSize: 12,
                    display: 'flex',
                    alignItems: 'center',
                    gap: 8,
                  }}
                >
                  <div>
                    <strong>{p.name}</strong> · v{p.version} ({p.status}) · {p.nodes_json.filter((n) => n.enabled).length} active
                  </div>
                  <Button
                    size="sm"
                    variant="secondary"
                    title="View version details"
                    onClick={() => setInspectPipeId(inspectPipeId === p.id ? null : p.id)}
                  >
                    ⓘ
                  </Button>
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => {
                      setActivePipeId(p.id)
                      setPipeName(p.name)
                      setNodes(p.nodes_json.map((n, i) => ({ ...n, order: i + 1 })))
                      setSelectedNodeId(p.nodes_json[0]?.node_id || null)
                    }}
                  >
                    Load
                  </Button>
                </div>
              ))}
              <Button size="sm" variant="secondary" onClick={() => navigate('/versions')}>
                Manage Active &amp; Archived Versions →
              </Button>
            </div>
            {inspectPipeId !== null && (() => {
              const target = pipelines.find((p) => p.id === inspectPipeId)
              if (!target) return null
              return (
                <div style={{ padding: 10, borderRadius: 8, backgroundColor: '#F8FAFC', border: '1px solid var(--color-border)', fontSize: 11 }}>
                  <div style={{ fontWeight: 700, marginBottom: 4 }}>
                    Version Details: {target.name} v{target.version} ({target.status})
                  </div>
                  <div style={{ color: 'var(--color-text-secondary)' }}>
                    Steps: {target.nodes_json.map((n) => `${n.widget_key}${n.enabled ? '' : ' (SKIP)'}`).join(' → ')}
                  </div>
                </div>
              )
            })()}
          </div>
        )}
      </div>

      {/* Bottom Collapsible Drawer 2: Partner Configuration Sources */}
      <div className="mf-card" style={{ padding: 0 }}>
        <button
          type="button"
          onClick={() => setShowSources((s) => !s)}
          style={{
            width: '100%',
            padding: '12px 16px',
            border: 'none',
            background: 'transparent',
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            fontWeight: 700,
            fontSize: 13,
            cursor: 'pointer',
          }}
        >
          <span>Partner configuration sources</span>
          {showSources ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
        </button>
        {showSources && (
          <div style={{ padding: '0 16px 16px', display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))', gap: 12, fontSize: 12 }}>
            <div style={{ padding: 10, borderRadius: 8, border: '1px solid var(--color-border)', backgroundColor: 'var(--color-bg)' }}>
              <div style={{ fontWeight: 700, marginBottom: 4 }}>Published File Layouts ({sources.layouts.length})</div>
              {sources.layouts.slice(0, 3).map((l) => (
                <div key={l.id} style={{ color: 'var(--color-text-secondary)' }}>
                  v{l.version} · {l.name} {l.is_active ? '✓' : ''}
                </div>
              ))}
            </div>
            <div style={{ padding: 10, borderRadius: 8, border: '1px solid var(--color-border)', backgroundColor: 'var(--color-bg)' }}>
              <div style={{ fontWeight: 700, marginBottom: 4 }}>Rulesets ({sources.ruleSets.length})</div>
              {sources.ruleSets.slice(0, 3).map((r) => (
                <div key={r.id} style={{ color: 'var(--color-text-secondary)' }}>
                  v{r.version} · {r.name} ({r.status})
                </div>
              ))}
            </div>
            <div style={{ padding: 10, borderRadius: 8, border: '1px solid var(--color-border)', backgroundColor: 'var(--color-bg)' }}>
              <div style={{ fontWeight: 700, marginBottom: 4 }}>Suppression Lists ({sources.suppressions.length})</div>
              {sources.suppressions.slice(0, 3).map((s) => (
                <div key={s.id} style={{ color: 'var(--color-text-secondary)' }}>
                  {s.name} ({s.record_count} rows)
                </div>
              ))}
            </div>
            <div style={{ padding: 10, borderRadius: 8, border: '1px solid var(--color-border)', backgroundColor: 'var(--color-bg)' }}>
              <div style={{ fontWeight: 700, marginBottom: 4 }}>Campaigns ({sources.campaigns.length})</div>
              {sources.campaigns.slice(0, 3).map((c) => (
                <div key={c.id} style={{ color: 'var(--color-text-secondary)' }}>
                  {c.campaign_code} ({c.product_code})
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
