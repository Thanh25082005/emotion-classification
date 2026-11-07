import { forwardRef } from 'react'

// Button dung chung. variant: 'primary' | 'secondary' | 'ghost'; size: 'sm' | 'md' | 'lg'.
const VARIANTS = {
  primary:
    'bg-gradient-to-b from-accent-500 to-accent-600 text-white shadow-[0_8px_24px_-8px_rgba(108,114,255,0.7),inset_0_1px_0_rgba(255,255,255,0.2)] hover:brightness-110',
  secondary: 'bg-white/[0.06] text-white ring-1 ring-white/10 hover:bg-white/[0.1] hover:ring-white/20',
  ghost: 'text-slate-300 hover:bg-white/[0.06] hover:text-white',
}
const SIZES = {
  sm: 'h-8 px-3 text-xs',
  md: 'h-10 px-4 text-sm',
  lg: 'h-12 px-6 text-[15px]',
}

const Button = forwardRef(function Button(
  { variant = 'primary', size = 'md', className = '', as: Tag = 'button', children, ...props },
  ref,
) {
  return (
    <Tag
      ref={ref}
      className={`inline-flex select-none items-center justify-center gap-2 rounded-xl font-semibold transition-all duration-200
        active:scale-[0.97] disabled:pointer-events-none disabled:opacity-50 ${VARIANTS[variant]} ${SIZES[size]} ${className}`}
      {...props}
    >
      {children}
    </Tag>
  )
})

export default Button
