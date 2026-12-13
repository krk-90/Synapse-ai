import { useCallback, useEffect, useState } from 'react'
import type { Session } from '@supabase/supabase-js'
import { Compass, History, LayoutDashboard, LogOut, Moon, Sparkles, Sun, UserRound } from 'lucide-react'
import { AuthGate } from './components/AuthGate'
import { DashboardView } from './components/DashboardView'
import { InvestigationView } from './components/InvestigationView'
import { api } from './lib/api'
import { supabase } from './lib/supabase'
import type { HealthStatus, InvestigationResponse, InvestigationSummary, MemoryContext, PlatformName } from './types'

export default function App() {
  const [theme, setTheme] = useState<'dark' | 'light'>(() =>
    window.localStorage.getItem('synapse-theme-v2') === 'dark' ? 'dark' : 'light',
  )
  const [session, setSession] = useState<Session | null>(null)
  const [authReady, setAuthReady] = useState(false)
  const [health, setHealth] = useState<HealthStatus | null>(null)
  const [memory, setMemory] = useState<MemoryContext | null>(null)
  const [investigations, setInvestigations] = useState<InvestigationSummary[]>([])
  const [activeInvestigation, setActiveInvestigation] = useState<InvestigationResponse | null>(null)
  const [activeNavigation, setActiveNavigation] = useState<'dashboard' | 'investigate' | 'history'>('dashboard')
  const [pendingNavigationTarget, setPendingNavigationTarget] = useState<string | null>(null)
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
    if (activeInvestigation || !pendingNavigationTarget) return
    const frame = window.requestAnimationFrame(() => {
      document.getElementById(pendingNavigationTarget)?.scrollIntoView({ behavior: 'smooth', block: 'start' })
      setPendingNavigationTarget(null)
    })
    return () => window.cancelAnimationFrame(frame)
  }, [activeInvestigation, pendingNavigationTarget])

  useEffect(() => {
    window.localStorage.setItem('synapse-theme-v2', theme)
  }, [theme])

  const toggleTheme = () => setTheme((current) => current === 'dark' ? 'light' : 'dark')
  const signOut = () => { void supabase.auth.signOut() }
  const navigateTo = (section: 'dashboard' | 'investigate' | 'history') => {
    setActiveNavigation(section)
    setActiveInvestigation(null)
    setPendingNavigationTarget(section === 'dashboard' ? 'dashboard' : section === 'investigate' ? 'discovery' : 'investigation-history')
  }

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
    <div className="syn-app" data-theme={theme}>
      <aside className="syn-sidebar">
        <button className="syn-brand" onClick={() => setActiveInvestigation(null)} type="button">
          <span className="syn-mark"><Sparkles size={17} /></span>
          <span><strong>synapse</strong><small>INTELLIGENCE</small></span>
        </button>
        <nav className="syn-nav" aria-label="Primary navigation">
          <button className={activeNavigation === 'dashboard' ? 'active' : ''} type="button" title="Dashboard" aria-label="Dashboard" onClick={() => navigateTo('dashboard')}><LayoutDashboard size={17} /><span>Dashboard</span></button>
          <button className={activeNavigation === 'investigate' ? 'active' : ''} type="button" title="Investigate" aria-label="Investigate" onClick={() => navigateTo('investigate')}><Compass size={17} /><span>Investigate</span></button>
          <button className={activeNavigation === 'history' ? 'active' : ''} type="button" title="History" aria-label="History" onClick={() => navigateTo('history')}><History size={17} /><span>History</span>{investigations.length > 0 && <b>{investigations.length}</b>}</button>
        </nav>
        <div className="syn-sidebar-bottom">
          <div className="syn-health"><i /><span>{health ? 'Systems operational' : 'Checking systems'}</span></div>
          <div className="syn-profile">
            <span className="syn-avatar"><UserRound size={15} /></span><span className="syn-profile-copy"><b>Workspace</b><small>{session.user.email}</small></span>
          </div>
          <button className="syn-sidebar-action" type="button" onClick={toggleTheme} title={`Switch to ${theme === 'dark' ? 'light' : 'dark'} mode`} aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} mode`}>
            {theme === 'dark' ? <Sun size={16} /> : <Moon size={16} />}<span>{theme === 'dark' ? 'Light mode' : 'Dark mode'}</span>
          </button>
          <button className="syn-sidebar-action syn-signout" type="button" onClick={signOut} title="Sign out" aria-label="Sign out">
            <LogOut size={16} /><span>Sign out</span>
          </button>
        </div>
      </aside>
      <main className="syn-main-shell">
        <header className="syn-mobile-header"><button className="syn-brand" onClick={() => setActiveInvestigation(null)} type="button"><span className="syn-mark"><Sparkles size={15} /></span><strong>synapse</strong></button><div className="syn-mobile-actions"><button className="syn-icon-button" type="button" title={`Switch to ${theme === 'dark' ? 'light' : 'dark'} mode`} aria-label={`Switch to ${theme === 'dark' ? 'light' : 'dark'} mode`} onClick={toggleTheme}>{theme === 'dark' ? <Sun size={15} /> : <Moon size={15} />}</button><button className="syn-icon-button" type="button" title="Sign out" aria-label="Sign out" onClick={signOut}><LogOut size={15} /></button></div></header>
        <nav className="syn-mobile-nav" aria-label="Mobile navigation">
          <button className={activeNavigation === 'dashboard' ? 'active' : ''} type="button" onClick={() => navigateTo('dashboard')}><LayoutDashboard size={15} /><span>Dashboard</span></button>
          <button className={activeNavigation === 'investigate' ? 'active' : ''} type="button" onClick={() => navigateTo('investigate')}><Compass size={15} /><span>Investigate</span></button>
          <button className={activeNavigation === 'history' ? 'active' : ''} type="button" onClick={() => navigateTo('history')}><History size={15} /><span>History</span>{investigations.length > 0 && <b>{investigations.length}</b>}</button>
        </nav>
        {errorBanner && <div className="syn-error">{errorBanner}<button onClick={() => setErrorBanner(null)} type="button">Dismiss</button></div>}
        {activeInvestigation ? (
          <div className="syn-investigation"><InvestigationView investigation={activeInvestigation} onBack={() => { setActiveInvestigation(null); loadDashboardData(session.access_token) }} /></div>
        ) : (
          <DashboardView memory={memory} investigations={investigations} submitting={submitting} discordConfigured={health?.platforms.discord === 'configured'} onStart={handleStartInvestigation} onSelectInvestigation={handleSelectInvestigation} />
        )}
      </main>
      <footer className="syn-footer"><span>✳ SYNAPSE AI · PRIVATE DISCOVERY WORKSPACE</span><span>Find your people. Follow your curiosity.</span></footer>
    </div>
  )
}
