import { useEffect, useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { CheckCircle2, FileCheck2, XCircle, ArrowRight } from 'lucide-react'
import { apiRequest } from '../api/client'
import { Button, Card, FileDropzone, Input, Select, StatusBadge, useToast } from '../components/ui'

interface PartnerOption {
  id: number
  code: string
  name: string
}

interface IntakeCheckItem {
  check: string
  passed: boolean
  detail: string
}

interface IntakeCheckResult {
  id: number
  partner_id: number
  file_name: string
  file_size_bytes: number
  encoding: string
  delimiter: string
  column_count: number
  row_count_preview: number
  detected_headers: string[]
  sha256_hash: string
  status: 'READY_FOR_INTAKE' | 'REJECTED'
  message: string
  checks_json: IntakeCheckItem[]
  created_at: string
}

export function IntakePage() {
  const { notify } = useToast()
  const navigate = useNavigate()
  const [partners, setPartners] = useState<PartnerOption[]>([])
  const [partnerId, setPartnerId] = useState('')
  const [expectedPattern, setExpectedPattern] = useState('.*\\.(csv|xlsx)$')
  const [delimiter, setDelimiter] = useState(',')
  const [encoding, setEncoding] = useState('utf-8')
  const [expectedCols, setExpectedCols] = useState('0')
  const [file, setFile] = useState<File | null>(null)
  const [checking, setChecking] = useState(false)
  const [result, setResult] = useState<IntakeCheckResult | null>(null)
  const [recent, setRecent] = useState<IntakeCheckResult[]>([])

  function loadHistory(pid?: string) {
    const qs = pid ? `?partner_id=${pid}&limit=15` : '?limit=15'
    apiRequest<IntakeCheckResult[]>(`/api/v1/intake/checks${qs}`)
      .then(setRecent)
      .catch(() => setRecent([]))
  }

  useEffect(() => {
    apiRequest<PartnerOption[]>('/api/v1/partners').then((list) => {
      setPartners(list)
      if (list.length > 0) {
        const firstId = String(list[0].id)
        setPartnerId(firstId)
        loadHistory(firstId)
      }
    })
  }, [])

  async function handlePreCheck(e: FormEvent) {
    e.preventDefault()
    if (!partnerId || !file) {
      notify('error', 'Select a partner and a file to validate')
      return
    }
    setChecking(true)
    try {
      const fd = new FormData()
      fd.append('partner_id', partnerId)
      fd.append('expected_pattern', expectedPattern)
      fd.append('delimiter', delimiter)
      fd.append('encoding', encoding)
      fd.append('expected_column_count', expectedCols || '0')
      fd.append('file', file)
      const res = await apiRequest<IntakeCheckResult>('/api/v1/intake/check', {
        method: 'POST',
        body: fd,
      })
      setResult(res)
      loadHistory(partnerId)
      if (res.status === 'READY_FOR_INTAKE') {
        notify('success', 'File ready for intake')
      } else {
        notify('error', res.message)
      }
    } catch (err) {
      notify('error', err instanceof Error ? err.message : 'Intake check failed')
    } finally {
      setChecking(false)
    }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: 24 }}>
      <div>
        <h1>File Intake &amp; Pre-Pipeline Validation</h1>
        <p style={{ color: 'var(--color-text-secondary)', fontSize: 13, marginTop: 4 }}>
          Dedicated Widget 1 pre-check: validate filename pattern, encoding, delimiter, column count &amp; duplicate SHA-256 before running the pipeline
        </p>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(380px, 1fr))', gap: 24 }}>
        <Card title="1. File Upload Pre-Check">
          <form onSubmit={handlePreCheck} style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
            <Select
              label="Partner Bank"
              value={partnerId}
              onChange={(e) => {
                setPartnerId(e.target.value)
                loadHistory(e.target.value)
              }}
              required
            >
              {partners.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name} ({p.code})
                </option>
              ))}
            </Select>

            <Input
              label="Expected Filename Regex Pattern"
              value={expectedPattern}
              onChange={(e) => setExpectedPattern(e.target.value)}
            />

            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr 1fr', gap: 12 }}>
              <Select label="Delimiter" value={delimiter} onChange={(e) => setDelimiter(e.target.value)}>
                <option value=",">Comma (,)</option>
                <option value="|">Pipe (|)</option>
                <option value={'\t'}>Tab (\t)</option>
                <option value=";">Semicolon (;)</option>
              </Select>
              <Select label="Encoding" value={encoding} onChange={(e) => setEncoding(e.target.value)}>
                <option value="utf-8">UTF-8</option>
                <option value="latin-1">Latin-1</option>
              </Select>
              <Input
                label="Expected Cols (0=auto)"
                type="number"
                min={0}
                value={expectedCols}
                onChange={(e) => setExpectedCols(e.target.value)}
              />
            </div>

            <FileDropzone file={file} onFileSelect={setFile} />

            <Button type="submit" loading={checking}>
              <FileCheck2 size={15} /> Run Intake Pre-Check
            </Button>
          </form>
        </Card>

        <Card title="Intake Validation Result">
          {!result ? (
            <div style={{ color: 'var(--color-text-secondary)', fontSize: 13 }}>
              Upload a CSV or Excel file and click <strong>Run Intake Pre-Check</strong> to verify it is ready for the pipeline.
            </div>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
              <div
                style={{
                  padding: 16,
                  borderRadius: 'var(--radius-md)',
                  border: `1px solid ${result.status === 'READY_FOR_INTAKE' ? 'var(--color-success)' : 'var(--color-danger)'}`,
                  backgroundColor:
                    result.status === 'READY_FOR_INTAKE' ? 'var(--color-success-bg)' : 'var(--color-danger-bg)',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  gap: 12,
                  flexWrap: 'wrap',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: 10 }}>
                  {result.status === 'READY_FOR_INTAKE' ? (
                    <CheckCircle2 size={20} color="var(--color-success)" />
                  ) : (
                    <XCircle size={20} color="var(--color-danger)" />
                  )}
                  <div>
                    <div style={{ fontWeight: 700, fontSize: 15 }}>
                      {result.status === 'READY_FOR_INTAKE' ? 'File Ready for Intake' : 'Rejected at Intake'}
                    </div>
                    <div style={{ fontSize: 12, color: 'var(--color-text-secondary)', marginTop: 2 }}>
                      {result.message}
                    </div>
                  </div>
                </div>
                {result.status === 'READY_FOR_INTAKE' && (
                  <Button
                    type="button"
                    onClick={() => navigate('/upload')}
                  >
                    Proceed to New Job <ArrowRight size={14} />
                  </Button>
                )}
              </div>

              <div className="mf-table-wrap">
                <table className="mf-table">
                  <thead>
                    <tr>
                      <th>Check</th>
                      <th>Status</th>
                      <th>Detail</th>
                    </tr>
                  </thead>
                  <tbody>
                    {result.checks_json.map((c) => (
                      <tr key={c.check}>
                        <td style={{ fontWeight: 600 }}>{c.check}</td>
                        <td>
                          <StatusBadge status={c.passed ? 'OK' : 'STOP'} />
                        </td>
                        <td style={{ fontSize: 12 }}>{c.detail}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {result.detected_headers.length > 0 && (
                <div>
                  <div style={{ fontSize: 12, fontWeight: 600, marginBottom: 6 }}>
                    Detected Columns ({result.column_count})
                  </div>
                  <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                    {result.detected_headers.map((h) => (
                      <span
                        key={h}
                        style={{
                          padding: '3px 8px',
                          borderRadius: 6,
                          backgroundColor: 'var(--color-bg)',
                          border: '1px solid var(--color-border)',
                          fontFamily: 'monospace',
                          fontSize: 12,
                        }}
                      >
                        {h}
                      </span>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </Card>
      </div>

      <Card title="Recent File Intake Checks">
        <div className="mf-table-wrap">
          <table className="mf-table">
            <thead>
              <tr>
                <th>ID</th>
                <th>File</th>
                <th>Size</th>
                <th>Rows</th>
                <th>Cols</th>
                <th>Status</th>
                <th>Message</th>
              </tr>
            </thead>
            <tbody>
              {recent.map((r) => (
                <tr key={r.id}>
                  <td>#{r.id}</td>
                  <td style={{ fontWeight: 600 }}>{r.file_name}</td>
                  <td>{r.file_size_bytes.toLocaleString()} B</td>
                  <td>{r.row_count_preview.toLocaleString()}</td>
                  <td>{r.column_count}</td>
                  <td>
                    <StatusBadge status={r.status === 'READY_FOR_INTAKE' ? 'COMPLETED' : 'FAILED'} />
                  </td>
                  <td style={{ fontSize: 12 }}>{r.message}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  )
}
