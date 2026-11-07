import { createBrowserRouter, Navigate } from 'react-router-dom'
import AppShell from '../components/AppShell'
import Landing from '../pages/Landing'
import Live from '../pages/Live'
import Login from '../pages/Login'
import History from '../pages/History'
import Analyze from '../pages/Analyze'
import { useAuthStore } from '../stores/auth'

// Chan route neu chua dang nhap -> chuyen ve /login.
function RequireAuth({ children }) {
  const token = useAuthStore((s) => s.token)
  if (!token) return <Navigate to="/login" replace />
  return children
}

export const router = createBrowserRouter([
  { path: '/', element: <Landing /> },
  { path: '/login', element: <Login /> },
  {
    // Shell dung chung (sidebar giu nguyen khi doi trang -> vet chon truot muot)
    element: <RequireAuth><AppShell /></RequireAuth>,
    children: [
      { path: '/live', element: <Live /> },
      { path: '/analyze', element: <Analyze /> },
      { path: '/history', element: <History /> },
    ],
  },
  { path: '*', element: <Navigate to="/" replace /> },
])
