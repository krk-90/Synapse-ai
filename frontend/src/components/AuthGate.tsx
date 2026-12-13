import { useState } from 'react'
import { ArrowUpRight, Eye, EyeOff, LockKeyhole, Sparkles } from 'lucide-react'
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

  const [showPassword, setShowPassword] = useState(false)
  return (
    <main className="syn-auth-page">
      <section className="syn-auth-visual" aria-label="Synapse introduction">
        <div className="syn-auth-brand"><span className="syn-mark"><Sparkles size={17} /></span><span><strong>synapse</strong><small>INTELLIGENCE, CONNECTED</small></span></div>
        <div className="syn-auth-grid" />
        <div className="syn-auth-orb"><span>YOU</span></div>
        <div className="syn-auth-message">
          <span className="syn-section-kicker">A WORLD OF SHARED CURIOSITY</span>
          <h1>Ideas travel.<br /><em>People connect.</em></h1>
          <p>Discover builders, thinkers and communities moving the things you care about forward.</p>
        </div>
        <div className="syn-auth-bottom"><span>GITHUB</span><i /><span>DEV COMMUNITY</span><i /><span>DISCORD</span></div>
      </section>
      <section className="syn-auth-panel">
        <div className="syn-auth-form-wrap">
          <div className="syn-auth-mobile-brand"><span className="syn-mark"><Sparkles size={17} /></span><strong>synapse</strong></div>
          <span className="syn-section-kicker">{mode === 'signin' ? 'WELCOME BACK' : 'START YOUR JOURNEY'}</span>
          <h2>{mode === 'signin' ? 'Sign in.' : 'Find your people.'}</h2>
          <p className="syn-auth-subtitle">{mode === 'signin' ? 'Continue exploring your world of interests.' : 'Create an account and start your next discovery.'}</p>
          <form className="syn-auth-form" onSubmit={handleSubmit}>
            <label htmlFor="syn-email">EMAIL ADDRESS</label>
            <input id="syn-email" type="email" required autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@example.com" />
            <label htmlFor="syn-password">PASSWORD</label>
            <div className="syn-password-field">
              <input id="syn-password" type={showPassword ? 'text' : 'password'} required minLength={6} autoComplete={mode === 'signin' ? 'current-password' : 'new-password'} value={password} onChange={(e) => setPassword(e.target.value)} placeholder="At least 6 characters" />
              <button type="button" onClick={() => setShowPassword((value) => !value)} aria-label={showPassword ? 'Hide password' : 'Show password'}>{showPassword ? <EyeOff size={16} /> : <Eye size={16} />}</button>
            </div>
            {error && <div className="syn-form-error">{error}</div>}
            {message && <div className="syn-form-success">{message}</div>}
            <button className="syn-submit" type="submit" disabled={loading}><span>{loading ? 'One moment…' : mode === 'signin' ? 'Sign in to Synapse' : 'Create your account'}</span><span className="syn-submit-icon"><ArrowUpRight size={18} /></span></button>
          </form>
          <div className="syn-auth-switch">{mode === 'signin' ? 'New to Synapse?' : 'Already have an account?'} <button type="button" onClick={() => { setMode(mode === 'signin' ? 'signup' : 'signin'); setError(null); setMessage(null) }}>{mode === 'signin' ? 'Create an account' : 'Sign in'}</button></div>
          <div className="syn-auth-security"><LockKeyhole size={13} /> Secured by Supabase authentication.</div>
        </div>
      </section>
    </main>
  )
}
