import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from 'recharts'
import { BarChart3, Database, Download, Layers, Radio, RefreshCw, Sparkles } from 'lucide-react'
import { api } from '../services/api'
import Card, { CardLabel } from '../components/ui/Card'
import Button from '../components/ui/Button'
import PageHeader from '../components/ui/PageHeader'
import AnimatedNumber from '../components/ui/AnimatedNumber'
import ProbBars from '../components/ProbBars'
import { EMOTIONS, emoColor, emoEmoji, emoLabel, emoVi } from '../lib/emotions'

export default function History() {
  const [stats, setStats] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [active, setActive] = useState(null) // lat cat dang re chuot tren donut

  function load() {
    setLoading(true)
    setError('')
    api
      .get('/logs/stats')
      .then((res) => setStats(res.data))
      .catch((e) => setError(e?.response?.data?.detail || 'Không tải được thống kê'))
      .finally(() => setLoading(false))
  }
  useEffect(load, [])

  async function downloadCSV() {
    try {
      const res = await api.get('/logs/export.csv', { responseType: 'blob' })
      const url = URL.createObjectURL(res.data)
      const a = document.createElement('a')
      a.href = url
      a.download = 'emotions.csv'
      document.body.appendChild(a)
      a.click()
      a.remove()
      URL.revokeObjectURL(url)
    } catch {
      setError('Tải CSV thất bại')
    }
  }

  const counts = stats?.counts || {}
  const total = stats?.total || 0
  const data = EMOTIONS.filter((e) => counts[e]).map((e) => ({ name: e, value: counts[e] }))
  const dominant = data.length ? data.reduce((a, b) => (b.value > a.value ? b : a)).name : null
  const focus = active ?? dominant
  const positive = total ? (((counts.happy || 0) + (counts.surprise || 0)) / total) * 100 : 0

  return (
    <>
      <PageHeader
        eyebrow="Dữ liệu · Lịch sử"
        title="Thống kê cảm xúc"
        description="Tổng hợp từ các phiên trực tiếp: hệ thống ghi tối đa 1 bản ghi mỗi 2 giây (cảm xúc xuất hiện nhiều nhất trong khoảng đó)."
        actions={
          <>
            <Button variant="ghost" onClick={load} aria-label="Tải lại"><RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} /></Button>
            <Button variant="secondary" onClick={downloadCSV} disabled={!total}>
              <Download className="h-4 w-4" /> Xuất CSV
            </Button>
          </>
        }
      />

      {error && <p className="mb-5 rounded-xl bg-red-500/10 px-4 py-3 text-sm text-red-300 ring-1 ring-red-500/20">{error}</p>}

      {loading && !stats && (
        <div className="space-y-5">
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {[0, 1, 2, 3].map((i) => <div key={i} className="skeleton h-28 rounded-card" />)}
          </div>
          <div className="grid gap-5 lg:grid-cols-2">
            {[0, 1].map((i) => <div key={i} className="skeleton h-80 rounded-card" />)}
          </div>
        </div>
      )}

      {stats && total === 0 && (
        <Card className="grid place-items-center px-6 py-16 text-center">
          <span className="grid h-14 w-14 place-items-center rounded-2xl bg-white/[0.04] ring-1 ring-white/[0.08]">
            <BarChart3 className="h-6 w-6 text-slate-500" />
          </span>
          <p className="mt-4 text-lg font-semibold text-white">Chưa có dữ liệu</p>
          <p className="mt-1 max-w-sm text-sm text-slate-400">Bật trang Trực tiếp vài chục giây để hệ thống ghi nhận cảm xúc, rồi quay lại đây.</p>
          <Button as={Link} to="/live" className="mt-6"><Radio className="h-4 w-4" /> Mở trang Trực tiếp</Button>
        </Card>
      )}

      {stats && total > 0 && (
        <div className="space-y-5">
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
            <Kpi icon={Database} label="Tổng bản ghi" value={<AnimatedNumber value={total} />} sub={`≈ ${Math.round((total * 2) / 60)} phút ghi nhận`} />
            <Kpi
              icon={Sparkles}
              label="Cảm xúc nổi bật"
              value={<span style={{ color: emoColor(dominant) }}>{emoEmoji(dominant)} {emoLabel(dominant)}</span>}
              sub={`${Math.round((counts[dominant] / total) * 100)}% số bản ghi`}
              delay={0.05}
            />
            <Kpi icon={Layers} label="Số loại cảm xúc" value={<><AnimatedNumber value={data.length} /><span className="text-slate-500">/7</span></>} sub="đã xuất hiện" delay={0.1} />
            <Kpi icon={BarChart3} label="Tích cực" value={<AnimatedNumber value={positive} suffix="%" />} sub="happy + surprise" delay={0.15} />
          </div>

          <div className="grid gap-5 lg:grid-cols-2">
            <Card delay={0.1} className="p-5">
              <CardLabel>Tỉ lệ cảm xúc</CardLabel>
              <div className="relative">
                <ResponsiveContainer width="100%" height={300}>
                  <PieChart>
                    <Pie
                      data={data}
                      dataKey="value"
                      nameKey="name"
                      innerRadius={82}
                      outerRadius={118}
                      paddingAngle={3}
                      cornerRadius={6}
                      stroke="none"
                      animationDuration={900}
                      onMouseEnter={(_, i) => setActive(data[i].name)}
                      onMouseLeave={() => setActive(null)}
                    >
                      {data.map((d) => (
                        <Cell key={d.name} fill={emoColor(d.name)} opacity={focus && focus !== d.name ? 0.35 : 1} style={{ transition: 'opacity .2s', outline: 'none' }} />
                      ))}
                    </Pie>
                    <Tooltip
                      contentStyle={{ background: '#11141c', border: '1px solid rgba(255,255,255,0.1)', borderRadius: 12, color: '#e5e7ef', fontSize: 12 }}
                      formatter={(v, n) => [`${v} lần`, emoLabel(n)]}
                    />
                  </PieChart>
                </ResponsiveContainer>
                {/* nhan o giua donut */}
                <div className="pointer-events-none absolute inset-0 grid place-items-center text-center">
                  <div>
                    <div className="text-3xl">{emoEmoji(focus)}</div>
                    <div className="mt-1 text-lg font-bold text-white">{Math.round(((counts[focus] || 0) / total) * 100)}%</div>
                    <div className="text-xs text-slate-400">{emoVi(focus)}</div>
                  </div>
                </div>
              </div>
            </Card>

            <Card delay={0.15} className="p-5">
              <CardLabel>Phân bố chi tiết</CardLabel>
              <div className="mt-5"><ProbBars values={counts} sort /></div>
            </Card>
          </div>
        </div>
      )}
    </>
  )
}

function Kpi({ icon: Icon, label, value, sub, delay = 0 }) {
  return (
    <Card delay={delay} className="p-5">
      <CardLabel icon={Icon}>{label}</CardLabel>
      <div className="mt-3 text-[28px] font-bold leading-none tracking-tight text-white">{value}</div>
      {sub && <div className="mt-2 text-xs text-slate-500">{sub}</div>}
    </Card>
  )
}
