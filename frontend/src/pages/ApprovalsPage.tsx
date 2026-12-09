import { useEffect, useState } from 'react'
import { apiRequest } from '../api/client'
import { Button, Card, EmptyState, StatusBadge, useToast } from '../components/ui'
import { isWriteRole } from '../config/rbac'
import { useAuth } from '../context/AuthContext'

interface ApprovalItem {
  id: number
  request_type: string
  entity_type: string
  entity_id: string
  partner_id: number | null
  status: string
  maker_user_id: number
  maker_email: string
  maker_comment: string | null
  checker_email: string | null
  checker_comment: string | null
  created_at: string
}

export function ApprovalsPage() {
  const { user } = useAuth()
  const { notify } = useToast()
  const [items, setItems] = useState<ApprovalItem[]>([])

  function load() {
    apiRequest<ApprovalItem[]>('/api/v1/approvals').then(setItems)
  }

  useEffect(load, [])

  async function decide(id: number, approve: boolean) {
    try {
      await apiRequest(`/api/v1/approvals/${id}/decide`, {
        method: 'POST',
        body: JSON.stringify({
          approve,
          comment: approve ? 'Approved via Maker-Checker Queue' : 'Rejected via Maker-Checker Queue',
        }),
      })
      notify('success', approve ? 'Request approved and applied' : 'Request rejected')
      load()
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Decision failed')
    }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>
      <div>
        <h1>Maker-Checker Approvals Queue</h1>
        <p style={{ color: 'var(--color-text-secondary)', fontSize: 13, marginTop: 4 }}>
          Second-person sign-off for rule changes, tolerance edits, suppression uploads & stopped-run overrides
        </p>
      </div>

      <Card title="Approval Requests">
        {items.length === 0 ? (
          <EmptyState title="No approval requests" description="Sensitive changes submitted for review will appear here." />
        ) : (
          <div className="mf-table-wrap">
            <table className="mf-table">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>Type</th>
                  <th>Target</th>
                  <th>Maker</th>
                  <th>Comment</th>
                  <th>Status</th>
                  <th>Decision</th>
                </tr>
              </thead>
              <tbody>
                {items.map((a) => {
                  const isSelf = user?.id === a.maker_user_id
                  return (
                    <tr key={a.id}>
                      <td>#{a.id}</td>
                      <td style={{ fontWeight: 600 }}>{a.request_type}</td>
                      <td>{a.entity_type}:{a.entity_id}</td>
                      <td>{a.maker_email}</td>
                      <td>{a.maker_comment || '—'}</td>
                      <td><StatusBadge status={a.status} /></td>
                      <td>
                        {a.status === 'PENDING' ? (
                          isWriteRole(user?.role) ? (
                            <div style={{ display: 'flex', gap: 8 }}>
                              <Button
                                size="sm"
                                disabled={isSelf}
                                title={isSelf ? 'Maker cannot approve own request' : ''}
                                onClick={() => decide(a.id, true)}
                              >
                                Approve
                              </Button>
                              <Button
                                size="sm"
                                variant="danger"
                                disabled={isSelf}
                                onClick={() => decide(a.id, false)}
                              >
                                Reject
                              </Button>
                            </div>
                          ) : (
                            <span style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>
                              Awaiting Checker
                            </span>
                          )
                        ) : (
                          <span style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>
                            By {a.checker_email}
                          </span>
                        )}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  )
}
