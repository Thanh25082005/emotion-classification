import { useEffect, useRef, useState } from 'react'
import { AnimatePresence, motion } from 'motion/react'
import { Camera, CameraOff, Gauge, Loader2, Timer, Users, Wifi, WifiOff } from 'lucide-react'
import { connectEmotionWS } from '../services/ws'
import { emoColor, emoEmoji, emoLabel } from '../lib/emotions'

// Back-pressure: chi gui frame moi khi da nhan ket qua frame truoc (in-flight = 1)
// -> client tu khop toc do backend, KHONG don frame -> box khong tre don.
const JPEG_QUALITY = 0.6
const SEND_WATCHDOG_MS = 4000 // qua lau khong co ket qua -> coi nhu mat frame, gui lai
const SMOOTH = 14 // toc do noi suy box (lon = bam sat hon); doc lap voi fps man hinh

const center = (b) => [(b[0] + b[2]) / 2, (b[1] + b[3]) / 2]

/**
 * Webcam -> gui JPEG qua WS -> ve box + nhan len overlay canvas.
 * Box duoc NOI SUY giua cac ket qua (60fps) nen di chuyen muot du model chi chay ~6fps.
 * onFaces(faces): goi moi khi co ket qua moi (cho panel ben ngoai).
 */
export default function WebcamView({ token, onFaces }) {
  const videoRef = useRef(null)
  const overlayRef = useRef(null)
  const captureRef = useRef(null)
  const wsRef = useRef(null)
  const streamRef = useRef(null)
  const targetsRef = useRef([]) // ket qua moi nhat tu server
  const shownRef = useRef([]) // box dang ve (dang noi suy toi target)
  const onFacesRef = useRef(onFaces)
  onFacesRef.current = onFaces
  const cameraOnRef = useRef(true)
  const inFlightRef = useRef(false)
  const lastSentRef = useRef(0)
  const lastMsgRef = useRef(0)

  const [status, setStatus] = useState('connecting') // connecting | connected | disconnected | error
  const [camState, setCamState] = useState('starting') // starting | ready | error
  const [error, setError] = useState('')
  const [cameraOn, setCameraOn] = useState(true)
  const [faceCount, setFaceCount] = useState(0)
  const [metrics, setMetrics] = useState({ latency: 0, fps: 0 })

  function toggleCamera() {
    const next = !cameraOnRef.current
    cameraOnRef.current = next
    setCameraOn(next)
    if (streamRef.current) streamRef.current.getVideoTracks().forEach((t) => (t.enabled = next))
    if (!next) {
      inFlightRef.current = false
      targetsRef.current = []
      setFaceCount(0)
      onFacesRef.current?.([])
    }
  }

  useEffect(() => {
    let rafId = null
    let reconnectTimer = null
    let closedByUs = false
    let lastFrameTs = performance.now()

    function openWS() {
      wsRef.current = connectEmotionWS({
        token,
        onOpen: () => setStatus('connected'),
        onClose: (ev) => {
          setStatus('disconnected')
          targetsRef.current = []
          if (closedByUs) return
          if (ev?.code === 1008) {
            setError('Phiên đăng nhập không hợp lệ. Hãy đăng nhập lại.')
            return
          }
          reconnectTimer = setTimeout(openWS, 1000)
        },
        onError: () => setStatus('error'),
        onMessage: (msg) => {
          const now = performance.now()
          inFlightRef.current = false
          const latency = now - lastSentRef.current
          const interval = lastMsgRef.current ? now - lastMsgRef.current : 0
          lastMsgRef.current = now
          // trung binh truot (EMA) de so lieu khong nhay
          setMetrics((m) => ({
            latency: m.latency ? m.latency * 0.8 + latency * 0.2 : latency,
            fps: interval ? (m.fps ? m.fps * 0.8 + (1000 / interval) * 0.2 : 1000 / interval) : m.fps,
          }))
          const faces = msg.faces || []
          targetsRef.current = faces
          setFaceCount(faces.length)
          onFacesRef.current?.(faces)
        },
      })
    }

    async function start() {
      try {
        const stream = await navigator.mediaDevices.getUserMedia({
          video: { width: { ideal: 1280 }, height: { ideal: 720 } },
          audio: false,
        })
        if (closedByUs) return stream.getTracks().forEach((t) => t.stop())
        streamRef.current = stream
        const video = videoRef.current
        video.srcObject = stream
        await video.play()
        setCamState('ready')
      } catch (e) {
        setCamState('error')
        setError('Không truy cập được webcam: ' + e.message)
        return
      }
      openWS()
      const loop = (ts) => {
        const dt = Math.min(0.1, (ts - lastFrameTs) / 1000)
        lastFrameTs = ts
        step(dt)
        draw()
        trySend()
        rafId = requestAnimationFrame(loop)
      }
      rafId = requestAnimationFrame(loop)
    }

    function trySend() {
      const video = videoRef.current
      const ws = wsRef.current
      if (!cameraOnRef.current) return
      if (!video || !ws || ws.readyState !== WebSocket.OPEN || !video.videoWidth) return
      if (inFlightRef.current && performance.now() - lastSentRef.current < SEND_WATCHDOG_MS) return

      const cap = captureRef.current
      cap.width = video.videoWidth
      cap.height = video.videoHeight
      cap.getContext('2d').drawImage(video, 0, 0, cap.width, cap.height)
      inFlightRef.current = true
      lastSentRef.current = performance.now()
      cap.toBlob(
        (blob) => {
          if (blob && ws.readyState === WebSocket.OPEN) ws.send(blob)
          else inFlightRef.current = false
        },
        'image/jpeg',
        JPEG_QUALITY,
      )
    }

    // Ghep moi target voi box dang ve gan nhat -> noi suy; box moi hien dan, box mat mo dan.
    function step(dt) {
      const k = 1 - Math.exp(-SMOOTH * dt)
      const shown = shownRef.current
      const used = new Set()
      for (const t of targetsRef.current) {
        const [tx, ty] = center(t.box)
        let best = -1
        let bestD = Infinity
        shown.forEach((s, i) => {
          if (used.has(i)) return
          const [sx, sy] = center(s.box)
          const d = Math.hypot(tx - sx, ty - sy)
          if (d < bestD) { bestD = d; best = i }
        })
        const maxJump = Math.max(t.box[2] - t.box[0], t.box[3] - t.box[1]) * 1.5
        if (best >= 0 && bestD < maxJump) {
          used.add(best)
          const s = shown[best]
          s.box = s.box.map((v, j) => v + (t.box[j] - v) * k)
          s.emotion = t.emotion
          s.score = t.score
          s.alpha += (1 - s.alpha) * k
        } else {
          shown.push({ box: [...t.box], emotion: t.emotion, score: t.score, alpha: 0 })
          used.add(shown.length - 1)
        }
      }
      shown.forEach((s, i) => {
        if (!used.has(i)) s.alpha -= s.alpha * k * 1.4
      })
      shownRef.current = shown.filter((s, i) => used.has(i) || s.alpha > 0.02)
    }

    function draw() {
      const video = videoRef.current
      const canvas = overlayRef.current
      if (!video || !canvas || !video.videoWidth) return
      if (canvas.width !== video.videoWidth) canvas.width = video.videoWidth
      if (canvas.height !== video.videoHeight) canvas.height = video.videoHeight

      const ctx = canvas.getContext('2d')
      ctx.clearRect(0, 0, canvas.width, canvas.height)
      const W = canvas.width
      const fontSize = Math.max(16, Math.round(W / 46))
      const lw = Math.max(2, Math.round(W / 320))
      ctx.font = `600 ${fontSize}px Geist, sans-serif`
      ctx.textBaseline = 'middle'

      for (const f of shownRef.current) {
        const [x1, y1, x2, y2] = f.box
        // video lat guong (selfie), frame gui di KHONG lat -> lat toa do X
        const fx1 = W - x2
        const w = x2 - x1
        const h = y2 - y1
        const color = emoColor(f.emotion)
        ctx.globalAlpha = Math.max(0, Math.min(1, f.alpha))

        // khung mo + 4 goc ngam dam
        ctx.strokeStyle = color
        ctx.lineWidth = 1
        ctx.globalAlpha *= 0.35
        ctx.strokeRect(fx1, y1, w, h)
        ctx.globalAlpha = Math.max(0, Math.min(1, f.alpha))
        ctx.lineWidth = lw * 1.6
        ctx.lineCap = 'round'
        ctx.shadowColor = color
        ctx.shadowBlur = 14
        const c = Math.min(w, h) * 0.22
        ctx.beginPath()
        ctx.moveTo(fx1, y1 + c); ctx.lineTo(fx1, y1); ctx.lineTo(fx1 + c, y1)
        ctx.moveTo(fx1 + w - c, y1); ctx.lineTo(fx1 + w, y1); ctx.lineTo(fx1 + w, y1 + c)
        ctx.moveTo(fx1 + w, y1 + h - c); ctx.lineTo(fx1 + w, y1 + h); ctx.lineTo(fx1 + w - c, y1 + h)
        ctx.moveTo(fx1 + c, y1 + h); ctx.lineTo(fx1, y1 + h); ctx.lineTo(fx1, y1 + h - c)
        ctx.stroke()
        ctx.shadowBlur = 0

        // nhan: chip toi + cham mau
        const label = `${emoEmoji(f.emotion)} ${emoLabel(f.emotion)}  ${(f.score * 100).toFixed(0)}%`
        const padX = fontSize * 0.6
        const th = fontSize * 1.9
        const tw = ctx.measureText(label).width + padX * 2
        const ly = y1 - th - 8 < 0 ? y1 + h + 8 : y1 - th - 8
        ctx.fillStyle = 'rgba(6,7,11,0.82)'
        ctx.beginPath()
        if (ctx.roundRect) ctx.roundRect(fx1, ly, tw, th, th / 2)
        else ctx.rect(fx1, ly, tw, th)
        ctx.fill()
        ctx.strokeStyle = color + '88'
        ctx.lineWidth = 1
        ctx.stroke()
        ctx.fillStyle = '#fff'
        ctx.fillText(label, fx1 + padX, ly + th / 2 + 1)
        ctx.globalAlpha = 1
      }
    }

    start()
    return () => {
      closedByUs = true
      if (rafId) cancelAnimationFrame(rafId)
      if (reconnectTimer) clearTimeout(reconnectTimer)
      wsRef.current?.close()
      streamRef.current?.getTracks().forEach((t) => t.stop())
    }
  }, [token])

  const connected = status === 'connected'
  const scanning = connected && cameraOn && camState === 'ready' && faceCount === 0

  const chip = 'flex items-center gap-1.5 rounded-full bg-black/55 px-2.5 py-1 text-xs font-medium text-slate-100 ring-1 ring-white/10 backdrop-blur-md'

  return (
    <div className="panel rounded-card p-2.5">
      <div className="relative overflow-hidden rounded-[14px] bg-surface-2" style={{ aspectRatio: '16 / 10' }}>
        <video ref={videoRef} playsInline muted className="h-full w-full object-cover" style={{ transform: 'scaleX(-1)' }} />
        <canvas ref={overlayRef} className="pointer-events-none absolute inset-0 h-full w-full object-cover" />

        {/* Khung ngam 4 goc cua san khau */}
        <div className="pointer-events-none absolute inset-4">
          {['left-0 top-0 border-l-2 border-t-2 rounded-tl-xl', 'right-0 top-0 border-r-2 border-t-2 rounded-tr-xl',
            'left-0 bottom-0 border-l-2 border-b-2 rounded-bl-xl', 'right-0 bottom-0 border-r-2 border-b-2 rounded-br-xl'].map((c) => (
            <span key={c} className={`absolute h-7 w-7 border-white/25 ${c}`} />
          ))}
        </div>

        {/* Tia quet khi chua thay mat */}
        <AnimatePresence>
          {scanning && (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="pointer-events-none absolute inset-0 overflow-hidden"
            >
              <div className="scanline absolute inset-x-0 h-full" />
              <div className="absolute inset-x-0 bottom-16 text-center text-xs font-medium tracking-wide text-slate-300/80">
                Đang tìm khuôn mặt…
              </div>
            </motion.div>
          )}
        </AnimatePresence>

        {/* HUD tren */}
        <div className="absolute left-3 right-3 top-3 flex flex-wrap items-center gap-2">
          <span className={`${chip} font-bold tracking-wide`}>
            <span className={`h-2 w-2 rounded-full bg-red-500 ${connected && cameraOn ? 'live-dot' : 'opacity-40'}`} />
            LIVE
          </span>
          <span className={chip}><Users className="h-3.5 w-3.5 text-slate-400" />{faceCount}</span>
          <span className={`${chip} font-mono`}><Timer className="h-3.5 w-3.5 text-slate-400" />{metrics.latency ? `${Math.round(metrics.latency)} ms` : '— ms'}</span>
          <span className={`${chip} font-mono`}><Gauge className="h-3.5 w-3.5 text-slate-400" />{metrics.fps ? `${metrics.fps.toFixed(1)} fps` : '— fps'}</span>
        </div>

        {/* Trang thai camera */}
        <AnimatePresence>
          {(camState !== 'ready' || !cameraOn) && (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              className="absolute inset-0 grid place-items-center bg-bg/80 backdrop-blur-sm"
            >
              <div className="flex max-w-xs flex-col items-center gap-3 px-6 text-center text-slate-300">
                {camState === 'starting' && <><Loader2 className="h-7 w-7 animate-spin text-accent-400" /><span className="text-sm">Đang mở camera…</span></>}
                {camState === 'error' && <><CameraOff className="h-7 w-7 text-red-400" /><span className="text-sm">{error}</span></>}
                {camState === 'ready' && !cameraOn && <><CameraOff className="h-7 w-7 text-slate-500" /><span className="text-sm">Camera đang tạm tắt</span></>}
              </div>
            </motion.div>
          )}
        </AnimatePresence>

        {/* Thanh dieu khien duoi */}
        <div className="absolute inset-x-3 bottom-3 flex items-center justify-between gap-2">
          <span className={`${chip} ${connected ? 'text-emerald-300' : 'text-amber-300'}`}>
            {connected ? <Wifi className="h-3.5 w-3.5" /> : <WifiOff className="h-3.5 w-3.5" />}
            {connected ? 'Đã kết nối' : status === 'connecting' ? 'Đang kết nối…' : 'Mất kết nối'}
          </span>
          {camState === 'ready' && (
            <button
              onClick={toggleCamera}
              className="flex items-center gap-2 rounded-full bg-white/[0.12] px-4 py-2 text-sm font-semibold text-white ring-1 ring-white/15 backdrop-blur-md transition hover:bg-white/20 active:scale-[0.97]"
            >
              {cameraOn ? <CameraOff className="h-4 w-4" /> : <Camera className="h-4 w-4" />}
              {cameraOn ? 'Tạm dừng' : 'Tiếp tục'}
            </button>
          )}
        </div>
      </div>

      <canvas ref={captureRef} className="hidden" />
      {error && camState === 'ready' && <p className="mt-3 text-center text-sm text-red-400">{error}</p>}
    </div>
  )
}
