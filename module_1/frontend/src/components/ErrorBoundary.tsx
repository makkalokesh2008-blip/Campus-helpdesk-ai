import React from 'react'
import { AlertCircle, Home, RefreshCw } from 'lucide-react'

interface ErrorBoundaryProps {
  sectionName?: string
  onGoHome?: () => void
  children: React.ReactNode
}

interface ErrorBoundaryState {
  hasError: boolean
  message: string
}

export class ErrorBoundary extends React.Component<ErrorBoundaryProps, ErrorBoundaryState> {
  constructor(props: ErrorBoundaryProps) {
    super(props)
    this.state = { hasError: false, message: '' }
  }

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return {
      hasError: true,
      message: error?.message || 'Unexpected display error',
    }
  }

  componentDidCatch(error: Error, info: React.ErrorInfo): void {
    // Log cleanly to console for diagnostics without crashing the application
    console.error('[CampusHelpdesk ErrorBoundary]', this.props.sectionName || 'App', error, info.componentStack)
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="rounded-2xl border border-[#E6EAF0] bg-white card-shadow p-8 max-w-lg mx-auto my-8 text-center space-y-4">
          <div className="mx-auto h-12 w-12 rounded-2xl bg-amber-50 border border-amber-200 flex items-center justify-center text-amber-600">
            <AlertCircle className="h-6 w-6" />
          </div>
          <div className="space-y-1.5">
            <h2 className="text-lg font-bold text-[#0B1F3A]">
              This view hit an unexpected hiccup
            </h2>
            <p className="text-xs text-slate-600 leading-relaxed">
              {this.props.sectionName
                ? `${this.props.sectionName} could not finish loading right now.`
                : 'Something interrupted this screen.'}{' '}
              Try reloading the view or returning to your home dashboard.
            </p>
          </div>
          <div className="flex flex-wrap items-center justify-center gap-2.5 pt-1">
            <button
              type="button"
              onClick={() => this.setState({ hasError: false, message: '' })}
              className="inline-flex items-center gap-1.5 rounded-xl bg-[#0B1F3A] hover:bg-[#0F2A56] px-4 py-2 text-xs font-semibold text-white cursor-pointer"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              Reload View
            </button>
            {this.props.onGoHome && (
              <button
                type="button"
                onClick={() => {
                  this.setState({ hasError: false, message: '' })
                  this.props.onGoHome?.()
                }}
                className="inline-flex items-center gap-1.5 rounded-xl border border-[#E6EAF0] bg-[#F6F7FA] hover:bg-slate-200/70 px-4 py-2 text-xs font-semibold text-[#0B1F3A] cursor-pointer"
              >
                <Home className="h-3.5 w-3.5" />
                Go Home
              </button>
            )}
          </div>
        </div>
      )
    }

    return this.props.children
  }
}
