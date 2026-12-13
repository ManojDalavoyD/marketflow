import { useNavigate } from 'react-router-dom'
import { CheckCircle2 } from 'lucide-react'

interface StepDef {
  step: number
  title: string
  subtitle: string
  path: string
}

const STEPS: StepDef[] = [
  { step: 1, title: 'Widget Catalog', subtitle: 'Reusable building blocks', path: '/widgets' },
  { step: 2, title: 'Pipeline Designer', subtitle: 'Per-bank flowchart', path: '/pipeline-designer' },
  { step: 3, title: 'File Intake', subtitle: 'Validate & stage file', path: '/intake' },
  { step: 4, title: 'New Job', subtitle: 'Map & launch run', path: '/upload' },
  { step: 5, title: 'Jobs & DBM', subtitle: 'Live runs & AI reports', path: '/' },
]

export function WorkflowStepper({
  currentStep,
  purpose,
}: {
  currentStep: 1 | 2 | 3 | 4 | 5
  purpose: string
}) {
  const navigate = useNavigate()

  return (
    <div
      style={{
        backgroundColor: 'var(--color-surface)',
        border: '1px solid var(--color-border)',
        borderRadius: 'var(--radius-md)',
        padding: '14px 16px',
        display: 'flex',
        flexDirection: 'column',
        gap: 10,
      }}
    >
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: 8 }}>
        {STEPS.map((s) => {
          const isCurrent = s.step === currentStep
          const isDone = s.step < currentStep
          return (
            <button
              key={s.step}
              type="button"
              onClick={() => navigate(s.path)}
              style={{
                textAlign: 'left',
                padding: '8px 10px',
                borderRadius: 'var(--radius-sm)',
                border: isCurrent ? '1.5px solid var(--color-primary)' : '1px solid var(--color-border)',
                backgroundColor: isCurrent ? 'var(--color-info-bg)' : 'var(--color-bg)',
                cursor: 'pointer',
                display: 'flex',
                alignItems: 'center',
                gap: 8,
              }}
            >
              {isDone ? (
                <CheckCircle2 size={16} color="var(--color-success)" style={{ flexShrink: 0 }} />
              ) : (
                <span
                  style={{
                    width: 20,
                    height: 20,
                    borderRadius: '50%',
                    backgroundColor: isCurrent ? 'var(--color-primary)' : '#94a3b8',
                    color: '#fff',
                    fontSize: 11,
                    fontWeight: 700,
                    display: 'inline-flex',
                    alignItems: 'center',
                    justifyContent: 'center',
                    flexShrink: 0,
                  }}
                >
                  {s.step}
                </span>
              )}
              <div>
                <div style={{ fontSize: 12, fontWeight: 700, color: 'var(--color-navy)' }}>{s.title}</div>
                <div style={{ fontSize: 11, color: 'var(--color-text-secondary)' }}>{s.subtitle}</div>
              </div>
            </button>
          )
        })}
      </div>
      <div
        style={{
          fontSize: 12,
          color: 'var(--color-navy)',
          backgroundColor: 'var(--color-bg)',
          padding: '8px 12px',
          borderRadius: 'var(--radius-sm)',
          borderLeft: '3px solid var(--color-primary)',
        }}
      >
        <strong>What this page does:</strong> {purpose}
      </div>
    </div>
  )
}
