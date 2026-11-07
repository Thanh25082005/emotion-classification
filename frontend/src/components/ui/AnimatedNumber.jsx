import { useEffect, useRef } from 'react'
import { animate } from 'motion/react'

// So dem dong: chay muot tu gia tri cu sang gia tri moi (khong re-render moi frame).
export default function AnimatedNumber({ value = 0, decimals = 0, suffix = '', className = '' }) {
  const ref = useRef(null)
  const prev = useRef(0)

  useEffect(() => {
    const node = ref.current
    if (!node) return
    const controls = animate(prev.current, value, {
      duration: 0.8,
      ease: [0.16, 1, 0.3, 1],
      onUpdate: (v) => (node.textContent = v.toFixed(decimals) + suffix),
    })
    prev.current = value
    return () => controls.stop()
  }, [value, decimals, suffix])

  return <span ref={ref} className={`tabular-nums ${className}`}>{(0).toFixed(decimals) + suffix}</span>
}
