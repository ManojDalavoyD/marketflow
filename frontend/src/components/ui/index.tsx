import { createContext, useContext, useState, type ButtonHTMLAttributes, type InputHTMLAttributes, type ReactNode, type SelectHTMLAttributes } from 'react'
import { AlertCircle, CheckCircle2, Info, UploadCloud, X } from 'lucide-react'

/* ---------- Buttons ---------- */
interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'secondary' | 'danger'
  size?: 'md' | 'sm'
  loading?: boolean
}

export function Button({
  variant = 'primary',
  size = 'md',
  loading = false,
  children,
  className = '',
  disabled,
  ...rest
}: ButtonProps) {
  const cls = `mf-btn mf-btn-${variant} ${size === 'sm' ? 'mf-btn-sm' : ''} ${className}`.trim()
  return (
    <button className={cls} disabled={disabled || loading} {...rest}>
      {loading ? 'Working...' : children}
    </button>
  )
}

/* ---------- Form Inputs ---------- */
interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  label: string
  error?: string
}

export function Input({ label, error, className = '', ...rest }: InputProps) {
  return (
    <div className="mf-field">
      <label className="mf-label">
        {label} {rest.required && <span style={{ color: 'var(--color-danger)' }}>*</span>}
      </label>
      <input className={`mf-input ${error ? 'mf-input-error' : ''} ${className}`} {...rest} />
      {error && <span style={{ fontSize: 12, color: 'var(--color-danger)' }}>{error}</span>}
    </div>
  )
}

interface SelectProps extends SelectHTMLAttributes<HTMLSelectElement> {
  label: string
  children: ReactNode
}

export function Select({ label, children, className = '', ...rest }: SelectProps) {
  return (
    <div className="mf-field">
      <label className="mf-label">
        {label} {rest.required && <span style={{ color: 'var(--color-danger)' }}>*</span>}
      </label>
      <select className={`mf-select ${className}`} {...rest}>
        {children}
      </select>
    </div>
  )
}

/* ---------- Cards & StatCards ---------- */
export function Card({
  title,
  action,
  children,
  style,
}: {
  title?: string
  action?: ReactNode
  children: ReactNode
  style?: React.CSSProperties
}) {
  return (
    <div className="mf-card" style={style}>
      {(title || action) && (
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            marginBottom: 'var(--space-4)',
          }}
        >
          {title && <h3>{title}</h3>}
          {action}
        </div>
      )}
      {children}
    </div>
  )
}

export function StatCard({
  label,
  value,
  subtext,
  accent,
}: {
  label: string
  value: string | number
  subtext?: string
  accent?: 'primary' | 'success' | 'warning' | 'danger'
}) {
  const colorMap = {
    primary: 'var(--color-primary)',
    success: 'var(--color-success)',
    warning: 'var(--color-warning)',
    danger: 'var(--color-danger)',
  }
  return (
    <div className="mf-card mf-card-interactive" style={{ padding: 'var(--space-4) var(--space-6)' }}>
      <div style={{ fontSize: 12, fontWeight: 600, color: 'var(--color-text-secondary)', textTransform: 'uppercase' }}>
        {label}
      </div>
      <div
        style={{
          fontSize: 26,
          fontWeight: 600,
          marginTop: 6,
          color: accent ? colorMap[accent] : 'var(--color-navy)',
        }}
      >
        {value}
      </div>
      {subtext && (
        <div style={{ fontSize: 12, color: 'var(--color-text-secondary)', marginTop: 4 }}>{subtext}</div>
      )}
    </div>
  )
}

/* ---------- Status Badge ---------- */
export function StatusBadge({ status }: { status: string }) {
  const s = status.toUpperCase()
  let variant = 'neutral'
  if (['COMPLETED', 'APPROVED', 'ACTIVE', 'OK', 'MAILABLE', 'CONFIRMED'].includes(s)) {
    variant = 'success'
  } else if (['NEEDS_REVIEW', 'WARNING', 'PENDING', 'PENDING_APPROVAL', 'MISSING_UNIT'].includes(s)) {
    variant = 'warning'
  } else if (['FAILED', 'REJECTED', 'REJECTED_AT_INTAKE', 'REJECTED_BY_REVIEW', 'STOP', 'STOPPED', 'NOT_DELIVERABLE', 'SUPPRESSED'].includes(s)) {
    variant = 'danger'
  } else if (['RUNNING', 'QUEUED', 'DUPLICATE'].includes(s)) {
    variant = 'info'
  }
  return <span className={`mf-badge mf-badge-${variant}`}>{status}</span>
}

