import { useEffect, useState, type FormEvent } from 'react'
import { apiRequest } from '../api/client'
import { Button, Card, EmptyState, FileDropzone, Input, Select, StatusBadge, useToast } from '../components/ui'
import { useAuth } from '../context/AuthContext'

const US_STATES: Array<[string, string]> = [
  ['AL', 'Alabama'], ['AK', 'Alaska'], ['AZ', 'Arizona'], ['AR', 'Arkansas'], ['CA', 'California'],
  ['CO', 'Colorado'], ['CT', 'Connecticut'], ['DE', 'Delaware'], ['DC', 'District of Columbia'], ['FL', 'Florida'],
  ['GA', 'Georgia'], ['HI', 'Hawaii'], ['ID', 'Idaho'], ['IL', 'Illinois'], ['IN', 'Indiana'],
  ['IA', 'Iowa'], ['KS', 'Kansas'], ['KY', 'Kentucky'], ['LA', 'Louisiana'], ['ME', 'Maine'],
  ['MD', 'Maryland'], ['MA', 'Massachusetts'], ['MI', 'Michigan'], ['MN', 'Minnesota'], ['MS', 'Mississippi'],
  ['MO', 'Missouri'], ['MT', 'Montana'], ['NE', 'Nebraska'], ['NV', 'Nevada'], ['NH', 'New Hampshire'],
  ['NJ', 'New Jersey'], ['NM', 'New Mexico'], ['NY', 'New York'], ['NC', 'North Carolina'], ['ND', 'North Dakota'],
  ['OH', 'Ohio'], ['OK', 'Oklahoma'], ['OR', 'Oregon'], ['PA', 'Pennsylvania'], ['RI', 'Rhode Island'],
  ['SC', 'South Carolina'], ['SD', 'South Dakota'], ['TN', 'Tennessee'], ['TX', 'Texas'], ['UT', 'Utah'],
  ['VT', 'Vermont'], ['VA', 'Virginia'], ['WA', 'Washington'], ['WV', 'West Virginia'], ['WI', 'Wisconsin'],
  ['WY', 'Wyoming'],
]

interface SuppressionListItem {
  id: number
  list_type: string
  version: number
  name: string
  product_code: string | null
  source_system: string
  status: string
  record_count: number
}

interface ExclusionItem {
  id: number
  product_code: string
  excluded_state: string
  reason: string
  valid_until: string | null
}

