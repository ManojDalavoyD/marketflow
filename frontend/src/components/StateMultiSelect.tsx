import { useState } from 'react'
import { Button, Input } from './ui'

export const US_STATES: Array<[string, string]> = [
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

interface StateMultiSelectProps {
  label: string
  value: string[]
  disabled?: boolean
  onChange: (next: string[]) => void
}

export function StateMultiSelect({ label, value, disabled = false, onChange }: StateMultiSelectProps) {
  const [open, setOpen] = useState(false)
  const [search, setSearch] = useState('')
  const selected = value.map((s) => s.trim().toUpperCase()).filter(Boolean)

  return (
    <div className="mf-field">
      <label className="mf-label">
        {label} ({selected.length} selected)
      </label>
      <button
        type="button"
        className="mf-select"
        disabled={disabled}
        style={{
          textAlign: 'left',
          cursor: disabled ? 'not-allowed' : 'pointer',
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
        }}
        onClick={() => !disabled && setOpen((o) => !o)}
      >
        <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
          {selected.length === 0 ? 'Select US states...' : selected.join(', ')}
        </span>
        <span>{open ? '▲' : '▼'}</span>
      </button>
      {open && !disabled && (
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
          <div style={{ display: 'flex', gap: 6, alignItems: 'center' }}>
            <Input
              label=""
              placeholder="Filter states (e.g. NY, Texas)..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
            <Button
              type="button"
              size="sm"
              variant="secondary"
              onClick={() => onChange(US_STATES.map(([code]) => code))}
            >
              All
            </Button>
            <Button type="button" size="sm" variant="secondary" onClick={() => onChange([])}>
              Clear
            </Button>
          </div>
          <div
            style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(2, 1fr)',
              gap: 6,
              maxHeight: 190,
              overflowY: 'auto',
            }}
          >
            {US_STATES.filter(
              ([code, name]) =>
                !search.trim() ||
                code.toLowerCase().includes(search.toLowerCase()) ||
                name.toLowerCase().includes(search.toLowerCase()),
            ).map(([code, name]) => {
              const checked = selected.includes(code)
              return (
                <label
                  key={code}
                  style={{ fontSize: 11, display: 'flex', alignItems: 'center', gap: 6, cursor: 'pointer' }}
                >
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() =>
                      onChange(checked ? selected.filter((s) => s !== code) : [...selected, code])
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
  )
}
