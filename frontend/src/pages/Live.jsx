import { useEffect, useRef, useState } from 'react'
import { AnimatePresence, motion } from 'motion/react'
import { Activity, BarChart3, Layers, RotateCcw, Sparkles } from 'lucide-react'
import { useAuthStore } from '../stores/auth'
import Card, { CardLabel } from '../components/ui/Card'
import Button from '../components/ui/Button'
import PageHeader from '../components/ui/PageHeader'
import AnimatedNumber from '../components/ui/AnimatedNumber'
import WebcamView from '../components/WebcamView'
import ProbBars from '../components/ProbBars'
import ConfidenceRing from '../components/ConfidenceRing'
import EmotionRibbon from '../components/EmotionRibbon'
import { EMOTIONS, emoColor, emoEmoji, emoLabel, emoVi } from '../lib/emotions'

const MAX_SAMPLES = 120

function fmtTime(sec) {
  const m = Math.floor(sec / 60)
  const s = Math.floor(sec % 60)
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
}

export default function Live() {
  const token = useAuthStore((s) => s.token)

  // Du lieu PHIEN (chi frontend): mau gan nhat, dem tung cam xuc, cam xuc hien tai
  const startRef = useRef(Date.now())
  const [samples, setSamples] = useState([])
  const [counts, setCounts] = useState({})
  const [current, setCurrent] = useState(null) // {emotion, score, probs}
  const [elapsed, setElapsed] = useState(0)

  useEffect(() => {
    const id = setInterval(() => setElapsed((Date.now() - startRef.current) / 1000), 1000)
    return () => clearInterval(id)
  }, [])

  function onFaces(faces) {
    if (!faces?.length) return setCurrent(null)
    const dom = faces.reduce((a, b) => (b.score > a.score ? b : a)) // mat ro nhat
    const t = Math.round((Date.now() - startRef.current) / 100) / 10
    setCurrent(dom)
    setSamples((prev) => [...prev.slice(-(MAX_SAMPLES - 1)), { t, emotion: dom.emotion, score: dom.score }])
    setCounts((prev) => ({ ...prev, [dom.emotion]: (prev[dom.emotion] || 0) + 1 }))
  }

  function resetSession() {
    startRef.current = Date.now()
    setSamples([])
    setCounts({})
    setElapsed(0)
  }

  const total = Object.values(counts).reduce((a, b) => a + b, 0)
  const topSession = total ? EMOTIONS.reduce((a, b) => ((counts[b] || 0) > (counts[a] || 0) ? b : a)) : null
  const color = current ? emoColor(current.emotion) : '#334155'

  return (
    <>
      <PageHeader
        eyebrow="Demo · Realtime"
        title="Nhận diện cảm xúc trực tiếp"
        description="Khuôn mặt được phát hiện bằng YOLOv8 và phân loại 7 cảm xúc bằng EfficientNet-B2 ngay trên máy của bạn."
        actions={
          <Button variant="secondary" onClick={resetSession}>
            <RotateCcw className="h-4 w-4" /> Phiên mới
          </Button>
        }
      />

      <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_360px]">
        {/* ===== San khau ===== */}
        <div className="space-y-5">
          <motion.div initial={{ opacity: 0, scale: 0.985 }} animate={{ opacity: 1, scale: 1 }} transition={{ duration: 0.6, ease: [0.16, 1, 0.3, 1] }}>
            <WebcamView token={token} onFaces={onFaces} />
          </motion.div>

          <Card delay={0.1} className="p-5">
            <CardLabel icon={Activity} right={<span className="font-mono text-xs text-slate-500">{samples.length}/{MAX_SAMPLES} mẫu</span>}>
              Dòng thời gian cảm xúc
            </CardLabel>
            <div className="mt-4">
              <EmotionRibbon samples={samples} height={72} />
            </div>
            <div className="mt-3 flex flex-wrap gap-x-4 gap-y-1.5">
              {EMOTIONS.map((e) => (
                <span key={e} className="flex items-center gap-1.5 text-xs text-slate-500">
                  <span className="h-2 w-2 rounded-full" style={{ background: emoColor(e) }} />
                  {emoLabel(e)}
                </span>
              ))}
            </div>
          </Card>
        </div>

        {/* ===== Panel ket qua ===== */}
        <div className="space-y-5">
          <Card delay={0.05} className="relative overflow-hidden p-5">
            {/* quang mau theo cam xuc */}
            <motion.div
              className="pointer-events-none absolute -right-16 -top-16 h-48 w-48 rounded-full blur-3xl"
              animate={{ background: color, opacity: current ? 0.28 : 0.08 }}
              transition={{ duration: 0.6 }}
            />
            <CardLabel icon={Sparkles}>Cảm xúc chủ đạo</CardLabel>
            <div className="relative mt-4 flex items-center gap-5">
              <ConfidenceRing value={current?.score || 0} color={color} size={108}>
                <AnimatePresence mode="popLayout">
                  <motion.span
                    key={current?.emotion || 'none'}
                    initial={{ scale: 0.5, opacity: 0, filter: 'blur(6px)' }}
                    animate={{ scale: 1, opacity: 1, filter: 'blur(0px)' }}
                    exit={{ scale: 0.5, opacity: 0 }}
                    transition={{ type: 'spring', stiffness: 400, damping: 24 }}
                    className="text-[42px] leading-none"
                  >
                    {current ? emoEmoji(current.emotion) : '·'}
                  </motion.span>
                </AnimatePresence>
              </ConfidenceRing>
              <div className="min-w-0">
                <AnimatePresence mode="wait">
                  <motion.div
                    key={current?.emotion || 'none'}
                    initial={{ opacity: 0, y: 6 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, y: -6 }}
                    transition={{ duration: 0.18 }}
                  >
                    <div className="text-2xl font-bold tracking-tight" style={{ color: current ? color : '#64748b' }}>
                      {current ? emoLabel(current.emotion) : 'Chưa có mặt'}
                    </div>
                    <div className="text-sm text-slate-400">{current ? emoVi(current.emotion) : 'Hãy nhìn vào camera'}</div>
                  </motion.div>
                </AnimatePresence>
                <div className="mt-3 font-mono text-xs text-slate-500">
                  Độ tin cậy{' '}
                  <span className="text-sm font-semibold text-white">
                    <AnimatedNumber value={(current?.score || 0) * 100} suffix="%" />
                  </span>
                </div>
              </div>
            </div>
          </Card>

          <Card delay={0.1} className="p-5">
            <CardLabel icon={BarChart3} right={<span className="text-xs text-slate-500">softmax</span>}>
              Xác suất 7 lớp
            </CardLabel>
            <div className="mt-4">
              <ProbBars values={current?.probs || {}} compact empty="Xác suất sẽ hiện khi phát hiện khuôn mặt." />
            </div>
          </Card>

          <Card delay={0.15} className="p-5">
            <CardLabel icon={Layers}>Phiên hiện tại</CardLabel>
            <div className="mt-4 grid grid-cols-3 gap-3">
              <Stat label="Thời gian" value={<span className="font-mono">{fmtTime(elapsed)}</span>} />
              <Stat label="Lượt đo" value={<AnimatedNumber value={total} />} />
              <Stat
                label="Nhiều nhất"
                value={topSession ? <span style={{ color: emoColor(topSession) }}>{emoEmoji(topSession)}</span> : '—'}
              />
            </div>
            <div className="mt-5">
              <ProbBars values={counts} sort compact empty="Chưa có lượt đo nào trong phiên." />
            </div>
          </Card>
        </div>
      </div>
    </>
  )
}

function Stat({ label, value }) {
  return (
    <div className="rounded-xl bg-white/[0.03] px-3 py-2.5 ring-1 ring-white/[0.06]">
      <div className="text-[11px] text-slate-500">{label}</div>
      <div className="mt-0.5 text-lg font-bold text-white">{value}</div>
    </div>
  )
}
