import { useRef } from 'react'
import { Link } from 'react-router-dom'
import { motion, useInView } from 'motion/react'
import {
  ArrowRight, BarChart3, Binary, Camera, Cpu, Crop, Film, Lock, Radio, ScanFace, ShieldCheck, Sparkles, Zap,
} from 'lucide-react'
import Logo from '../components/ui/Logo'
import Button from '../components/ui/Button'
import AnimatedNumber from '../components/ui/AnimatedNumber'
import HeroPreview from '../components/HeroPreview'
import { useAuthStore } from '../stores/auth'
import { EMOTIONS, emoColor, emoEmoji, emoLabel } from '../lib/emotions'

const EASE = [0.16, 1, 0.3, 1]
const reveal = (delay = 0) => ({
  initial: { opacity: 0, y: 20 },
  whileInView: { opacity: 1, y: 0 },
  viewport: { once: true, margin: '-60px' },
  transition: { duration: 0.7, delay, ease: EASE },
})

const STATS = [
  { value: 7, label: 'lớp cảm xúc', note: 'FER2013' },
  { value: 28709, label: 'ảnh huấn luyện cảm xúc', note: 'FER2013 train' },
  { value: 12880, label: 'ảnh huấn luyện khuôn mặt', note: 'WIDER FACE' },
  { value: 6.3, decimals: 1, label: 'khung hình/giây trên CPU', note: 'đo thực tế' },
]

const PIPELINE = [
  { icon: Camera, title: 'Thu ảnh', desc: 'Webcam, ảnh tĩnh hoặc video (1 khung/giây).' },
  { icon: ScanFace, title: 'Phát hiện mặt', desc: 'YOLOv8n letterbox 640, NMS, ngưỡng 0.4.' },
  { icon: Crop, title: 'Cắt & chuẩn hoá', desc: 'ROI 260×260, RGB, chuẩn hoá ImageNet.' },
  { icon: Binary, title: 'Phân loại', desc: 'EfficientNet-B2 → softmax 7 lớp.' },
  { icon: BarChart3, title: 'Tổng hợp', desc: 'Gộp cửa sổ 2 giây → log, thống kê, CSV.' },
]

const FEATURES = [
  { icon: Radio, title: 'Realtime qua WebSocket', desc: 'Back-pressure 1 khung "đang bay" + xử lý khung mới nhất: không bao giờ dồn trễ. Box được nội suy 60 fps.', span: 'md:col-span-2' },
  { icon: Film, title: 'Ảnh & video', desc: 'Phân tích mọi khuôn mặt trong ảnh, hoặc dòng thời gian cảm xúc của video ≤ 60 giây.' },
  { icon: Cpu, title: 'Chạy mọi phần cứng', desc: 'ONNX Runtime tự chọn CUDA → OpenVINO → CPU. Cùng một file model.' },
  { icon: ShieldCheck, title: 'Riêng tư', desc: 'Ảnh và video không được lưu. Chỉ lưu nhãn cảm xúc đã trích xuất, theo từng tài khoản.', span: 'md:col-span-2' },
]

function StatItem({ s, i }) {
  const ref = useRef(null)
  const inView = useInView(ref, { once: true, margin: '-40px' })
  return (
    <motion.div ref={ref} {...reveal(i * 0.06)} className="px-6 py-6 sm:py-8">
      <div className="text-3xl font-bold tracking-tight text-white sm:text-4xl">
        <AnimatedNumber value={inView ? s.value : 0} decimals={s.decimals || 0} />
      </div>
      <div className="mt-1.5 text-sm text-slate-300">{s.label}</div>
      <div className="mt-0.5 font-mono text-xs text-slate-500">{s.note}</div>
    </motion.div>
  )
}

