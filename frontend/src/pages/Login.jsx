import { useState } from 'react'
import { Link, Navigate, useNavigate } from 'react-router-dom'
import { AnimatePresence, motion } from 'motion/react'
import { ArrowLeft, Eye, EyeOff, Loader2, Lock, LogIn, User, UserPlus } from 'lucide-react'
import { useAuthStore } from '../stores/auth'
import Button from '../components/ui/Button'
import Logo from '../components/ui/Logo'
import Segmented from '../components/ui/Segmented'
import HeroPreview from '../components/HeroPreview'

const MODES = [
  { value: 'login', label: 'Đăng nhập', icon: LogIn },
  { value: 'register', label: 'Đăng ký', icon: UserPlus },
]

export default function Login() {
  const navigate = useNavigate()
  const token = useAuthStore((s) => s.token)
  const login = useAuthStore((s) => s.login)
  const register = useAuthStore((s) => s.register)

  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [show, setShow] = useState(false)
  const [mode, setMode] = useState('login')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [shake, setShake] = useState(0)

  if (token) return <Navigate to="/live" replace />

  async function onSubmit(e) {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      if (mode === 'register') await register(username, password)
      await login(username, password)
      navigate('/live')
    } catch (err) {
      setError(err?.response?.data?.detail || 'Không kết nối được máy chủ. Backend đã chạy chưa?')
      setShake((n) => n + 1)
    } finally {
      setBusy(false)
    }
  }

  const field =
    'flex h-12 items-center gap-3 rounded-xl bg-white/[0.04] px-4 ring-1 ring-white/[0.08] transition focus-within:bg-white/[0.06] focus-within:ring-2 focus-within:ring-accent-500/70'
  const input = 'w-full bg-transparent text-[15px] text-white placeholder:text-slate-500 focus:outline-none'

  return (
    <div className="app-bg grid min-h-[100dvh] lg:grid-cols-[1.1fr_1fr]">
      {/* ===== Panel minh hoa ===== */}
      <div className="relative hidden overflow-hidden border-r border-white/[0.05] lg:block">
        <div className="blob absolute -left-24 top-10 h-96 w-96 rounded-full bg-accent-600/30 blur-3xl" />
        <div className="blob absolute -bottom-20 right-0 h-80 w-80 rounded-full bg-sky-glow/20 blur-3xl" style={{ animationDelay: '-6s' }} />
        <div className="relative flex h-full flex-col justify-between p-12">
          <Link to="/"><Logo size="lg" /></Link>
          <motion.div initial={{ opacity: 0, y: 24 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.9, ease: [0.16, 1, 0.3, 1] }} className="max-w-xl">
            <HeroPreview interval={2000} />
            <h2 className="mt-10 text-3xl font-bold leading-tight tracking-tight text-white">
              Phát hiện khuôn mặt, đọc <span className="text-gradient">7 cảm xúc</span> theo thời gian thực.
            </h2>
            <p className="mt-3 text-slate-400">Toàn bộ suy luận chạy trên máy bạn. Ảnh không bao giờ được lưu.</p>
          </motion.div>
          <span className="font-mono text-xs text-slate-500">YOLOv8n · EfficientNet-B2 · ONNX Runtime</span>
        </div>
      </div>

      {/* ===== Form ===== */}
      <div className="flex items-center justify-center px-5 py-10">
        <motion.div
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.6, ease: [0.16, 1, 0.3, 1] }}
          className="w-full max-w-[400px]"
        >
          <Link to="/" className="mb-10 inline-flex items-center gap-2 text-sm text-slate-400 transition hover:text-white">
            <ArrowLeft className="h-4 w-4" /> Trang chủ
          </Link>
          <div className="mb-8 lg:hidden"><Logo size="lg" /></div>

          <AnimatePresence mode="wait">
            <motion.div key={mode} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -6 }} transition={{ duration: 0.2 }}>
              <h1 className="text-[28px] font-bold tracking-tight text-white">
                {mode === 'login' ? 'Chào mừng trở lại' : 'Tạo tài khoản'}
              </h1>
              <p className="mt-1.5 text-sm text-slate-400">
                {mode === 'login' ? 'Đăng nhập để mở bản demo nhận diện cảm xúc.' : 'Chỉ cần tên đăng nhập và mật khẩu — không cần email.'}
              </p>
            </motion.div>
          </AnimatePresence>

          <Segmented options={MODES} value={mode} onChange={(m) => { setMode(m); setError('') }} className="mt-6 w-full [&>button]:flex-1 [&>button]:justify-center" />

          <motion.form
            key={shake}
            animate={shake ? { x: [0, -10, 10, -6, 6, 0] } : {}}
            transition={{ duration: 0.4 }}
            onSubmit={onSubmit}
            className="mt-6 space-y-4"
          >
            <div className="space-y-1.5">
              <label htmlFor="username" className="text-sm font-medium text-slate-300">Tên đăng nhập</label>
              <div className={field}>
                <User className="h-4 w-4 shrink-0 text-slate-500" />
                <input id="username" value={username} onChange={(e) => setUsername(e.target.value)} required autoComplete="username" autoFocus placeholder="vd: thanh" className={input} />
              </div>
            </div>

            <div className="space-y-1.5">
              <label htmlFor="password" className="text-sm font-medium text-slate-300">Mật khẩu</label>
              <div className={field}>
                <Lock className="h-4 w-4 shrink-0 text-slate-500" />
                <input
                  id="password"
                  type={show ? 'text' : 'password'}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                  autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
                  placeholder="••••••••"
                  className={input}
                />
                <button type="button" onClick={() => setShow((v) => !v)} className="text-slate-500 transition hover:text-white" aria-label={show ? 'Ẩn mật khẩu' : 'Hiện mật khẩu'}>
                  {show ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </div>
            </div>

            <AnimatePresence>
              {error && (
                <motion.p
                  initial={{ opacity: 0, height: 0 }}
                  animate={{ opacity: 1, height: 'auto' }}
                  exit={{ opacity: 0, height: 0 }}
                  className="overflow-hidden rounded-xl bg-red-500/10 px-4 py-3 text-sm text-red-300 ring-1 ring-red-500/20"
                >
                  {error}
                </motion.p>
              )}
            </AnimatePresence>

            <Button type="submit" size="lg" disabled={busy} className="w-full">
              {busy && <Loader2 className="h-4 w-4 animate-spin" />}
              {busy ? 'Đang xử lý…' : mode === 'login' ? 'Đăng nhập' : 'Tạo tài khoản & vào demo'}
            </Button>
          </motion.form>

          <p className="mt-8 text-center text-xs text-slate-500">
            Mật khẩu được băm bằng bcrypt. Phiên đăng nhập dùng JWT, hết hạn sau 24 giờ.
          </p>
        </motion.div>
      </div>
    </div>
  )
}
