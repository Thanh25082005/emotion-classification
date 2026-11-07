import { useEffect, useRef, useState } from 'react'
import { AnimatePresence, motion } from 'motion/react'
import { Clock, Film, Image as ImageIcon, Loader2, RefreshCw, ScanFace, Sparkles, Timer, Users } from 'lucide-react'
import { api } from '../services/api'
import Card, { CardLabel } from '../components/ui/Card'
import Button from '../components/ui/Button'
import PageHeader from '../components/ui/PageHeader'
import Segmented from '../components/ui/Segmented'
import AnimatedNumber from '../components/ui/AnimatedNumber'
import UploadDropzone from '../components/UploadDropzone'
import ProbBars from '../components/ProbBars'
import EmotionTimeline from '../components/EmotionTimeline'
import EmotionRibbon from '../components/EmotionRibbon'
import { drawFace } from '../lib/drawFace'
import { emoColor, emoEmoji, emoLabel, emoVi } from '../lib/emotions'

const MODES = [
  { value: 'image', label: 'Ảnh', icon: ImageIcon },
  { value: 'video', label: 'Video', icon: Film },
]

const errMsg = (e, fallback) => e?.response?.data?.detail || fallback

export default function Analyze() {
  const [mode, setMode] = useState('image')
  return (
    <>
      <PageHeader
        eyebrow="Demo · Offline"
        title="Phân tích ảnh và video"
        description="Tải lên ảnh hoặc video ngắn. Ảnh được phân tích toàn bộ; video được lấy mẫu 1 khung hình mỗi giây."
        actions={<Segmented options={MODES} value={mode} onChange={setMode} />}
      />
      <AnimatePresence mode="wait">
        <motion.div
          key={mode}
          initial={{ opacity: 0, x: mode === 'image' ? -12 : 12 }}
          animate={{ opacity: 1, x: 0 }}
          exit={{ opacity: 0, x: mode === 'image' ? -12 : 12 }}
          transition={{ duration: 0.25, ease: [0.16, 1, 0.3, 1] }}
        >
          {mode === 'image' ? <ImageAnalyzer /> : <VideoAnalyzer />}
        </motion.div>
      </AnimatePresence>
    </>
  )
}

/* =========================== ANH =========================== */

