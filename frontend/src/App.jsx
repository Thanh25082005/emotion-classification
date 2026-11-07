import { useEffect } from 'react'
import { RouterProvider } from 'react-router-dom'
import { MotionConfig } from 'motion/react'
import { router } from './routes'
import { useAuthStore } from './stores/auth'

export default function App() {
  const token = useAuthStore((s) => s.token)
  const fetchMe = useAuthStore((s) => s.fetchMe)
  const logout = useAuthStore((s) => s.logout)

  // Neu da co token (vd sau khi reload), lay lai thong tin user; token het han -> dang xuat
  useEffect(() => {
    if (token) fetchMe().catch((e) => e?.response?.status === 401 && logout())
  }, [token, fetchMe, logout])

  // reducedMotion="user": ton trong cai dat giam chuyen dong cua he dieu hanh
  return (
    <MotionConfig reducedMotion="user" transition={{ type: 'spring', stiffness: 260, damping: 30 }}>
      <RouterProvider router={router} future={{ v7_startTransition: true }} />
    </MotionConfig>
  )
}
