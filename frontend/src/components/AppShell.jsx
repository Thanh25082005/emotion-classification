import { useEffect, useState } from 'react'
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom'
import { motion } from 'motion/react'
import { BarChart3, Cpu, LogOut, Radio, ScanSearch } from 'lucide-react'
import { api } from '../services/api'
import { useAuthStore } from '../stores/auth'
import Logo from './ui/Logo'

const LINKS = [
  { to: '/live', label: 'Trực tiếp', hint: 'Webcam realtime', icon: Radio },
  { to: '/analyze', label: 'Phân tích', hint: 'Ảnh & video', icon: ScanSearch },
  { to: '/history', label: 'Thống kê', hint: 'Lịch sử & CSV', icon: BarChart3 },
]

// Ping /api/health dinh ky -> hien trang thai backend o sidebar.
function useBackendStatus(intervalMs = 10000) {
  const [ok, setOk] = useState(null)
  useEffect(() => {
    let alive = true
    const ping = () =>
      api.get('/health', { timeout: 3000 }).then(() => alive && setOk(true)).catch(() => alive && setOk(false))
    ping()
    const id = setInterval(ping, intervalMs)
    return () => { alive = false; clearInterval(id) }
  }, [intervalMs])
  return ok
}

function StatusDot({ ok }) {
  const color = ok == null ? 'bg-slate-500' : ok ? 'bg-emerald-400' : 'bg-red-500'
  return (
    <span className="relative flex h-2 w-2">
      {ok && <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400 opacity-60" />}
      <span className={`relative inline-flex h-2 w-2 rounded-full ${color}`} />
    </span>
  )
}

export default function AppShell() {
  const { pathname } = useLocation()
  const navigate = useNavigate()
  const user = useAuthStore((s) => s.user)
  const logout = useAuthStore((s) => s.logout)
  const backendOk = useBackendStatus()

  function onLogout() {
    logout()
    navigate('/login')
  }

  const initial = (user?.username || '?').charAt(0).toUpperCase()

  return (
    <div className="app-bg min-h-[100dvh]">
      {/* ===== Sidebar (desktop) ===== */}
      <aside className="fixed inset-y-0 left-0 z-40 hidden w-64 flex-col border-r border-white/[0.06] bg-surface/70 px-4 py-5 backdrop-blur-xl lg:flex">
        <NavLink to="/" className="px-2"><Logo /></NavLink>

        <div className="mt-8 px-2 text-[11px] font-semibold uppercase tracking-[0.14em] text-slate-500">Demo</div>
        <nav className="mt-2 space-y-1">
          {LINKS.map((l) => {
            const active = pathname.startsWith(l.to)
            return (
              <NavLink key={l.to} to={l.to} className="relative block rounded-xl px-3 py-2.5">
                {active && (
                  <motion.span
                    layoutId="side-active"
                    className="absolute inset-0 rounded-xl bg-white/[0.07] ring-1 ring-white/[0.08]"
                    transition={{ type: 'spring', stiffness: 380, damping: 32 }}
                  >
                    <span className="absolute left-0 top-1/2 h-5 w-[3px] -translate-y-1/2 rounded-r bg-gradient-to-b from-accent-400 to-sky-glow" />
                  </motion.span>
                )}
                <span className="relative flex items-center gap-3">
                  <l.icon className={`h-[18px] w-[18px] transition-colors ${active ? 'text-accent-300' : 'text-slate-500'}`} />
                  <span>
                    <span className={`block text-sm font-semibold ${active ? 'text-white' : 'text-slate-300'}`}>{l.label}</span>
                    <span className="block text-xs text-slate-500">{l.hint}</span>
                  </span>
                </span>
              </NavLink>
            )
          })}
        </nav>

        {/* The thong tin he thong */}
        <div className="mt-auto space-y-3">
          <div className="rounded-xl bg-white/[0.03] p-3 ring-1 ring-white/[0.06]">
            <div className="flex items-center justify-between text-xs">
              <span className="font-semibold text-slate-300">Backend</span>
              <span className="flex items-center gap-1.5 text-slate-400">
                <StatusDot ok={backendOk} />
                {backendOk == null ? 'Đang kiểm tra' : backendOk ? 'Hoạt động' : 'Mất kết nối'}
              </span>
            </div>
            <div className="mt-3 space-y-1.5 font-mono text-[11px] text-slate-500">
              <div className="flex items-center gap-2"><Cpu className="h-3 w-3" /> YOLOv8n · EfficientNet-B2</div>
              <div className="pl-5">ONNX Runtime · 7 cảm xúc</div>
            </div>
          </div>

          <div className="flex items-center gap-3 rounded-xl px-2 py-1.5">
            <span className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-gradient-to-br from-accent-500 to-sky-glow text-sm font-bold text-white">
              {initial}
            </span>
            <div className="min-w-0 flex-1">
              <div className="truncate text-sm font-semibold text-white">{user?.username || '...'}</div>
              <div className="text-xs text-slate-500">Đã đăng nhập</div>
            </div>
            <button
              onClick={onLogout}
              className="grid h-8 w-8 place-items-center rounded-lg text-slate-500 transition hover:bg-white/[0.06] hover:text-white"
              title="Đăng xuất"
              aria-label="Đăng xuất"
            >
              <LogOut className="h-4 w-4" />
            </button>
          </div>
        </div>
      </aside>

      {/* ===== Top bar (mobile) ===== */}
      <header className="sticky top-0 z-40 flex h-14 items-center justify-between border-b border-white/[0.06] bg-bg/80 px-4 backdrop-blur-xl lg:hidden">
        <NavLink to="/"><Logo /></NavLink>
        <div className="flex items-center gap-3">
          <StatusDot ok={backendOk} />
          <button onClick={onLogout} className="grid h-9 w-9 place-items-center rounded-lg text-slate-400 hover:bg-white/[0.06]" aria-label="Đăng xuất">
            <LogOut className="h-4 w-4" />
          </button>
        </div>
      </header>

      {/* ===== Noi dung (chuyen trang mem) ===== */}
      <main className="pb-24 lg:pb-10 lg:pl-64">
        <motion.div
          key={pathname}
          initial={{ opacity: 0, y: 10, filter: 'blur(6px)' }}
          animate={{ opacity: 1, y: 0, filter: 'blur(0px)' }}
          transition={{ duration: 0.45, ease: [0.16, 1, 0.3, 1] }}
          className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-10 lg:py-10"
        >
          <Outlet />
        </motion.div>
      </main>

      {/* ===== Tab bar (mobile) ===== */}
      <nav className="fixed inset-x-3 bottom-3 z-40 flex rounded-2xl border border-white/[0.08] bg-surface-2/90 p-1.5 backdrop-blur-xl lg:hidden">
        {LINKS.map((l) => {
          const active = pathname.startsWith(l.to)
          return (
            <NavLink key={l.to} to={l.to} className="relative flex flex-1 flex-col items-center gap-0.5 rounded-xl py-2">
              {active && (
                <motion.span layoutId="tab-active" className="absolute inset-0 rounded-xl bg-white/[0.08]" />
              )}
              <l.icon className={`relative h-5 w-5 ${active ? 'text-accent-300' : 'text-slate-500'}`} />
              <span className={`relative text-[11px] font-semibold ${active ? 'text-white' : 'text-slate-500'}`}>{l.label}</span>
            </NavLink>
          )
        })}
      </nav>
    </div>
  )
}