function ImageAnalyzer() {
  const [url, setUrl] = useState('')
  const [result, setResult] = useState(null) // {faces, width, height}
  const [thumbs, setThumbs] = useState([])
  const [hover, setHover] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [ms, setMs] = useState(0)
  const imgRef = useRef(null)
  const canvasRef = useRef(null)

  useEffect(() => () => url && URL.revokeObjectURL(url), [url])

  async function onFile(file) {
    setError('')
    setResult(null)
    setThumbs([])
    setUrl(URL.createObjectURL(file))
    setLoading(true)
    const t0 = performance.now()
    try {
      const form = new FormData()
      form.append('file', file)
      const { data } = await api.post('/detect/image', form)
      setMs(performance.now() - t0)
      setResult(data)
    } catch (e) {
      setError(errMsg(e, 'Phân tích ảnh thất bại'))
    } finally {
      setLoading(false)
    }
  }

  // Cat anh thu nho tung khuon mat (khi anh da tai + co ket qua)
  useEffect(() => {
    const img = imgRef.current
    if (!result || !img) return
    const make = () => {
      const c = document.createElement('canvas')
      c.width = c.height = 96
      const ctx = c.getContext('2d')
      setThumbs(
        result.faces.map(({ box: [x1, y1, x2, y2] }) => {
          const s = Math.max(x2 - x1, y2 - y1)
          const cx = (x1 + x2) / 2 - s / 2
          const cy = (y1 + y2) / 2 - s / 2
          ctx.clearRect(0, 0, 96, 96)
          ctx.drawImage(img, cx, cy, s, s, 0, 0, 96, 96)
          return c.toDataURL('image/jpeg', 0.85)
        }),
      )
    }
    if (img.complete) make()
    else img.addEventListener('load', make, { once: true })
  }, [result])

  // Ve box; khi re chuot vao 1 the -> lam mo cac mat khac
  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas || !result) return
    canvas.width = result.width
    canvas.height = result.height
    const ctx = canvas.getContext('2d')
    ctx.clearRect(0, 0, canvas.width, canvas.height)
    result.faces.forEach((f, i) => {
      const [x1, y1, x2, y2] = f.box
      drawFace(ctx, { x: x1, y: y1, w: x2 - x1, h: y2 - y1, emotion: f.emotion, score: f.score, alpha: hover == null || hover === i ? 1 : 0.25 })
    })
  }, [result, hover])

  if (!url) {
    return (
      <UploadDropzone
        onFile={onFile}
        accept="image/*"
        title="Kéo thả ảnh vào đây hoặc bấm để chọn"
        hint="Ảnh có một hoặc nhiều khuôn mặt, chụp chính diện cho kết quả tốt nhất."
        chips={['JPG', 'PNG', 'WEBP']}
      />
    )
  }

  return (
    <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
      <Card className="p-2.5">
        <div className="relative overflow-hidden rounded-[14px] bg-surface-2">
          <img ref={imgRef} src={url} alt="Ảnh đã tải lên" className="block w-full" />
          <canvas ref={canvasRef} className="pointer-events-none absolute inset-0 h-full w-full" />
          <AnimatePresence>
            {loading && (
              <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="absolute inset-0 overflow-hidden bg-bg/40">
                <div className="scanline absolute inset-x-0 h-full" />
                <div className="absolute inset-0 grid place-items-center">
                  <span className="flex items-center gap-2 rounded-full bg-black/60 px-4 py-2 text-sm font-medium text-white ring-1 ring-white/10 backdrop-blur">
                    <Loader2 className="h-4 w-4 animate-spin" /> Đang phân tích…
                  </span>
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
        <div className="flex flex-wrap items-center justify-between gap-3 px-2 pb-1 pt-3">
          <div className="flex flex-wrap gap-2 font-mono text-xs text-slate-400">
            {result && (
              <>
                <Meta icon={Users}>{result.faces.length} mặt</Meta>
                <Meta icon={Timer}>{Math.round(ms)} ms</Meta>
                <Meta icon={ImageIcon}>{result.width}×{result.height}</Meta>
              </>
            )}
          </div>
          <label className="cursor-pointer">
            <input type="file" accept="image/*" className="hidden" onChange={(e) => { e.target.files[0] && onFile(e.target.files[0]); e.target.value = '' }} />
            <span className="inline-flex h-8 items-center gap-2 rounded-xl bg-white/[0.06] px-3 text-xs font-semibold text-white ring-1 ring-white/10 transition hover:bg-white/[0.1]">
              <RefreshCw className="h-3.5 w-3.5" /> Chọn ảnh khác
            </span>
          </label>
        </div>
      </Card>

      <div className="space-y-4">
        {error && <ErrorBox>{error}</ErrorBox>}
        {loading && [0, 1].map((i) => <div key={i} className="skeleton h-40 rounded-card" />)}
        {result && result.faces.length === 0 && (
          <Card className="grid place-items-center p-10 text-center">
            <ScanFace className="h-9 w-9 text-slate-600" />
            <p className="mt-3 font-semibold text-slate-300">Không tìm thấy khuôn mặt</p>
            <p className="mt-1 text-sm text-slate-500">Thử ảnh rõ hơn, mặt chính diện và đủ sáng.</p>
          </Card>
        )}
        {result?.faces.map((f, i) => (
          <Card
            key={i}
            delay={i * 0.07}
            onMouseEnter={() => setHover(i)}
            onMouseLeave={() => setHover(null)}
            className={`p-4 transition-[box-shadow,transform] duration-200 ${hover === i ? '-translate-y-0.5 ring-1 ring-white/20' : ''}`}
          >
            <div className="flex items-center gap-4">
              <div className="relative h-16 w-16 shrink-0 overflow-hidden rounded-xl" style={{ boxShadow: `0 0 0 2px ${emoColor(f.emotion)}99` }}>
                {thumbs[i] ? <img src={thumbs[i]} alt="" className="h-full w-full object-cover" /> : <div className="skeleton h-full w-full" />}
              </div>
              <div className="min-w-0 flex-1">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">Khuôn mặt #{i + 1}</span>
                  <span className="font-mono text-sm font-semibold text-white">{Math.round(f.score * 100)}%</span>
                </div>
                <div className="mt-0.5 text-lg font-bold" style={{ color: emoColor(f.emotion) }}>
                  {emoEmoji(f.emotion)} {emoLabel(f.emotion)} <span className="text-sm font-medium text-slate-400">· {emoVi(f.emotion)}</span>
                </div>
              </div>
            </div>
            {f.probs && <div className="mt-4"><ProbBars values={f.probs} sort compact /></div>}
          </Card>
        ))}
      </div>
    </div>
  )
}

/* =========================== VIDEO =========================== */

function VideoAnalyzer() {
  const [url, setUrl] = useState('')
  const [result, setResult] = useState(null) // {frames_analyzed, duration_sec, timeline, summary}
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [ms, setMs] = useState(0)
  const videoRef = useRef(null)

  useEffect(() => () => url && URL.revokeObjectURL(url), [url])

  async function onFile(file) {
    setError('')
    setResult(null)
    setUrl(URL.createObjectURL(file))
    setLoading(true)
    const t0 = performance.now()
    try {
      const form = new FormData()
      form.append('file', file)
      const { data } = await api.post('/detect/video', form)
      setMs(performance.now() - t0)
      setResult(data)
    } catch (e) {
      setError(errMsg(e, 'Phân tích video thất bại'))
    } finally {
      setLoading(false)
    }
  }

  function seek(sample) {
    const v = videoRef.current
    if (!v) return
    v.currentTime = sample.t
    v.play().catch(() => {})
  }

  if (!url) {
    return (
      <UploadDropzone
        onFile={onFile}
        accept="video/*"
        title="Kéo thả video vào đây hoặc bấm để chọn"
        hint="Hệ thống lấy mẫu 1 khung hình/giây và tổng hợp cảm xúc theo thời gian."
        chips={['MP4', 'WEBM', 'MOV', '≤ 60 giây', '≤ 50 MB']}
      />
    )
  }

  const dom = result?.summary.dominant
  const withFace = result?.timeline.length || 0

  return (
    <div className="space-y-5">
      <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
        <Card className="p-2.5">
          <div className="relative overflow-hidden rounded-[14px] bg-black">
            <video ref={videoRef} src={url} controls playsInline className="block max-h-[460px] w-full" />
            <AnimatePresence>
              {loading && (
                <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="pointer-events-none absolute inset-0 overflow-hidden bg-bg/40">
                  <div className="scanline absolute inset-x-0 h-full" />
                  <div className="absolute inset-0 grid place-items-center">
                    <span className="flex items-center gap-2 rounded-full bg-black/60 px-4 py-2 text-sm font-medium text-white ring-1 ring-white/10 backdrop-blur">
                      <Loader2 className="h-4 w-4 animate-spin" /> Đang quét từng giây…
                    </span>
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          </div>
          <div className="flex items-center justify-end px-2 pb-1 pt-3">
            <label className="cursor-pointer">
              <input type="file" accept="video/*" className="hidden" onChange={(e) => { e.target.files[0] && onFile(e.target.files[0]); e.target.value = '' }} />
              <span className="inline-flex h-8 items-center gap-2 rounded-xl bg-white/[0.06] px-3 text-xs font-semibold text-white ring-1 ring-white/10 transition hover:bg-white/[0.1]">
                <RefreshCw className="h-3.5 w-3.5" /> Chọn video khác
              </span>
            </label>
          </div>
        </Card>

        <div className="space-y-4">
          {error && <ErrorBox>{error}</ErrorBox>}
          {loading && <div className="skeleton h-full min-h-48 rounded-card" />}
          {result && (
            <>
              <Card className="relative overflow-hidden p-5">
                <div className="pointer-events-none absolute -right-12 -top-12 h-40 w-40 rounded-full opacity-25 blur-3xl" style={{ background: emoColor(dom) }} />
                <CardLabel icon={Sparkles}>Cảm xúc nổi trội</CardLabel>
                <div className="relative mt-3 flex items-center gap-3">
                  <span className="text-5xl">{dom ? emoEmoji(dom) : '—'}</span>
                  <div>
                    <div className="text-2xl font-bold" style={{ color: emoColor(dom) }}>{dom ? emoLabel(dom) : 'Không có mặt'}</div>
                    <div className="text-sm text-slate-400">{dom ? emoVi(dom) : 'Không phát hiện khuôn mặt nào'}</div>
                  </div>
                </div>
              </Card>
              <div className="grid grid-cols-3 gap-3">
                <Kpi icon={Clock} label="Thời lượng" value={result.duration_sec} decimals={1} suffix="s" />
                <Kpi icon={Film} label="Khung đã quét" value={result.frames_analyzed} />
                <Kpi icon={Timer} label="Xử lý" value={ms / 1000} decimals={1} suffix="s" />
              </div>
            </>
          )}
        </div>
      </div>

      {result && (
        <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)]">
          <Card delay={0.05} className="p-5">
            <CardLabel right={<span className="text-xs text-slate-500">bấm vạch để tua video</span>}>
              Dòng thời gian · {withFace}/{result.frames_analyzed} giây có mặt
            </CardLabel>
            <div className="mt-4"><EmotionRibbon samples={result.timeline} height={64} onPick={seek} /></div>
            <div className="mt-5"><EmotionTimeline samples={result.timeline} height={220} /></div>
          </Card>
          <Card delay={0.1} className="p-5">
            <CardLabel>Phân bố cảm xúc</CardLabel>
            <div className="mt-4"><ProbBars values={result.summary.counts} sort /></div>
          </Card>
        </div>
      )}
    </div>
  )
}

/* =========================== nho =========================== */

function Meta({ icon: Icon, children }) {
  return (
    <span className="flex items-center gap-1.5 rounded-lg bg-white/[0.04] px-2 py-1 ring-1 ring-white/[0.06]">
      <Icon className="h-3.5 w-3.5" /> {children}
    </span>
  )
}

function Kpi({ icon: Icon, label, value, decimals = 0, suffix = '' }) {
  return (
    <Card className="p-4">
      <Icon className="h-4 w-4 text-accent-400" />
      <div className="mt-2 text-xl font-bold text-white"><AnimatedNumber value={value} decimals={decimals} suffix={suffix} /></div>
      <div className="text-[11px] text-slate-500">{label}</div>
    </Card>
  )
}

function ErrorBox({ children }) {
  return (
    <motion.p initial={{ opacity: 0, y: -4 }} animate={{ opacity: 1, y: 0 }} className="rounded-xl bg-red-500/10 px-4 py-3 text-sm text-red-300 ring-1 ring-red-500/20">
      {children}
    </motion.p>
  )
}
