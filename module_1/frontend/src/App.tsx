import { AuthScreen } from './components/AuthScreen'
import { AdminDashboard } from './components/AdminDashboard'
import { StudentPortal } from './components/StudentPortal'
import { WardenDashboard } from './components/WardenDashboard'
import { useAuth } from './context/AuthContext'

export function App() {
  const { session } = useAuth()

  if (!session) {
    return <AuthScreen />
  }

  switch (session.user.role) {
    case 'admin':
      return <AdminDashboard />
    case 'warden':
      return <WardenDashboard />
    case 'student':
    default:
      return <StudentPortal />
  }
}

export default App
