import { useCallback, useEffect, useState } from 'react'
import type { Session } from '@supabase/supabase-js'
import { LogOut, Sparkles } from 'lucide-react'
import { AuthGate } from './components/AuthGate'
import { DashboardView } from './components/DashboardView'
import { InvestigationView } from './components/InvestigationView'
import { api } from './lib/api'
import { supabase } from './lib/supabase'
import type { HealthStatus, InvestigationResponse, InvestigationSummary, MemoryContext, PlatformName } from './types'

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
    supabase.auth.getSession().then(({ data }) => { setSession(data.session); setAuthReady(true) })
    const { data: { subscription } } = supabase.auth.onAuthStateChange((_event, nextSession) => {
      setSession(nextSession)
      if (!nextSession) { setActiveInvestigation(null); setInvestigations([]); setMemory(null) }
    })
    return () => subscription.unsubscribe()
  }, [])

  const loadDashboardData = useCallback(async (token: string) => {
    try {
      const [h, m, list] = await Promise.all([api.health().catch(() => null), api.getMemory(token), api.listInvestigations(token)])
      if (h) setHealth(h)
      setMemory(m)
      setInvestigations(list)
    } catch (err) { setErrorBanner(err instanceof Error ? err.message : 'Failed to load dashboard data') }
  }, [])

  useEffect(() => { if (session?.access_token) loadDashboardData(session.access_token) }, [session?.access_token, loadDashboardData])

  useEffect(() => {
    if (!session?.access_token || !activeInvestigation || !['running', 'pending'].includes(activeInvestigation.status)) return
    const timer = window.setInterval(async () => {
      try {
        const updated = await api.getInvestigation(session.access_token, activeInvestigation.investigation_id)
        setActiveInvestigation(updated)
        if (!['running', 'pending'].includes(updated.status)) loadDashboardData(session.access_token)
      } catch { /* retry on the next poll */ }
    }, 1200)
    return () => window.clearInterval(timer)
  }, [session?.access_token, activeInvestigation, loadDashboardData])

  const handleStartInvestigation = async (payload: { interests: string[]; objective: string; platforms: PlatformName[] }) => {
    if (!session?.access_token) return
    setSubmitting(true); setErrorBanner(null)
    try { setActiveInvestigation(await api.startInvestigation(session.access_token, payload)) }
    finally { setSubmitting(false) }
  }

  const handleSelectInvestigation = async (id: string) => {
    if (!session?.access_token) return
    setErrorBanner(null)
    try { setActiveInvestigation(await api.getInvestigation(session.access_token, id)) }
    catch (err) { setErrorBanner(err instanceof Error ? err.message : 'Could not load investigation') }
  }

  if (!authReady) return <div className="syn-loading"><span className="syn-mark"><Sparkles size={17} /></span>Waking up Synapse</div>
  if (!session) return <AuthGate />

  return (
    <div className="syn-app">
      <header className="syn-topbar">
        <button className="syn-brand" onClick={() => setActiveInvestigation(null)} type="button">
          <span className="syn-mark"><Sparkles size={17} /></span>
          <span><strong>synapse</strong><small>INTELLIGENCE, CONNECTED</small></span>
        </button>
        <div className="syn-nav-center"><span className="syn-live"><i /> SYSTEM OPERATIONAL</span><span className="syn-nav-divider" /> DISCOVERY WORKSPACE</div>
        <div className="syn-user">
          {health && <span className="syn-api-state">API · {health.llm}</span>}
          <span className="syn-email">{session.user.email}</span>
          <button className="syn-icon-button" type="button" title="Sign out" onClick={() => supabase.auth.signOut()}><LogOut size={16} /></button>
        </div>
      </header>
      <main className="syn-main">
        {errorBanner && <div className="syn-error">{errorBanner}<button onClick={() => setErrorBanner(null)} type="button">Dismiss</button></div>}
        {activeInvestigation ? (
          <div className="syn-investigation"><InvestigationView investigation={activeInvestigation} onBack={() => { setActiveInvestigation(null); loadDashboardData(session.access_token) }} /></div>
        ) : (
          <DashboardView memory={memory} investigations={investigations} submitting={submitting} onStart={handleStartInvestigation} onSelectInvestigation={handleSelectInvestigation} />
        )}
      </main>
      <footer className="syn-footer"><span>✳ SYNAPSE AI · PRIVATE DISCOVERY WORKSPACE</span><span>Find your people. Follow your curiosity.</span></footer>
    </div>
  )
}
