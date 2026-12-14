import { MailCheck } from 'lucide-react'

interface BrandLogoProps {
  size?: number
  variant?: 'light' | 'dark'
}

export function BrandLogo({ size = 34, variant = 'light' }: BrandLogoProps) {
  const iconSize = Math.round(size * 0.52)
  const bg = variant === 'dark' ? '#2563EB' : '#174EA6'
  const border = variant === 'dark' ? '1px solid rgba(255, 255, 255, 0.25)' : '1px solid #1E40AF'

  return (
    <div
      aria-label="MarketFlow logo"
      style={{
        width: size,
        height: size,
        borderRadius: '50%',
        backgroundColor: bg,
        border,
        display: 'inline-flex',
        alignItems: 'center',
        justifyContent: 'center',
        flexShrink: 0,
        boxShadow: '0 1px 3px rgba(15, 23, 42, 0.14)',
      }}
    >
      <MailCheck size={iconSize} color="#FFFFFF" strokeWidth={2.2} />
    </div>
  )
}
