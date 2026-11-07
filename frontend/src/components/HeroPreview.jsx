import { useEffect, useState } from 'react'
import { AnimatePresence, motion } from 'motion/react'
import ProbBars from './ProbBars'
import { emoColor, emoEmoji, emoLabel } from '../lib/emotions'

// Kich ban minh hoa (KHONG phai ket qua model): mieng/long may + phan bo xac suat cho tung cam xuc.
const SCRIPT = [
  { emotion: 'happy', mouth: 'M 72 134 Q 100 166 128 134', brow: 0, eye: 1, probs: { happy: 0.86, neutral: 0.06, surprise: 0.04, sad: 0.02, fear: 0.01, angry: 0.005, disgust: 0.005 } },
  { emotion: 'surprise', mouth: 'M 88 140 Q 100 168 112 140', brow: -6, eye: 1.25, probs: { surprise: 0.78, fear: 0.1, happy: 0.07, neutral: 0.03, sad: 0.01, angry: 0.005, disgust: 0.005 } },
  { emotion: 'neutral', mouth: 'M 78 142 Q 100 144 122 142', brow: 0, eye: 1, probs: { neutral: 0.72, sad: 0.14, happy: 0.06, fear: 0.03, angry: 0.03, surprise: 0.01, disgust: 0.01 } },
  { emotion: 'sad', mouth: 'M 76 150 Q 100 128 124 150', brow: 4, eye: 0.85, probs: { sad: 0.69, neutral: 0.18, fear: 0.07, angry: 0.03, disgust: 0.01, happy: 0.01, surprise: 0.01 } },
  { emotion: 'angry', mouth: 'M 78 148 Q 100 136 122 148', brow: 8, eye: 0.8, probs: { angry: 0.64, disgust: 0.14, neutral: 0.1, sad: 0.07, fear: 0.03, surprise: 0.01, happy: 0.01 } },
]

const spring = { type: 'spring', stiffness: 140, damping: 18 }

export default function HeroPreview({ interval = 2400 }) {
  const [i, setI] = useState(0)
  useEffect(() => {
    const id = setInterval(() => setI((v) => (v + 1) % SCRIPT.length), interval)
    return () => clearInterval(id)
  }, [interval])
  const s = SCRIPT[i]
  const color = emoColor(s.emotion)

  return (
    <div className="panel relative overflow-hidden rounded-[22px] p-3">
      <div className="grid gap-3 sm:grid-cols-[1.25fr_1fr]">
        {/* San khau gia lap */}
        <div className="relative h-full min-h-[260px] overflow-hidden rounded-2xl bg-gradient-to-b from-surface-3 to-surface">
          <div className="absolute inset-0 opacity-60 [background-image:radial-gradient(rgba(255,255,255,0.06)_1px,transparent_1px)] [background-size:16px_16px]" />
          <motion.div className="absolute -bottom-16 left-1/2 h-48 w-48 -translate-x-1/2 rounded-full blur-3xl" animate={{ background: color, opacity: 0.35 }} transition={{ duration: 0.8 }} />

          <svg viewBox="0 0 200 220" className="absolute inset-0 m-auto h-[82%] w-[82%]">
            {/* dau + vai */}
            <path d="M 30 220 Q 30 178 100 172 Q 170 178 170 220 Z" fill="#1c2130" />
            <ellipse cx="100" cy="112" rx="52" ry="62" fill="#252b3b" stroke="rgba(255,255,255,0.08)" />
            {/* long may */}
            <motion.line x1="70" x2="90" y1="88" y2="88" stroke="#c6cbe0" strokeWidth="4" strokeLinecap="round" animate={{ y1: 88 - s.brow * 0.3, y2: 88 + s.brow }} transition={spring} />
            <motion.line x1="110" x2="130" y1="88" y2="88" stroke="#c6cbe0" strokeWidth="4" strokeLinecap="round" animate={{ y1: 88 + s.brow, y2: 88 - s.brow * 0.3 }} transition={spring} />
            {/* mat */}
            <motion.ellipse cx="80" cy="106" rx="5" ry="5" fill="#e5e7ef" animate={{ ry: 5 * s.eye }} transition={spring} />
            <motion.ellipse cx="120" cy="106" rx="5" ry="5" fill="#e5e7ef" animate={{ ry: 5 * s.eye }} transition={spring} />
            {/* mieng: morph duong cong */}
            <motion.path d={SCRIPT[0].mouth} fill="none" stroke="#e5e7ef" strokeWidth="4.5" strokeLinecap="round" animate={{ d: s.mouth }} transition={spring} />
          </svg>

          {/* khung goc ngam quanh mat */}
          <motion.div className="absolute left-[25%] top-[12%] h-[62%] w-[50%]" animate={{ scale: [1, 1.03, 1] }} transition={{ duration: 2.4, repeat: Infinity, ease: 'easeInOut' }}>
            {['left-0 top-0 border-l-2 border-t-2 rounded-tl-lg', 'right-0 top-0 border-r-2 border-t-2 rounded-tr-lg',
              'left-0 bottom-0 border-l-2 border-b-2 rounded-bl-lg', 'right-0 bottom-0 border-r-2 border-b-2 rounded-br-lg'].map((c) => (
              <motion.span key={c} className={`absolute h-6 w-6 ${c}`} animate={{ borderColor: color }} style={{ filter: `drop-shadow(0 0 6px ${color})` }} />
            ))}
            <div className="absolute inset-x-0 -bottom-9 flex justify-center">
              <AnimatePresence mode="wait">
                <motion.span
                  key={s.emotion}
                  initial={{ opacity: 0, y: 6, scale: 0.9 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  exit={{ opacity: 0, y: -6, scale: 0.9 }}
                  transition={{ duration: 0.2 }}
                  className="whitespace-nowrap rounded-full bg-black/70 px-3 py-1 text-xs font-semibold text-white backdrop-blur"
                  style={{ boxShadow: `inset 0 0 0 1px ${color}88` }}
                >
                  {emoEmoji(s.emotion)} {emoLabel(s.emotion)} {Math.round(s.probs[s.emotion] * 100)}%
                </motion.span>
              </AnimatePresence>
            </div>
          </motion.div>

          <span className="absolute left-3 top-3 flex items-center gap-1.5 rounded-full bg-black/55 px-2.5 py-1 text-[11px] font-bold tracking-wide text-white ring-1 ring-white/10 backdrop-blur">
            <span className="live-dot h-1.5 w-1.5 rounded-full bg-red-500" /> LIVE
          </span>
          <span className="absolute right-3 top-3 rounded-full bg-black/55 px-2.5 py-1 font-mono text-[11px] text-slate-300 ring-1 ring-white/10 backdrop-blur">
            158 ms · 6.3 fps
          </span>
        </div>

        {/* Bang xac suat */}
        <div className="rounded-2xl bg-white/[0.02] p-4 ring-1 ring-white/[0.06]">
          <div className="mb-3 flex items-center justify-between text-[11px] font-semibold uppercase tracking-[0.12em] text-slate-400">
            Xác suất <span className="font-mono normal-case tracking-normal text-slate-500">softmax · 7 lớp</span>
          </div>
          <ProbBars values={s.probs} compact />
        </div>
      </div>
    </div>
  )
}
