import { motion } from 'motion/react'

// The (panel) dung chung, tu xuat hien mem khi mount. delay: giay, de tao hieu ung lan luot.
export default function Card({ className = '', delay = 0, children, ...props }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.5, delay, ease: [0.16, 1, 0.3, 1] }}
      className={`panel rounded-card ${className}`}
      {...props}
    >
      {children}
    </motion.div>
  )
}

// Tieu de nho trong the
export function CardLabel({ icon: Icon, children, right }) {
  return (
    <div className="flex items-center justify-between gap-2">
      <span className="flex items-center gap-2 text-[11px] font-semibold uppercase tracking-[0.12em] text-slate-400">
        {Icon && <Icon className="h-3.5 w-3.5 text-accent-400" />}
        {children}
      </span>
      {right}
    </div>
  )
}
