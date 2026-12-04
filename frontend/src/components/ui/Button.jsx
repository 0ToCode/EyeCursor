import { forwardRef } from 'react'
import { Loader2 } from 'lucide-react'

const VARIANTS = {
  primary: 'btn-primary text-ink hover:brightness-110 active:brightness-95 font-semibold',
  secondary: 'bg-raised text-fg border border-line-strong hover:bg-hover',
  ghost: 'text-muted hover:bg-raised hover:text-fg',
  danger: 'bg-pupil text-ink hover:brightness-110 active:brightness-95 font-semibold',
  success: 'bg-eye text-ink hover:brightness-110 active:brightness-95 font-semibold',
  outlineDanger: 'border border-pupil/50 text-pupil hover:bg-pupil/10',
}
const SIZES = {
  sm: 'h-8 gap-1.5 px-3 text-[13px]',
  md: 'h-10 gap-2 px-4 text-sm',
  lg: 'h-12 gap-2.5 px-6 text-[15px]',
}

const Button = forwardRef(function Button(
  { variant = 'secondary', size = 'md', loading = false, disabled = false, icon: Icon, className = '', children, ...rest }, ref) {
  return (
    <button
      ref={ref}
      disabled={disabled || loading}
      className={`inline-flex shrink-0 items-center justify-center whitespace-nowrap rounded-control transition-colors
        disabled:cursor-not-allowed disabled:opacity-45 ${VARIANTS[variant]} ${SIZES[size]} ${className}`}
      {...rest}
    >
      {loading ? <Loader2 className="size-4 spin" aria-hidden="true" /> : Icon ? <Icon className="size-4" aria-hidden="true" /> : null}
      {children}
    </button>
  )
})
export default Button
