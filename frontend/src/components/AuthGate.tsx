import { useState } from 'react'
import { ArrowUpRight, LockKeyhole, Sparkles } from 'lucide-react'
import { supabase } from '../lib/supabase'

export function AuthGate() {
  const [mode, setMode] = useState<'signin' | 'signup'>('signin')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [loading, setLoading] = useState(false)
  const [message, setMessage] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault(); setLoading(true); setError(null); setMessage(null)
    try {
      if (mode === 'signup') {
        const { data, error: signUpError } = await supabase.auth.signUp({ email: email.trim(), password })
        if (signUpError) throw signUpError
        if (!data.session) setMessage('Account created. Check your email to confirm your address, then sign in.')
      } else {
        const { error: signInError } = await supabase.auth.signInWithPassword({ email: email.trim(), password })
        if (signInError) throw signInError
      }
    } catch (err) { setError(err instanceof Error ? err.message : 'Authentication failed') }
    finally { setLoading(false) }
  }

  return <div className="syn-auth-page">
    <section className="syn-auth-visual"><div className="syn-auth-orb" /><div className="syn-auth-grid" /><div className="syn-auth-brand"><span className="syn-mark"><Sparkles size={17} /></span><span><strong>synapse</strong><small>INTELLIGENCE, CONNECTED</small></span></div><div className="syn-auth-message"><span className="syn-section-kicker">A WORLD OF SHARED CURIOSITY</span><h1>Ideas travel.<br /><em>People connect.</em></h1><p>Meet the builders, thinkers and communities moving the things you care about forward.</p><div className="syn-auth-orbit-label"><span /> DISCOVER BEYOND YOUR FEED</div></div><div className="syn-auth-bottom">GITHUB <i /> DEV COMMUNITY <i /> DISCORD</div></section>
    <section className="syn-auth-panel"><div className="syn-auth-form-wrap"><div className="syn-auth-mobile-brand"><span className="syn-mark"><Sparkles size={17} /></span><strong>synapse</strong></div><span className="syn-section-kicker">YOUR NEXT CHAPTER STARTS HERE</span><h2>{mode === 'signin' ? 'Welcome back.' : 'Find your people.'}</h2><p className="syn-auth-subtitle">{mode === 'signin' ? 'Sign in to pick up where your curiosity left off.' : 'Create an account and start exploring your interests.'}</p>
      <form className="syn-auth-form" onSubmit={handleSubmit}><label htmlFor="syn-email">EMAIL ADDRESS</label><input id="syn-email" type="email" required autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@example.com" /><label htmlFor="syn-password">PASSWORD</label><input id="syn-password" type="password" required minLength={6} autoComplete={mode === 'signin' ? 'current-password' : 'new-password'} value={password} onChange={(e) => setPassword(e.target.value)} placeholder="At least 6 characters" />{error && <div className="syn-form-error">{error}</div>}{message && <div className="syn-form-success">{message}</div>}<button className="syn-submit" type="submit" disabled={loading}><span>{loading ? 'One moment…' : mode === 'signin' ? 'Sign in to Synapse' : 'Create your account'}</span><span className="syn-submit-icon"><ArrowUpRight size={18} /></span></button></form>
      <div className="syn-auth-switch">{mode === 'signin' ? 'New to Synapse?' : 'Already have an account?'} <button type="button" onClick={() => { setMode(mode === 'signin' ? 'signup' : 'signin'); setError(null); setMessage(null) }}>{mode === 'signin' ? 'Create an account' : 'Sign in'}</button></div><div className="syn-auth-security"><LockKeyhole size={13} /> Your account and discovery history are protected by Supabase Auth and row-level security.</div></div><div className="syn-auth-panel-foot">SYNAPSE AI <span>·</span> CONNECT WITH INTENTION</div></section>
  </div>
}
