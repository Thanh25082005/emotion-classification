import { emoColor, emoLabel } from '../lib/emotions'

/**
 * Dai mau cam xuc theo thoi gian: moi mau 1 vach, chieu cao theo do tin cay.
 * samples: [{t, emotion, score}]; onPick(sample): bam vao vach (vd tua video).
 */
export default function EmotionRibbon({ samples = [], height = 56, onPick }) {
  if (!samples.length) {
    return (
      <div className="grid place-items-center rounded-xl bg-white/[0.02] text-sm text-slate-500 ring-1 ring-white/5" style={{ height }}>
        Chưa có mẫu nào
      </div>
    )
  }
  return (
    <div className="flex items-end gap-[2px] overflow-hidden rounded-xl bg-white/[0.02] p-2 ring-1 ring-white/5" style={{ height }}>
      {samples.map((s, i) => (
        <button
          key={i}
          type="button"
          onClick={onPick ? () => onPick(s) : undefined}
          title={`${s.t}s · ${emoLabel(s.emotion)} ${Math.round(s.score * 100)}%`}
          className={`min-w-[3px] flex-1 rounded-sm transition-[filter,transform] duration-150 ${
            onPick ? 'cursor-pointer hover:brightness-125 hover:scale-y-105' : 'cursor-default'
          }`}
          style={{ height: `${Math.max(18, s.score * 100)}%`, background: emoColor(s.emotion), transformOrigin: 'bottom' }}
        />
      ))}
    </div>
  )
}
