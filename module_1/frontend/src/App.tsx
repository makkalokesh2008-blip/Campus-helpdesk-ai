import { AuthScreen } from './components/AuthScreen'
import { AdminDashboard } from './components/AdminDashboard'
import { ErrorBoundary } from './components/ErrorBoundary'
import { StudentPortal } from './components/StudentPortal'
import { WardenDashboard } from './components/WardenDashboard'
import { useAuth } from './context/AuthContext'

export function App() {
  const { session } = useAuth()

  if (!session) {
    return (
      <ErrorBoundary sectionName="Sign In">
        <AuthScreen />
      </ErrorBoundary>
    )
  }

  switch (session.user.role) {
    case 'admin':
      return (
        <ErrorBoundary sectionName="Admin Workspace">
          <AdminDashboard />
        </ErrorBoundary>
      )
    case 'warden':
      return (
        <ErrorBoundary sectionName="Warden Workspace">
          <WardenDashboard />
        </ErrorBoundary>
      )
    case 'student':
    default:
      return (
        <ErrorBoundary sectionName="Student Portal">
          <StudentPortal />
        </ErrorBoundary>
      )
  }
}

export default App
