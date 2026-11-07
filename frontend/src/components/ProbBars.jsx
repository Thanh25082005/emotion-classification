import { motion } from 'motion/react'
import { EMOTIONS, EMOTION_META } from '../lib/emotions'

/**
 * Thanh % cho 7 cam xuc, chieu dai chay bang spring (muot khi cap nhat lien tuc).
 * values: { happy: 0.8, sad: 0.1, ... } — xac suat HOAC so dem; tu chuan hoa theo tong.
 * sort: sap xep giam dan (tat cho realtime de cac hang khong nhay vi tri).
 */
export default function ProbBars({ values = {}, sort = false, compact = false, empty = 'Chưa có dữ liệu.' }) {
  const total = Object.values(values).reduce((a, b) => a + b, 0)
  const rows = sort ? [...EMOTIONS].sort((a, b) => (values[b] || 0) - (values[a] || 0)) : EMOTIONS
  const top = total ? EMOTIONS.reduce((a, b) => ((values[b] || 0) > (values[a] || 0) ? b : a)) : null

  if (!total) return <p className="py-6 text-center text-sm text-slate-500">{empty}</p>

  return (
    <div className={compact ? 'space-y-2' : 'space-y-3'}>
      {rows.map((e) => {
        const meta = EMOTION_META[e]
        const pct = ((values[e] || 0) / total) * 100
        const isTop = e === top
        return (
          <div key={e} className="group">
            <div className={`mb-1 flex items-center justify-between ${compact ? 'text-xs' : 'text-[13px]'}`}>
              <span className={`flex items-center gap-2 ${isTop ? 'font-semibold text-white' : 'text-slate-400'}`}>
                <span className="w-4 text-center">{meta.emoji}</span>
                {meta.label}
              </span>
              <span className={`font-mono tabular-nums ${isTop ? 'text-white' : 'text-slate-500'}`}>
                {pct.toFixed(pct < 10 ? 1 : 0)}%
              </span>
            </div>
            <div className={`${compact ? 'h-1.5' : 'h-2'} w-full overflow-hidden rounded-full bg-white/[0.06]`}>
              <motion.div
                className="h-full rounded-full"
                style={{
                  background: `linear-gradient(90deg, ${meta.color}99, ${meta.color})`,
                  boxShadow: isTop ? `0 0 12px ${meta.color}88` : 'none',
                }}
                initial={{ width: 0 }}
                animate={{ width: `${pct}%` }}
                transition={{ type: 'spring', stiffness: 170, damping: 26 }}
              />
            </div>
          </div>
        )
      })}
    </div>
  )
}
