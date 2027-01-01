import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { MotionConfig } from 'framer-motion'
import './index.css'
import App from './App.tsx'
import { ErrorBoundary } from './components/ErrorBoundary.tsx'
import { AuthProvider } from './context/AuthContext.tsx'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <MotionConfig reducedMotion="user">
      <ErrorBoundary sectionName="KL University Campus Helpdesk">
        <AuthProvider>
          <App />
        </AuthProvider>
      </ErrorBoundary>
    </MotionConfig>
  </StrictMode>,
)
