import { ScanFace } from 'lucide-react'

export default function Logo({ size = 'md' }) {
  const box = size === 'lg' ? 'h-10 w-10' : 'h-8 w-8'
  return (
    <span className="flex items-center gap-2.5">
      <span
        className={`relative grid ${box} place-items-center rounded-xl bg-gradient-to-br from-accent-500 to-sky-glow text-white shadow-[0_6px_20px_-6px_rgba(108,114,255,0.8)]`}
      >
        <ScanFace className="h-[55%] w-[55%]" />
      </span>
      <span className={`${size === 'lg' ? 'text-xl' : 'text-lg'} font-bold tracking-tight text-white`}>
        Emora<span className="text-accent-400">.</span>
      </span>
    </span>
  )
}
