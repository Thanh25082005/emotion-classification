import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { emoColor, emoEmoji, emoLabel } from '../lib/emotions'

// Do tin cay theo thoi gian, moi diem to mau theo cam xuc. samples: [{t, emotion, score}]
export default function EmotionTimeline({ samples = [], height = 240 }) {
  if (!samples.length) {
    return <p className="py-10 text-center text-sm text-slate-500">Biểu đồ sẽ hiện khi có dữ liệu.</p>
  }
  const data = samples.map((s) => ({ ...s, pct: Math.round(s.score * 100) }))

  return (
    <ResponsiveContainer width="100%" height={height}>
      <AreaChart data={data} margin={{ top: 10, right: 8, bottom: 0, left: -18 }}>
        <defs>
          <linearGradient id="tl-fill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#6c72ff" stopOpacity={0.35} />
            <stop offset="100%" stopColor="#6c72ff" stopOpacity={0} />
          </linearGradient>
        </defs>
        <CartesianGrid strokeDasharray="3 6" stroke="rgba(255,255,255,0.06)" vertical={false} />
        <XAxis dataKey="t" unit="s" tick={{ fontSize: 11, fill: '#64748b' }} axisLine={false} tickLine={false} />
        <YAxis domain={[0, 100]} unit="%" tick={{ fontSize: 11, fill: '#64748b' }} axisLine={false} tickLine={false} />
        <Tooltip
          cursor={{ stroke: 'rgba(255,255,255,0.15)' }}
          contentStyle={{ background: '#11141c', border: '1px solid rgba(255,255,255,0.1)', borderRadius: 12, color: '#e5e7ef', fontSize: 12 }}
          formatter={(v, _n, p) => [`${emoEmoji(p.payload.emotion)} ${emoLabel(p.payload.emotion)} · ${v}%`, 'Cảm xúc']}
          labelFormatter={(l) => `Giây thứ ${l}`}
        />
        <Area
          type="monotone"
          dataKey="pct"
          stroke="#8f9bff"
          strokeWidth={2}
          fill="url(#tl-fill)"
          animationDuration={900}
          dot={(p) => (
            <circle key={p.index} cx={p.cx} cy={p.cy} r={3.5} fill={emoColor(p.payload.emotion)} stroke="#06070b" strokeWidth={1.5} />
          )}
          activeDot={{ r: 5 }}
        />
      </AreaChart>
    </ResponsiveContainer>
  )
}
