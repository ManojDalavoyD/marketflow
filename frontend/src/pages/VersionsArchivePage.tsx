import { useEffect, useState } from 'react'
import { Archive, Info, Trash2 } from 'lucide-react'
import { apiRequest } from '../api/client'
import { Button, Card, EmptyState, Modal, Select, StatusBadge, useToast } from '../components/ui'
import { isWriteRole } from '../config/rbac'
import { useAuth } from '../context/AuthContext'

interface VersionCatalogItem {
  entity_type: 'pipeline' | 'rule_set' | 'suppression_list' | 'widget'
  entity_id: number
  partner_id: number | null
  name: string
  version: number
  status: string
  created_at: string | null
  summary: string
  details: Record<string, unknown>
}

interface ArchiveLogItem {
  id: number
  entity_type: string
  entity_id: number
  partner_id: number | null
  name: string
  version: number
  action: string
  actor_email: string | null
  created_at: string | null
}

const ENTITY_LABELS: Record<string, string> = {
  pipeline: 'Pipeline',
  rule_set: 'RuleSet',
  suppression_list: 'Suppression List',
  widget: 'Custom Widget',
}

export function VersionsArchivePage() {
  const { user } = useAuth()
  const { notify } = useToast()
  const canEdit = isWriteRole(user?.role)

  const [items, setItems] = useState<VersionCatalogItem[]>([])
  const [logs, setLogs] = useState<ArchiveLogItem[]>([])
  const [statusTab, setStatusTab] = useState<'ALL' | 'ACTIVE' | 'ARCHIVED'>('ALL')
  const [typeFilter, setTypeFilter] = useState<'ALL' | 'pipeline' | 'rule_set' | 'suppression_list' | 'widget'>('ALL')
  const [inspectItem, setInspectItem] = useState<VersionCatalogItem | null>(null)
  const [busyKey, setBusyKey] = useState<string | null>(null)

  function loadCatalog() {
    apiRequest<{ items: VersionCatalogItem[]; archive_logs: ArchiveLogItem[] }>('/api/v1/versions/catalog')
      .then((res) => {
        setItems(res.items || [])
        setLogs(res.archive_logs || [])
      })
      .catch((err) => notify('error', err instanceof Error ? err.message : 'Failed to load versions'))
  }

  useEffect(loadCatalog, [])

  async function handleArchive(item: VersionCatalogItem) {
    const key = `${item.entity_type}-${item.entity_id}`
    setBusyKey(key)
    try {
      await apiRequest(`/api/v1/versions/${item.entity_type}/${item.entity_id}/archive`, { method: 'POST' })
      notify('success', `Archived ${ENTITY_LABELS[item.entity_type]} "${item.name}" v${item.version}`)
      if (inspectItem?.entity_id === item.entity_id && inspectItem?.entity_type === item.entity_type) {
        setInspectItem(null)
      }
      loadCatalog()
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Archive failed')
    } finally {
      setBusyKey(null)
    }
  }

  async function handleDelete(item: VersionCatalogItem) {
    const key = `${item.entity_type}-${item.entity_id}`
    setBusyKey(key)
    try {
      await apiRequest(`/api/v1/versions/${item.entity_type}/${item.entity_id}`, { method: 'DELETE' })
      notify('success', `Deleted archived ${ENTITY_LABELS[item.entity_type]} "${item.name}" v${item.version}`)
      if (inspectItem?.entity_id === item.entity_id && inspectItem?.entity_type === item.entity_type) {
        setInspectItem(null)
      }
      loadCatalog()
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Delete failed')
    } finally {
      setBusyKey(null)
    }
  }

  const visibleItems = items.filter((item) => {
    if (typeFilter !== 'ALL' && item.entity_type !== typeFilter) return false
    if (statusTab === 'ARCHIVED') return item.status === 'ARCHIVED'
    if (statusTab === 'ACTIVE') return item.status !== 'ARCHIVED'
    return true
  })

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>
      <div>
        <h1>Active &amp; Archived Versions</h1>
        <p style={{ color: 'var(--color-text-secondary)', fontSize: 13, marginTop: 4 }}>
          Inspect details, archive active Pipelines, RuleSets, and Suppression Lists, or permanently delete archived versions
        </p>
      </div>

      <Card
        title={`Version Catalog (${visibleItems.length})`}
        action={
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
            <Button size="sm" variant={statusTab === 'ALL' ? 'primary' : 'secondary'} onClick={() => setStatusTab('ALL')}>
              All ({items.length})
            </Button>
            <Button
              size="sm"
              variant={statusTab === 'ACTIVE' ? 'primary' : 'secondary'}
              onClick={() => setStatusTab('ACTIVE')}
            >
              Active / Draft ({items.filter((i) => i.status !== 'ARCHIVED').length})
            </Button>
            <Button
              size="sm"
              variant={statusTab === 'ARCHIVED' ? 'primary' : 'secondary'}
              onClick={() => setStatusTab('ARCHIVED')}
            >
              Archived ({items.filter((i) => i.status === 'ARCHIVED').length})
            </Button>
            <Select label="" value={typeFilter} onChange={(e) => setTypeFilter(e.target.value as typeof typeFilter)}>
              <option value="ALL">All Types</option>
              <option value="pipeline">Pipelines</option>
              <option value="rule_set">RuleSets</option>
              <option value="suppression_list">Suppression Lists</option>
              <option value="widget">Custom Widgets</option>
            </Select>
          </div>
        }
      >
        {visibleItems.length === 0 ? (
          <EmptyState title="No versions found" description="Try switching the status or type filter." />
        ) : (
          <div className="mf-table-wrap">
            <table className="mf-table">
              <thead>
                <tr>
                  <th>Type</th>
                  <th>Name</th>
                  <th>Version</th>
                  <th>Summary</th>
                  <th>Status</th>
                  <th>Created</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {visibleItems.map((item) => {
                  const key = `${item.entity_type}-${item.entity_id}`
                  return (
                    <tr key={key}>
                      <td style={{ fontWeight: 600 }}>{ENTITY_LABELS[item.entity_type] || item.entity_type}</td>
                      <td>
                        <div style={{ fontWeight: 600 }}>{item.name}</div>
                        <div style={{ fontSize: 11, color: 'var(--color-text-secondary)' }}>
                          ID #{item.entity_id}
                          {item.partner_id ? ` · Partner #${item.partner_id}` : ''}
                        </div>
                      </td>
                      <td>v{item.version}</td>
                      <td style={{ fontSize: 12 }}>{item.summary}</td>
                      <td>
                        <StatusBadge status={item.status} />
                      </td>
                      <td style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>
                        {item.created_at ? new Date(item.created_at).toLocaleString() : '—'}
                      </td>
                      <td>
                        <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                          <Button
                            size="sm"
                            variant="secondary"
                            title="Inspect version details"
                            onClick={() => setInspectItem(item)}
                          >
                            <Info size={13} /> Details
                          </Button>
                          {canEdit && item.status !== 'ARCHIVED' && (
                            <Button
                              size="sm"
                              variant="secondary"
                              loading={busyKey === key}
                              onClick={() => handleArchive(item)}
                            >
                              <Archive size={13} /> Archive
                            </Button>
                          )}
                          {canEdit && item.status === 'ARCHIVED' && (
                            <Button
                              size="sm"
                              variant="danger"
                              loading={busyKey === key}
                              onClick={() => handleDelete(item)}
                            >
                              <Trash2 size={13} /> Delete
                            </Button>
                          )}
                        </div>
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Card title={`RDS Archive & Deletion History (${logs.length})`}>
        {logs.length === 0 ? (
          <EmptyState title="No archive activity yet" description="Archived and deleted version snapshots are recorded here in RDS." />
        ) : (
          <div className="mf-table-wrap">
            <table className="mf-table">
              <thead>
                <tr>
                  <th>Action</th>
                  <th>Type</th>
                  <th>Name</th>
                  <th>Version</th>
                  <th>Actor</th>
                  <th>Timestamp</th>
                </tr>
              </thead>
              <tbody>
                {logs.map((log) => (
                  <tr key={log.id}>
                    <td>
                      <StatusBadge status={log.action} />
                    </td>
                    <td>{ENTITY_LABELS[log.entity_type] || log.entity_type}</td>
                    <td>{log.name}</td>
                    <td>v{log.version}</td>
                    <td style={{ fontSize: 12 }}>{log.actor_email || '—'}</td>
                    <td style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>
                      {log.created_at ? new Date(log.created_at).toLocaleString() : '—'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Modal
        open={inspectItem !== null}
        title={
          inspectItem
            ? `${ENTITY_LABELS[inspectItem.entity_type]} Details — ${inspectItem.name} (v${inspectItem.version})`
            : 'Version Details'
        }
        onClose={() => setInspectItem(null)}
      >
        {inspectItem && (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', fontSize: 12 }}>
              <span>
                Status: <StatusBadge status={inspectItem.status} />
              </span>
              <span style={{ color: 'var(--color-text-secondary)' }}>{inspectItem.summary}</span>
            </div>
            <div
              style={{
                maxHeight: 380,
                overflowY: 'auto',
                display: 'flex',
                flexDirection: 'column',
                gap: 12,
                fontSize: 12,
              }}
            >
              {Array.isArray((inspectItem.details as Record<string, unknown>)?.nodes) ? (
                <div className="mf-table-wrap">
                  <table className="mf-table">
                    <thead>
                      <tr>
                        <th>Order</th>
                        <th>Stage</th>
                        <th>Widget</th>
                        <th>Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {((inspectItem.details as Record<string, unknown>).nodes as Array<Record<string, unknown>>).map((n, idx) => (
                        <tr key={idx}>
                          <td>{idx + 1}</td>
                          <td>Stage {String(n.stage_number ?? '—')}</td>
                          <td style={{ fontWeight: 600 }}>{String(n.label || n.widget_key || 'Widget')}</td>
                          <td>
                            <StatusBadge status={n.enabled === false ? 'PAUSED' : 'ACTIVE'} />
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                  <div
                    style={{
                      display: 'grid',
                      gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))',
                      gap: 10,
                      padding: 12,
                      borderRadius: 8,
                      backgroundColor: '#F8FAFC',
                      border: '1px solid var(--color-border)',
                    }}
                  >
                    {Object.entries((inspectItem.details || {}) as Record<string, unknown>)
                      .filter(([, v]) => v === null || typeof v !== 'object')
                      .map(([k, v]) => (
                        <div key={k}>
                          <div style={{ fontSize: 11, color: 'var(--color-text-secondary)', textTransform: 'capitalize' }}>
                            {k.replace(/_/g, ' ')}
                          </div>
                          <div style={{ fontWeight: 600 }}>{v === null || v === undefined ? '—' : String(v)}</div>
                        </div>
                      ))}
                  </div>
                  {Object.entries((inspectItem.details || {}) as Record<string, unknown>)
                    .filter(([, v]) => v !== null && typeof v === 'object')
                    .map(([section, val]) => (
                      <div
                        key={section}
                        style={{
                          padding: 12,
                          borderRadius: 8,
                          backgroundColor: '#F8FAFC',
                          border: '1px solid var(--color-border)',
                        }}
                      >
                        <div style={{ fontWeight: 700, marginBottom: 6, textTransform: 'capitalize', color: 'var(--color-navy)' }}>
                          {section.replace(/_/g, ' ')}
                        </div>
                        {Array.isArray(val) ? (
                          <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
                            {val.length === 0 ? (
                              <span style={{ color: 'var(--color-text-secondary)' }}>None</span>
                            ) : (
                              val.map((row, idx) => (
                                <div key={idx} style={{ padding: '4px 8px', background: '#FFF', borderRadius: 6, border: '1px solid var(--color-border)' }}>
                                  {typeof row === 'object' && row !== null
                                    ? Object.entries(row as Record<string, unknown>)
                                        .map(([rk, rv]) => `${rk.replace(/_/g, ' ')}: ${String(rv)}`)
                                        .join(' · ')
                                    : String(row)}
                                </div>
                              ))
                            )}
                          </div>
                        ) : (
                          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))', gap: 8 }}>
                            {Object.entries(val as Record<string, unknown>).map(([sk, sv]) => (
                              <div key={sk}>
                                <div style={{ fontSize: 11, color: 'var(--color-text-secondary)', textTransform: 'capitalize' }}>
                                  {sk.replace(/_/g, ' ')}
                                </div>
                                <div style={{ fontWeight: 600 }}>
                                  {typeof sv === 'object' && sv !== null
                                    ? Object.entries(sv as Record<string, unknown>)
                                        .map(([ik, iv]) => `${ik}: ${String(iv)}`)
                                        .join(', ')
                                    : String(sv ?? '—')}
                                </div>
                              </div>
                            ))}
                          </div>
                        )}
                      </div>
                    ))}
                </div>
              )}
            </div>
            <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 8 }}>
              {canEdit && inspectItem.status !== 'ARCHIVED' && (
                <Button variant="secondary" onClick={() => handleArchive(inspectItem)}>
                  <Archive size={14} /> Archive Version
                </Button>
              )}
              {canEdit && inspectItem.status === 'ARCHIVED' && (
                <Button variant="danger" onClick={() => handleDelete(inspectItem)}>
                  <Trash2 size={14} /> Delete Archived Version
                </Button>
              )}
              <Button variant="secondary" onClick={() => setInspectItem(null)}>
                Close
              </Button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  )
}