export default function Landing() {
  const token = useAuthStore((s) => s.token)
  const demoTo = token ? '/live' : '/login'

  return (
    <div className="app-bg min-h-[100dvh] overflow-x-hidden">
      {/* ===== Header ===== */}
      <header className="sticky top-0 z-40 border-b border-white/[0.04] bg-bg/60 backdrop-blur-xl">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6">
          <Logo />
          <nav className="hidden items-center gap-1 text-sm text-slate-400 md:flex">
            {[['#pipeline', 'Cách hoạt động'], ['#features', 'Tính năng'], ['#emotions', 'Cảm xúc']].map(([href, label]) => (
              <a key={href} href={href} className="rounded-lg px-3 py-2 transition hover:bg-white/[0.04] hover:text-white">{label}</a>
            ))}
          </nav>
          <div className="flex items-center gap-2">
            {!token && <Button as={Link} to="/login" variant="ghost" size="sm" className="h-9">Đăng nhập</Button>}
            <Button as={Link} to={demoTo} size="sm" className="h-9">Mở demo <ArrowRight className="h-3.5 w-3.5" /></Button>
          </div>
        </div>
      </header>

      {/* ===== Hero ===== */}
      <section className="relative mx-auto grid max-w-6xl items-center gap-12 px-4 pb-16 pt-14 sm:px-6 lg:grid-cols-[1fr_1.05fr] lg:pt-20">
        <div>
          <motion.div {...reveal(0)} className="inline-flex items-center gap-2 rounded-full bg-white/[0.04] py-1 pl-1 pr-3 text-xs text-slate-300 ring-1 ring-white/[0.08]">
            <span className="rounded-full bg-accent-500/20 px-2 py-0.5 font-semibold text-accent-300">Mới</span>
            YOLOv8n + EfficientNet-B2 · ONNX Runtime
          </motion.div>
          <motion.h1 {...reveal(0.06)} className="mt-6 text-[40px] font-bold leading-[1.06] tracking-[-0.03em] text-white sm:text-[52px] xl:text-[58px]">
            Hiểu cảm xúc<br />qua từng <span className="text-gradient whitespace-nowrap">khung hình</span>
          </motion.h1>
          <motion.p {...reveal(0.12)} className="mt-6 max-w-lg text-lg leading-relaxed text-slate-400">
            Emora phát hiện khuôn mặt và phân loại 7 cảm xúc theo thời gian thực, ngay trên máy của bạn. Webcam, ảnh hay video, kèm thống kê và xuất dữ liệu.
          </motion.p>
          <motion.div {...reveal(0.18)} className="mt-8 flex flex-wrap items-center gap-3">
            <Button as={Link} to={demoTo} size="lg">
              <Zap className="h-4 w-4" /> Thử demo ngay
            </Button>
            <Button as="a" href="#pipeline" variant="secondary" size="lg">Cách hoạt động</Button>
          </motion.div>
          <motion.div {...reveal(0.24)} className="mt-8 flex flex-wrap gap-x-6 gap-y-2 text-sm text-slate-500">
            {[[Lock, 'Không lưu ảnh'], [Cpu, 'Không cần GPU'], [Sparkles, '7 cảm xúc']].map(([Icon, t]) => (
              <span key={t} className="flex items-center gap-2"><Icon className="h-4 w-4 text-accent-400" /> {t}</span>
            ))}
          </motion.div>
        </div>

        <motion.div
          initial={{ opacity: 0, y: 30, rotateX: 8 }}
          animate={{ opacity: 1, y: 0, rotateX: 0 }}
          transition={{ duration: 1, delay: 0.15, ease: EASE }}
          style={{ transformPerspective: 1200 }}
          className="relative"
        >
          <div className="blob absolute -inset-10 -z-10 rounded-full bg-gradient-to-tr from-accent-600/25 via-transparent to-sky-glow/20 blur-3xl" />
          <HeroPreview />
        </motion.div>
      </section>

      {/* ===== So lieu ===== */}
      <section className="mx-auto max-w-6xl px-4 sm:px-6">
        <div className="panel grid grid-cols-2 divide-white/[0.06] rounded-card lg:grid-cols-4 lg:divide-x [&>*:nth-child(-n+2)]:border-b [&>*:nth-child(-n+2)]:border-white/[0.06] lg:[&>*]:border-b-0">
          {STATS.map((s, i) => <StatItem key={s.label} s={s} i={i} />)}
        </div>
      </section>

      {/* ===== Pipeline ===== */}
      <section id="pipeline" className="mx-auto max-w-6xl scroll-mt-20 px-4 py-24 sm:px-6">
        <motion.div {...reveal()} className="max-w-xl">
          <div className="text-[11px] font-semibold uppercase tracking-[0.14em] text-accent-400">Pipeline</div>
          <h2 className="mt-3 text-3xl font-bold tracking-tight text-white sm:text-4xl">Từ khung hình tới tri thức</h2>
          <p className="mt-3 text-slate-400">Hai mô hình nối tiếp, chạy trong cùng tiến trình backend. Không gọi dịch vụ bên ngoài.</p>
        </motion.div>
        <div className="relative mt-14 grid gap-6 md:grid-cols-5">
          <motion.div
            initial={{ scaleX: 0 }}
            whileInView={{ scaleX: 1 }}
            viewport={{ once: true }}
            transition={{ duration: 1.4, ease: EASE }}
            className="absolute left-[10%] right-[10%] top-6 hidden h-px origin-left bg-gradient-to-r from-accent-500/0 via-accent-400/60 to-sky-glow/0 md:block"
          />
          {PIPELINE.map((p, i) => (
            <motion.div key={p.title} {...reveal(0.1 + i * 0.08)} className="relative text-center md:text-left">
              <span className="relative mx-auto grid h-12 w-12 place-items-center rounded-2xl bg-surface-2 text-accent-300 ring-1 ring-white/10 md:mx-0">
                <p.icon className="h-5 w-5" />
                <span className="absolute -right-1.5 -top-1.5 grid h-5 w-5 place-items-center rounded-full bg-accent-500 font-mono text-[10px] font-bold text-white">{i + 1}</span>
              </span>
              <h3 className="mt-4 font-semibold text-white">{p.title}</h3>
              <p className="mt-1 text-sm leading-relaxed text-slate-400">{p.desc}</p>
            </motion.div>
          ))}
        </div>
      </section>

      {/* ===== Tinh nang ===== */}
      <section id="features" className="mx-auto max-w-6xl scroll-mt-20 px-4 pb-24 sm:px-6">
        <motion.h2 {...reveal()} className="text-3xl font-bold tracking-tight text-white sm:text-4xl">Thiết kế cho một bản demo đáng tin</motion.h2>
        <div className="mt-10 grid gap-5 md:grid-cols-3">
          {FEATURES.map((f, i) => (
            <motion.div
              key={f.title}
              {...reveal(i * 0.06)}
              whileHover={{ y: -4 }}
              className={`panel group relative overflow-hidden rounded-card p-6 ${f.span || ''}`}
            >
              <div className="absolute -right-12 -top-12 h-40 w-40 rounded-full bg-accent-500/10 blur-2xl transition-opacity duration-500 group-hover:opacity-100 md:opacity-0" />
              <span className="grid h-11 w-11 place-items-center rounded-xl bg-gradient-to-br from-accent-500/25 to-sky-glow/10 text-accent-300 ring-1 ring-white/10">
                <f.icon className="h-5 w-5" />
              </span>
              <h3 className="mt-5 text-lg font-semibold text-white">{f.title}</h3>
              <p className="mt-2 max-w-md text-sm leading-relaxed text-slate-400">{f.desc}</p>
            </motion.div>
          ))}
        </div>
      </section>

      {/* ===== 7 cam xuc ===== */}
      <section id="emotions" className="mx-auto max-w-6xl scroll-mt-20 px-4 pb-24 sm:px-6">
        <motion.h2 {...reveal()} className="text-3xl font-bold tracking-tight text-white sm:text-4xl">7 cảm xúc nhận diện được</motion.h2>
        <div className="mt-10 grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-7">
          {EMOTIONS.map((e, i) => (
            <motion.div
              key={e}
              {...reveal(i * 0.05)}
              whileHover={{ y: -6, scale: 1.03 }}
              className="panel rounded-card p-5 text-center"
              style={{ boxShadow: `inset 0 -2px 0 ${emoColor(e)}` }}
            >
              <div className="text-4xl">{emoEmoji(e)}</div>
              <div className="mt-3 text-sm font-semibold text-white">{emoLabel(e)}</div>
            </motion.div>
          ))}
        </div>
      </section>

      {/* ===== CTA ===== */}
      <section className="mx-auto max-w-6xl px-4 pb-24 sm:px-6">
        <motion.div {...reveal()} className="ring-gradient relative overflow-hidden rounded-[24px] bg-gradient-to-br from-accent-600/20 via-surface to-sky-glow/10 px-6 py-14 text-center sm:px-12">
          <h2 className="text-3xl font-bold tracking-tight text-white sm:text-4xl">Sẵn sàng thử?</h2>
          <p className="mx-auto mt-3 max-w-md text-slate-300">Đăng ký tài khoản trong vài giây, bật webcam và xem mô hình làm việc.</p>
          <Button as={Link} to={demoTo} size="lg" className="mt-8">Bắt đầu demo <ArrowRight className="h-4 w-4" /></Button>
        </motion.div>
      </section>

      <footer className="border-t border-white/[0.05]">
        <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-3 px-4 py-8 text-sm text-slate-500 sm:flex-row sm:px-6">
          <Logo />
          <span className="font-mono text-xs">YOLOv8n · EfficientNet-B2 · ONNX Runtime · FastAPI · React</span>
        </div>
      </footer>
    </div>
  )
}
