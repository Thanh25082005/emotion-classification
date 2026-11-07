import { emoColor, emoEmoji, emoLabel } from './emotions'

/**
 * Ve 1 khuon mat len canvas: khung mo + 4 goc ngam phat sang + nhan dang pill.
 * (x, y, w, h) theo pixel canvas; alpha 0..1 (de lam mo dan / lam noi bat).
 */
export function drawFace(ctx, { x, y, w, h, emotion, score, alpha = 1 }) {
  const W = ctx.canvas.width
  const fontSize = Math.max(16, Math.round(W / 46))
  const lw = Math.max(2, Math.round(W / 320))
  const color = emoColor(emotion)
  const a = Math.max(0, Math.min(1, alpha))

  ctx.save()
  ctx.font = `600 ${fontSize}px Geist, sans-serif`
  ctx.textBaseline = 'middle'

  ctx.globalAlpha = a * 0.35
  ctx.strokeStyle = color
  ctx.lineWidth = 1
  ctx.strokeRect(x, y, w, h)

  ctx.globalAlpha = a
  ctx.lineWidth = lw * 1.6
  ctx.lineCap = 'round'
  ctx.shadowColor = color
  ctx.shadowBlur = 14
  const c = Math.min(w, h) * 0.22
  ctx.beginPath()
  ctx.moveTo(x, y + c); ctx.lineTo(x, y); ctx.lineTo(x + c, y)
  ctx.moveTo(x + w - c, y); ctx.lineTo(x + w, y); ctx.lineTo(x + w, y + c)
  ctx.moveTo(x + w, y + h - c); ctx.lineTo(x + w, y + h); ctx.lineTo(x + w - c, y + h)
  ctx.moveTo(x + c, y + h); ctx.lineTo(x, y + h); ctx.lineTo(x, y + h - c)
  ctx.stroke()
  ctx.shadowBlur = 0

  const label = `${emoEmoji(emotion)} ${emoLabel(emotion)}  ${(score * 100).toFixed(0)}%`
  const padX = fontSize * 0.6
  const th = fontSize * 1.9
  const tw = ctx.measureText(label).width + padX * 2
  const ly = y - th - 8 < 0 ? y + h + 8 : y - th - 8
  ctx.fillStyle = 'rgba(6,7,11,0.82)'
  ctx.beginPath()
  if (ctx.roundRect) ctx.roundRect(x, ly, tw, th, th / 2)
  else ctx.rect(x, ly, tw, th)
  ctx.fill()
  ctx.strokeStyle = color + '88'
  ctx.lineWidth = 1
  ctx.stroke()
  ctx.fillStyle = '#fff'
  ctx.fillText(label, x + padX, ly + th / 2 + 1)
  ctx.restore()
}