export function SuppressionPage() {
  const { user } = useAuth()
  const { notify } = useToast()
  const today = new Date().toLocaleDateString('en-CA')
  const [lists, setLists] = useState<SuppressionListItem[]>([])
  const [exclusions, setExclusions] = useState<ExclusionItem[]>([])

  const [productCode, setProductCode] = useState('TERM_LIFE')
  const [selectedStates, setSelectedStates] = useState<string[]>(['NY'])
  const [stateSearch, setStateSearch] = useState('')
  const [stateDropdownOpen, setStateDropdownOpen] = useState(false)
  const [reason, setReason] = useState('Product not filed in state')
  const [validUntil, setValidUntil] = useState('')

  const [listType, setListType] = useState('DO_NOT_MAIL')
  const [sourceMode, setSourceMode] = useState<'database' | 'csv'>('database')
  const [listName, setListName] = useState('Acxiom / CRM Sync List')
  const [listProductCode, setListProductCode] = useState('')
  const [suppFile, setSuppFile] = useState<File | null>(null)
  const [sampleEntry, setSampleEntry] = useState('JANE,DOE,99 ELM ST,60601')

  function load() {
    apiRequest<SuppressionListItem[]>('/api/v1/suppression/lists').then(setLists)
    apiRequest<ExclusionItem[]>('/api/v1/suppression/exclusions').then(setExclusions)
  }

  useEffect(load, [])

  async function addExclusion(e: FormEvent) {
    e.preventDefault()
    if (selectedStates.length === 0) {
      notify('error', 'Select at least one US state to exclude.')
      return
    }
    try {
      await apiRequest('/api/v1/suppression/exclusions/bulk', {
        method: 'POST',
        body: JSON.stringify({
          product_code: productCode,
          excluded_states: selectedStates,
          reason,
          valid_until: validUntil || null,
        }),
      })
      notify('success', `Saved state exclusion rules for ${selectedStates.join(', ')}`)
      setStateDropdownOpen(false)
      load()
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Failed to create exclusion')
    }
  }

  async function removeExclusion(id: number) {
    try {
      await apiRequest(`/api/v1/suppression/exclusions/${id}`, { method: 'DELETE' })
      notify('success', 'State exclusion removed')
      load()
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Failed to remove exclusion')
    }
  }

  const requiresProductScope = listType === 'EXISTING_CUSTOMER' || listType === 'PRIOR_RESPONDER'

  async function addSuppressionList(e: FormEvent) {
    e.preventDefault()
    try {
      const effectiveProduct =
        requiresProductScope && listProductCode.trim() ? listProductCode.trim().toUpperCase() : null
      if (sourceMode === 'database') {
        const fd = new FormData()
        fd.append('list_type', listType)
        fd.append('name', listName)
        if (effectiveProduct) {
          fd.append('product_code', effectiveProduct)
        }
        await apiRequest('/api/v1/suppression/sync-source', {
          method: 'POST',
          body: fd,
        })
      } else if (suppFile) {
        const fd = new FormData()
        fd.append('list_type', listType)
        fd.append('name', listName)
        if (effectiveProduct) {
          fd.append('product_code', effectiveProduct)
        }
        fd.append('file', suppFile)
        await apiRequest('/api/v1/suppression/lists/upload', {
          method: 'POST',
          body: fd,
        })
        setSuppFile(null)
      } else {
        const entries = sampleEntry
          .split('\n')
          .map((line) => line.trim())
          .filter(Boolean)
          .map((line) => {
            const [fn, ln, addr, zip5] = line.split(',').map((s) => s.trim())
            return { std_first_name: fn, std_last_name: ln, std_address_line_1: addr, zip5 }
          })
        await apiRequest('/api/v1/suppression/lists', {
          method: 'POST',
          body: JSON.stringify({
            list_type: listType,
            name: listName,
            product_code: effectiveProduct,
            entries,
          }),
        })
      }
      notify('success', 'Suppression list submitted for maker-checker approval')
      load()
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Failed to upload suppression list')
    }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>
      <div>
        <h1>Suppression Lists & Regulatory Exclusions</h1>
        <p style={{ color: 'var(--color-text-secondary)', fontSize: 13, marginTop: 4 }}>
          Maintain do-not-mail, deceased, existing customer & prior responder lists plus state/product rules
        </p>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(360px, 1fr))', gap: 24 }}>
        <Card title="Upload Suppression List (Maker-Checker)">
          <form onSubmit={addSuppressionList} style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            <Select label="List Type" value={listType} onChange={(e) => setListType(e.target.value)}>
              <option value="DO_NOT_MAIL">DO_NOT_MAIL</option>
              <option value="DECEASED">DECEASED</option>
              <option value="EXISTING_CUSTOMER">EXISTING_CUSTOMER</option>
              <option value="PRIOR_RESPONDER">PRIOR_RESPONDER</option>
            </Select>
            <Select label="Data Source" value={sourceMode} onChange={(e) => setSourceMode(e.target.value as 'database' | 'csv')}>
              <option value="database">
                {requiresProductScope
                  ? 'Use LBG Company CRM RDS (Internal DB)'
                  : 'Use Acxiom Vendor RDS (Separate External DB)'}
              </option>
              <option value="csv">Upload CSV File</option>
            </Select>
            <Input label="List Name" value={listName} onChange={(e) => setListName(e.target.value)} required />
            {requiresProductScope && (
              <Input
                label="Product Scope (optional, blank = All Products)"
                placeholder="e.g. TERM_LIFE"
                value={listProductCode}
                onChange={(e) => setListProductCode(e.target.value)}
              />
            )}
            {sourceMode === 'csv' && (
              <>
                <FileDropzone file={suppFile} onFileSelect={setSuppFile} />
                {!suppFile && (
                  <Input
                    label="Or Quick Entry (FIRST,LAST,ADDRESS,ZIP5)"
                    value={sampleEntry}
                    onChange={(e) => setSampleEntry(e.target.value)}
                  />
                )}
              </>
            )}
            <Button type="submit">
              {sourceMode === 'database' ? 'Sync from RDS & Submit for Approval' : 'Submit List for Approval'}
            </Button>
          </form>
        </Card>

        <Card title="Add State / Product Exclusion (Multi-State)">
          <form onSubmit={addExclusion} style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            <Input label="Product Code" value={productCode} onChange={(e) => setProductCode(e.target.value)} required />

            <div className="mf-field">
              <label className="mf-label">Excluded US States ({selectedStates.length} selected)</label>
              <button
                type="button"
                className="mf-select"
                style={{ textAlign: 'left', cursor: 'pointer', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}
                onClick={() => setStateDropdownOpen((o) => !o)}
              >
                <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                  {selectedStates.length === 0 ? 'Select US states...' : selectedStates.join(', ')}
                </span>
                <span>{stateDropdownOpen ? '▲' : '▼'}</span>
              </button>
              {stateDropdownOpen && (
                <div
                  style={{
                    marginTop: 6,
                    padding: 10,
                    border: '1px solid var(--color-border)',
                    borderRadius: 8,
                    backgroundColor: '#FFFFFF',
                    display: 'flex',
                    flexDirection: 'column',
                    gap: 8,
                  }}
                >
                  <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
                    <Input
                      label=""
                      placeholder="Filter states (e.g. NY, Florida)..."
                      value={stateSearch}
                      onChange={(e) => setStateSearch(e.target.value)}
                    />
                    <Button
                      type="button"
                      variant="secondary"
                      onClick={() => setSelectedStates(US_STATES.map(([code]) => code))}
                    >
                      All
                    </Button>
                    <Button type="button" variant="secondary" onClick={() => setSelectedStates([])}>
                      Clear
                    </Button>
                  </div>
                  <div
                    style={{
                      display: 'grid',
                      gridTemplateColumns: 'repeat(3, 1fr)',
                      gap: 6,
                      maxHeight: 180,
                      overflowY: 'auto',
                    }}
                  >
                    {US_STATES.filter(
                      ([code, name]) =>
                        !stateSearch.trim() ||
                        code.toLowerCase().includes(stateSearch.toLowerCase()) ||
                        name.toLowerCase().includes(stateSearch.toLowerCase()),
                    ).map(([code, name]) => {
                      const checked = selectedStates.includes(code)
                      return (
                        <label
                          key={code}
                          style={{ fontSize: 12, display: 'flex', alignItems: 'center', gap: 6, cursor: 'pointer' }}
                        >
                          <input
                            type="checkbox"
                            checked={checked}
                            onChange={() =>
                              setSelectedStates((prev) =>
                                checked ? prev.filter((s) => s !== code) : [...prev, code],
                              )
                            }
                          />
                          <span>
                            <strong>{code}</strong> · {name}
                          </span>
                        </label>
                      )
                    })}
                  </div>
                </div>
              )}
            </div>

            <Input label="Regulatory Reason" value={reason} onChange={(e) => setReason(e.target.value)} required />
            <Input
              label="Active Until (optional expiry date)"
              type="date"
              min={today}
              value={validUntil}
              onChange={(e) => setValidUntil(e.target.value)}
            />
            <Button type="submit" variant="secondary">
              Save Exclusion Rules ({selectedStates.length} States)
            </Button>
          </form>
        </Card>
      </div>

      <Card title="Suppression Lists">
        {lists.length === 0 ? (
          <EmptyState title="No suppression lists" description="Upload a suppression list above." />
        ) : (
          <div className="mf-table-wrap">
            <table className="mf-table">
              <thead>
                <tr><th>ID</th><th>Type</th><th>Name</th><th>Source</th><th>Product Scope</th><th>Version</th><th>Records</th><th>Status</th></tr>
              </thead>
              <tbody>
                {lists.map((l) => (
                  <tr key={l.id}>
                    <td>#{l.id}</td><td style={{ fontWeight: 600 }}>{l.list_type}</td><td>{l.name}</td>
                    <td style={{ fontSize: 12 }}>{l.source_system}</td>
                    <td>{l.product_code || 'All Products'}</td>
                    <td>v{l.version}</td><td>{l.record_count}</td><td><StatusBadge status={l.status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Card title="State / Product Regulatory Exclusions">
        {exclusions.length === 0 ? (
          <EmptyState title="No state exclusions" description="Add a state/product exclusion above." />
        ) : (
          <div className="mf-table-wrap">
            <table className="mf-table">
              <thead>
                <tr><th>Product</th><th>State</th><th>Reason</th><th>Valid Until</th>{(user?.role === 'Admin' || user?.role === 'Data Operations') && <th>Action</th>}</tr>
              </thead>
              <tbody>
                {exclusions.map((ex) => (
                  <tr key={ex.id}>
                    <td style={{ fontWeight: 600 }}>{ex.product_code}</td>
                    <td><StatusBadge status={ex.excluded_state} /></td>
                    <td>{ex.reason}</td>
                    <td style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>{ex.valid_until || 'Permanent'}</td>
                    {(user?.role === 'Admin' || user?.role === 'Data Operations') && (
                      <td>
                        <button
                          type="button"
                          onClick={() => removeExclusion(ex.id)}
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
                      </td>
                    )}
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
