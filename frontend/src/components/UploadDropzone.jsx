import { useRef, useState } from 'react'
import { motion } from 'motion/react'
import { UploadCloud } from 'lucide-react'

// Vung chon / keo-tha file. Vien gradient chay khi dang keo file vao.
export default function UploadDropzone({ onFile, accept = 'image/*', title, hint, chips = [], compact = false }) {
  const inputRef = useRef(null)
  const [dragging, setDragging] = useState(false)

  function handleFiles(files) {
    if (files && files[0]) onFile(files[0])
  }

  return (
    <motion.button
      type="button"
      whileHover={{ y: -2 }}
      whileTap={{ scale: 0.995 }}
      onClick={() => inputRef.current?.click()}
      onDragOver={(e) => { e.preventDefault(); setDragging(true) }}
      onDragLeave={() => setDragging(false)}
      onDrop={(e) => { e.preventDefault(); setDragging(false); handleFiles(e.dataTransfer.files) }}
      className={`group relative flex w-full flex-col items-center justify-center gap-3 rounded-card border border-dashed text-center transition-colors
        ${compact ? 'p-6' : 'min-h-[300px] p-10'}
        ${dragging ? 'ring-gradient border-transparent bg-accent-500/[0.06]' : 'border-white/[0.12] bg-white/[0.02] hover:border-white/25 hover:bg-white/[0.035]'}`}
    >
      <input
        ref={inputRef}
        type="file"
        accept={accept}
        className="hidden"
        onChange={(e) => { handleFiles(e.target.files); e.target.value = '' }}
      />
      <motion.span
        animate={dragging ? { y: -6, scale: 1.08 } : { y: 0, scale: 1 }}
        className="grid h-14 w-14 place-items-center rounded-2xl bg-gradient-to-br from-accent-500/25 to-sky-glow/10 text-accent-300 ring-1 ring-white/10 transition-transform group-hover:-translate-y-0.5"
      >
        <UploadCloud className="h-6 w-6" />
      </motion.span>
      <span className="text-[15px] font-semibold text-white">{dragging ? 'Thả file vào đây' : title}</span>
      {hint && <span className="text-sm text-slate-400">{hint}</span>}
      {chips.length > 0 && (
        <span className="mt-1 flex flex-wrap justify-center gap-1.5">
          {chips.map((c) => (
            <span key={c} className="rounded-md bg-white/[0.05] px-2 py-0.5 font-mono text-[11px] text-slate-400 ring-1 ring-white/[0.06]">
              {c}
            </span>
          ))}
        </span>
      )}
    </motion.button>
  )
}
