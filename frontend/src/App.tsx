import { useCallback, useEffect, useState } from 'react'
import type { Session } from '@supabase/supabase-js'
import { LogOut, Sparkles } from 'lucide-react'
import { AuthGate } from './components/AuthGate'
import { DashboardView } from './components/DashboardView'
import { InvestigationView } from './components/InvestigationView'
import { api } from './lib/api'
import { supabase } from './lib/supabase'
import type {
  HealthStatus,
  InvestigationResponse,
  InvestigationSummary,
  MemoryContext,
  PlatformName,
} from './types'

export default function App() {
  const [session, setSession] = useState<Session | null>(null)
  const [authReady, setAuthReady] = useState(false)
  const [health, setHealth] = useState<HealthStatus | null>(null)
  const [memory, setMemory] = useState<MemoryContext | null>(null)
  const [investigations, setInvestigations] = useState<InvestigationSummary[]>([])
  const [activeInvestigation, setActiveInvestigation] = useState<InvestigationResponse | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [errorBanner, setErrorBanner] = useState<string | null>(null)

  useEffect(() => {
    supabase.auth.getSession().then(({ data }) => {
      setSession(data.session)
      setAuthReady(true)
    })
    const {
      data: { subscription },
    } = supabase.auth.onAuthStateChange((_event, nextSession) => {
      setSession(nextSession)
      if (!nextSession) {
        setActiveInvestigation(null)
        setInvestigations([])
        setMemory(null)
      }
    })
    return () => subscription.unsubscribe()
  }, [])

  const loadDashboardData = useCallback(async (token: string) => {
    try {
      const [h, m, list] = await Promise.all([
        api.health().catch(() => null),
        api.getMemory(token),
        api.listInvestigations(token),
      ])
      if (h) setHealth(h)
      setMemory(m)
      setInvestigations(list)
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : 'Failed to load dashboard data')
    }
  }, [])

  useEffect(() => {
    if (session?.access_token) {
      loadDashboardData(session.access_token)
    }
  }, [session?.access_token, loadDashboardData])

  // Poll active investigation while running/pending
  useEffect(() => {
    if (!session?.access_token || !activeInvestigation) return
    if (activeInvestigation.status !== 'running' && activeInvestigation.status !== 'pending') {
      return
    }
    const timer = window.setInterval(async () => {
      try {
        const updated = await api.getInvestigation(
          session.access_token,
          activeInvestigation.investigation_id,
        )
        setActiveInvestigation(updated)
        if (updated.status !== 'running' && updated.status !== 'pending') {
          loadDashboardData(session.access_token)
        }
      } catch {
        // keep polling silently on transient errors
      }
    }, 1200)
    return () => window.clearInterval(timer)
  }, [session?.access_token, activeInvestigation, loadDashboardData])

  const handleStartInvestigation = async (payload: {
    interests: string[]
    objective: string
    platforms: PlatformName[]
  }) => {
    if (!session?.access_token) return
    setSubmitting(true)
    setErrorBanner(null)
    try {
      const started = await api.startInvestigation(session.access_token, payload)
      setActiveInvestigation(started)
    } finally {
      setSubmitting(false)
    }
  }

  const handleSelectInvestigation = async (id: string) => {
    if (!session?.access_token) return
    setErrorBanner(null)
    try {
      const detail = await api.getInvestigation(session.access_token, id)
      setActiveInvestigation(detail)
    } catch (err) {
      setErrorBanner(err instanceof Error ? err.message : 'Could not load investigation')
    }
  }

  if (!authReady) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-950 text-slate-400 text-sm">
        Loading Synapse AI...
      </div>
    )
  }

  if (!session) {
    return <AuthGate />
  }

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header className="border-b border-slate-800 bg-slate-900/70 backdrop-blur">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          <button
            type="button"
            onClick={() => setActiveInvestigation(null)}
            className="flex items-center gap-2.5 text-left cursor-pointer"
          >
            <div className="h-9 w-9 rounded-xl bg-indigo-500/20 border border-indigo-400/30 flex items-center justify-center text-indigo-300">
              <Sparkles className="h-4 w-4" />
            </div>
            <div>
              <span className="font-semibold text-white">Synapse AI</span>
              <span className="hidden sm:inline text-xs text-slate-400 ml-2">
                Multi-Agent Discovery
              </span>
            </div>
          </button>

          <div className="flex items-center gap-4 text-xs">
            {health && (
              <span className="hidden md:inline-flex items-center gap-1.5 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-1 text-emerald-300">
                <span className="h-1.5 w-1.5 rounded-full bg-emerald-400" />
                API Online · {health.llm}
              </span>
            )}
            <span className="text-slate-400 hidden sm:inline">{session.user.email}</span>
            <button
              type="button"
              onClick={() => supabase.auth.signOut()}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800 hover:bg-slate-700 px-3 py-1.5 text-slate-200 cursor-pointer"
            >
              <LogOut className="h-3.5 w-3.5" />
              Sign out
            </button>
          </div>
        </div>
      </header>

      <main className="max-w-6xl mx-auto px-4 sm:px-6 py-8">
        {errorBanner && (
          <div className="mb-6 rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-200">
            {errorBanner}
          </div>
        )}

        {activeInvestigation ? (
          <InvestigationView
            investigation={activeInvestigation}
            onBack={() => {
              setActiveInvestigation(null)
              loadDashboardData(session.access_token)
            }}
          />
        ) : (
          <DashboardView
            memory={memory}
            investigations={investigations}
            submitting={submitting}
            onStart={handleStartInvestigation}
            onSelectInvestigation={handleSelectInvestigation}
          />
        )}
      </main>
    </div>
  )
}
