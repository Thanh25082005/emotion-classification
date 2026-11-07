import { useId } from 'react'
import { motion } from 'motion/react'

// Segmented control: vien chon truot muot giua cac lua chon (layoutId).
// options: [{ value, label, icon }]
export default function Segmented({ options, value, onChange, className = '' }) {
  const id = useId()
  return (
    <div role="tablist" className={`inline-flex rounded-xl bg-white/[0.04] p-1 ring-1 ring-white/[0.08] ${className}`}>
      {options.map((o) => {
        const active = o.value === value
        return (
          <button
            key={o.value}
            role="tab"
            aria-selected={active}
            onClick={() => onChange(o.value)}
            className={`relative flex h-9 items-center gap-2 rounded-lg px-4 text-sm font-semibold transition-colors ${
              active ? 'text-white' : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            {active && (
              <motion.span
                layoutId={`seg-${id}`}
                className="absolute inset-0 rounded-lg bg-white/[0.09] shadow-[inset_0_1px_0_rgba(255,255,255,0.08)] ring-1 ring-white/10"
                transition={{ type: 'spring', stiffness: 420, damping: 34 }}
              />
            )}
            <span className="relative flex items-center gap-2">
              {o.icon && <o.icon className="h-4 w-4" />}
              {o.label}
            </span>
          </button>
        )
      })}
    </div>
  )
}