/* ---------- Modal ---------- */
export function Modal({
  open,
  title,
  onClose,
  children,
}: {
  open: boolean
  title: string
  onClose: () => void
  children: ReactNode
}) {
  if (!open) return null
  return (
    <div className="mf-modal-backdrop" onClick={onClose}>
      <div className="mf-modal" onClick={(e) => e.stopPropagation()}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 16 }}>
          <h2>{title}</h2>
          <button
            onClick={onClose}
            style={{ background: 'none', border: 'none', cursor: 'pointer', color: 'var(--color-text-secondary)' }}
            aria-label="Close modal"
          >
            <X size={18} />
          </button>
        </div>
        {children}
      </div>
    </div>
  )
}

/* ---------- File Dropzone ---------- */
export function FileDropzone({
  file,
  onFileSelect,
}: {
  file: File | null
  onFileSelect: (f: File | null) => void
}) {
  return (
    <label
      style={{
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        gap: 8,
        padding: '28px 16px',
        border: '2px dashed var(--color-border)',
        borderRadius: 'var(--radius-lg)',
        backgroundColor: '#f8fafc',
        cursor: 'pointer',
        textAlign: 'center',
      }}
    >
      <UploadCloud size={28} color="var(--color-primary)" />
      <div style={{ fontWeight: 500, color: 'var(--color-text-primary)' }}>
        {file ? file.name : 'Click to select a partner CSV or Excel (.xlsx) file'}
      </div>
      <div style={{ fontSize: 12, color: 'var(--color-text-secondary)' }}>
        {file ? `${(file.size / 1024).toFixed(1)} KB ready for intake` : 'Raw file is archived untouched with SHA-256'}
      </div>
      <input
        type="file"
        accept=".csv,.xlsx"
        style={{ display: 'none' }}
        onChange={(e) => onFileSelect(e.target.files?.[0] || null)}
      />
    </label>
  )
}

/* ---------- Empty & Error States ---------- */
export function EmptyState({ title, description }: { title: string; description: string }) {
  return (
    <div style={{ textAlign: 'center', padding: '32px 16px', color: 'var(--color-text-secondary)' }}>
      <Info size={24} color="var(--color-text-muted)" />
      <div style={{ fontWeight: 600, color: 'var(--color-text-primary)', marginTop: 8 }}>{title}</div>
      <div style={{ fontSize: 13, marginTop: 4 }}>{description}</div>
    </div>
  )
}

/* ---------- Toast Notifications ---------- */
interface ToastItem {
  id: number
  type: 'success' | 'error' | 'info'
  message: string
}

const ToastCtx = createContext<{ notify: (type: ToastItem['type'], message: string) => void } | null>(null)

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<ToastItem[]>([])

  function notify(type: ToastItem['type'], message: string) {
    const id = Date.now()
    setToasts((prev) => [...prev, { id, type, message }])
    setTimeout(() => setToasts((prev) => prev.filter((t) => t.id !== id)), 4000)
  }

  return (
    <ToastCtx.Provider value={{ notify }}>
      {children}
      <div
        style={{
          position: 'fixed',
          bottom: 24,
          right: 24,
          display: 'flex',
          flexDirection: 'column',
          gap: 8,
          zIndex: 1200,
        }}
      >
        {toasts.map((t) => (
          <div
            key={t.id}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: 10,
              padding: '10px 16px',
              borderRadius: 'var(--radius-md)',
              background: 'var(--color-surface)',
              border: '1px solid var(--color-border)',
              boxShadow: 'var(--shadow-modal)',
              color:
                t.type === 'error'
                  ? 'var(--color-danger)'
                  : t.type === 'success'
                  ? 'var(--color-success)'
                  : 'var(--color-primary)',
              fontSize: 13,
              fontWeight: 500,
            }}
          >
            {t.type === 'success' ? (
              <CheckCircle2 size={16} />
            ) : t.type === 'error' ? (
              <AlertCircle size={16} />
            ) : (
              <Info size={16} />
            )}
            <span style={{ color: 'var(--color-text-primary)' }}>{t.message}</span>
          </div>
        ))}
      </div>
    </ToastCtx.Provider>
  )
}

export function useToast() {
  const ctx = useContext(ToastCtx)
  if (!ctx) throw new Error('useToast must be used inside ToastProvider')
  return ctx
}
