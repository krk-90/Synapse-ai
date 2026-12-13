import { useState } from 'react'
import { Activity, ArrowRight, ArrowUpRight, Brain, Clock3, Compass, Github, Hash, Plus, Radar, Sparkles, X } from 'lucide-react'
import type { InvestigationSummary, MemoryContext, PlatformName } from '../types'

interface DashboardViewProps {
  memory: MemoryContext | null
  investigations: InvestigationSummary[]
  submitting: boolean
  discordConfigured: boolean
  onStart: (payload: { interests: string[]; objective: string; platforms: PlatformName[] }) => Promise<void>
  onSelectInvestigation: (id: string) => void
}

const SUGGESTED_INTERESTS = ['Agentic AI', 'AI Security', 'LangGraph', 'Open Source', 'Developer Tools']
const STATUS: Record<string, string> = { completed: 'done', partial: 'partial', running: 'running', pending: 'queued', failed: 'failed' }

export function DashboardView({ memory, investigations, submitting, discordConfigured, onStart, onSelectInvestigation }: DashboardViewProps) {
  const [interestInput, setInterestInput] = useState('')
  const [interests, setInterests] = useState<string[]>(['Agentic AI', 'AI Security'])
  const [objective, setObjective] = useState('Find people building agentic AI and security tools, promising open-source projects, and communities worth joining.')
  const [platforms, setPlatforms] = useState<PlatformName[]>(['github', 'devto', 'discord'])
  const [formError, setFormError] = useState<string | null>(null)

  const addInterest = (raw: string) => {
    const clean = raw.trim()
    if (!clean) return
    if (!interests.some((item) => item.toLowerCase() === clean.toLowerCase())) setInterests((prev) => [...prev, clean].slice(0, 15))
    setInterestInput('')
  }
  const togglePlatform = (platform: PlatformName) => setPlatforms((prev) => prev.includes(platform) ? prev.filter((item) => item !== platform) : [...prev, platform])

  const handleSubmit = async (event: React.FormEvent) => {
    event.preventDefault(); setFormError(null)
    if (!interests.length) { setFormError('Add at least one interest to begin.'); return }
    if (!platforms.length) { setFormError('Choose at least one discovery source.'); return }
    if (objective.trim().length < 3) { setFormError('Tell Synapse what you want to discover.'); return }
    try { await onStart({ interests, objective: objective.trim(), platforms }) }
    catch (err) { setFormError(err instanceof Error ? err.message : 'Could not start discovery') }
  }

  return (
    <div className="syn-dashboard" id="dashboard">
      <section className="syn-hero">
        <div className="syn-hero-copy">
          <div className="syn-eyebrow"><span className="syn-eyebrow-line" /> YOUR INTERESTS, IN ORBIT <span className="syn-eyebrow-line" /></div>
          <h1>Find your people.<br /><em>Discover what’s next.</em></h1>
          <p>One idea can connect you to an entire world. Synapse explores the places where people build, share and learn — then brings the most relevant connections to you.</p>
          <div className="syn-hero-actions"><a href="#discovery" className="syn-primary-link">Start discovering <ArrowRight size={16} /></a><span><span className="syn-dot" /> Three communities. One discovery layer.</span></div>
        </div>
        <div className="syn-hero-art" aria-label="Abstract connected interest network">
          <div className="syn-sun-glow" /><div className="syn-orbit orbit-one" /><div className="syn-orbit orbit-two" /><div className="syn-orbit orbit-three" />
          <svg className="syn-network" viewBox="0 0 420 390" aria-hidden="true">
            <defs>
              <filter id="syn-node-glow" x="-60%" y="-60%" width="220%" height="220%">
                <feGaussianBlur stdDeviation="5" result="blur" />
                <feMerge><feMergeNode in="blur" /><feMergeNode in="SourceGraphic" /></feMerge>
              </filter>
            </defs>
            <g className="syn-network-lines">
              <path d="M210 196 C170 148 138 106 112 82" />
              <path d="M210 196 C255 150 285 112 316 78" />
              <path d="M210 196 C276 210 330 218 366 232" />
              <path d="M210 196 C157 220 112 250 72 286" />
              <path d="M210 196 C206 265 210 310 226 344" />
            </g>
            <g className="syn-network-particles">
              <circle r="3" fill="#C9B8FF"><animateMotion dur="4.8s" repeatCount="indefinite" path="M210 196 C170 148 138 106 112 82" /></circle>
              <circle r="2.5" fill="#AFCBFF"><animateMotion dur="5.4s" repeatCount="indefinite" path="M210 196 C255 150 285 112 316 78" /></circle>
              <circle r="2.5" fill="#FFC6A5"><animateMotion dur="6.2s" repeatCount="indefinite" path="M210 196 C276 210 330 218 366 232" /></circle>
              <circle r="2.5" fill="#FFB8C8"><animateMotion dur="5.8s" repeatCount="indefinite" path="M210 196 C157 220 112 250 72 286" /></circle>
              <circle r="2.5" fill="#A8E6CF"><animateMotion dur="6.6s" repeatCount="indefinite" path="M210 196 C206 265 210 310 226 344" /></circle>
            </g>
            <circle className="syn-network-node node-lavender" cx="112" cy="82" r="13" />
            <circle className="syn-network-node node-blue" cx="316" cy="78" r="15" />
            <circle className="syn-network-node node-peach" cx="366" cy="232" r="12" />
            <circle className="syn-network-node node-pink" cx="72" cy="286" r="14" />
            <circle className="syn-network-node node-mint" cx="226" cy="344" r="11" />
          </svg>
          <div className="syn-core"><Sparkles size={29} /><span>YOUR<br />INTERESTS</span></div>
          <div className="syn-float-card float-github"><Github size={15} /><span>GitHub</span><b>Builders</b></div>
          <div className="syn-float-card float-dev"><Hash size={15} /><span>DEV.to</span><b>Ideas</b></div>
          <div className="syn-float-card float-discord"><Activity size={15} /><span>Discord</span><b>Communities</b></div>
          <div className="syn-art-caption">SIGNALS → PEOPLE → POSSIBILITIES</div>
        </div>
        <div className="syn-hero-bottom"><span>01 / DISCOVERY ENGINE</span><span>SCROLL TO EXPLORE ↓</span><span>BUILT AROUND YOU</span></div>
      </section>

      <section className="syn-intro-strip">
        <div><span className="syn-section-kicker">THE INTERNET IS BIG.</span><h2>Your next connection<br />shouldn’t be hard to find.</h2></div>
        <p>Tell us what you’re curious about. Our specialist agents search GitHub, DEV Community and your authorized Discord spaces in parallel — connecting people, projects, articles and communities with evidence behind every match.</p>
        <div className="syn-strip-mark"><Compass size={27} /><span>Curiosity<br />has a direction.</span></div>
      </section>

      <section className="syn-trending" aria-label="Popular interests">
        <div>
          <span className="syn-section-kicker">POPULAR RIGHT NOW</span>
          <h3>Explore a shared signal</h3>
        </div>
        <div className="syn-trending-tags">
          {['AI Agents', 'Open Source', 'Developer Experience', 'Local AI', 'Creative Coding'].map((topic) => (
            <button type="button" key={topic} onClick={() => addInterest(topic)}>{topic}<ArrowUpRight size={12} /></button>
          ))}
        </div>
      </section>

      <section className="syn-workspace" id="discovery">
        <div className="syn-section-heading"><div><span className="syn-section-kicker">02 / YOUR DISCOVERY BRIEF</span><h2>What are you looking for?</h2></div><span className="syn-private-note"><span className="syn-dot" /> PRIVATE WORKSPACE</span></div>
        {memory && (memory.prior_interests.length > 0 || memory.past_results_count > 0) && <div className="syn-memory"><Brain size={16} /><span><b>Memory is in the loop.</b> {memory.past_results_count} previous signals remembered{memory.prior_interests.length ? ' · ' + memory.prior_interests.slice(0, 4).join(' / ') : ''}</span></div>}
        <div className="syn-work-grid">
          <form className="syn-brief-card" onSubmit={handleSubmit}>
            <div className="syn-card-heading"><span className="syn-card-index">A</span><div><h3>Shape your search</h3><p>Start with the topics that matter to you.</p></div><Radar size={21} /></div>
            <label className="syn-field-label" htmlFor="syn-interests">INTERESTS & TECHNOLOGIES</label>
            <div className="syn-interest-composer">
              {interests.map((item) => <span className="syn-tag" key={item}>{item}<button type="button" onClick={() => setInterests((prev) => prev.filter((value) => value !== item))} aria-label={'Remove ' + item}><X size={12} /></button></span>)}
              <input id="syn-interests" value={interestInput} onChange={(e) => setInterestInput(e.target.value)} onKeyDown={(e) => { if (e.key === 'Enter') { e.preventDefault(); addInterest(interestInput) } }} placeholder={interests.length ? 'Add another interest' : 'e.g. RAG, Rust, AI safety'} />
              <button type="button" onClick={() => addInterest(interestInput)} aria-label="Add interest"><Plus size={17} /></button>
            </div>
            <div className="syn-quick-add"><span>TRY THESE</span>{SUGGESTED_INTERESTS.filter((item) => !interests.some((value) => value.toLowerCase() === item.toLowerCase())).map((item) => <button type="button" key={item} onClick={() => addInterest(item)}>+ {item}</button>)}</div>
            <div className="syn-field-block"><label className="syn-field-label" htmlFor="syn-objective">WHAT WOULD A GREAT FIND LOOK LIKE?</label><textarea id="syn-objective" rows={3} value={objective} onChange={(e) => setObjective(e.target.value)} placeholder="Mentors, collaborators, open-source projects, technical writing..." /></div>
            <div className="syn-field-block"><span className="syn-field-label">WHERE SHOULD WE LOOK?</span><div className="syn-platforms">
              <button type="button" className={platforms.includes('github') ? 'selected' : ''} onClick={() => togglePlatform('github')}><Github size={16} /><span>GitHub</span>{platforms.includes('github') && <span>✓</span>}</button>
              <button type="button" className={platforms.includes('devto') ? 'selected' : ''} onClick={() => togglePlatform('devto')}><Hash size={16} /><span>DEV.to</span>{platforms.includes('devto') && <span>✓</span>}</button>
              <button type="button" className={platforms.includes('discord') ? 'selected' : ''} onClick={() => togglePlatform('discord')} title={discordConfigured ? 'Search your authorized Discord server' : 'Discord discovery is not configured'}><Activity size={16} /><span>Discord</span>{platforms.includes('discord') && <span>✓</span>}</button>
            </div><p className="syn-helper">{discordConfigured ? 'Discord search is limited to servers you have authorized.' : 'Discord is selectable, but searches require DISCORD_BOT_TOKEN and DISCORD_GUILD_ID in the backend environment.'}</p></div>
            {formError && <div className="syn-form-error">{formError}</div>}
            <button className="syn-submit" type="submit" disabled={submitting}><span>{submitting ? 'Agents are preparing your search…' : 'Launch discovery'}</span><span className="syn-submit-icon"><ArrowUpRight size={18} /></span></button>
            <p className="syn-form-footnote"><Sparkles size={12} /> A coordinated team of research agents will investigate your brief.</p>
          </form>
          <aside className="syn-history-card" id="investigation-history">
            <div className="syn-card-heading"><span className="syn-card-index">B</span><div><h3>Your recent journeys</h3><p>Pick up where curiosity left off.</p></div><Clock3 size={20} /></div>
            {investigations.length === 0 ? <div className="syn-empty-history"><div className="syn-empty-icon"><Compass size={24} /></div><h4>Your story starts here.</h4><p>Once you run a discovery, your past searches and the connections they uncovered will appear here.</p></div> : <div className="syn-history-list">{investigations.map((item) => <button className="syn-history-item" type="button" key={item.investigation_id} onClick={() => onSelectInvestigation(item.investigation_id)}><div className="syn-history-meta"><span className={'syn-status status-' + (STATUS[item.status] || 'queued')}><i />{STATUS[item.status] || item.status}</span><span>{item.result_count} signals</span></div><h4>{item.objective}</h4><div className="syn-history-tags">{item.user_interests.slice(0, 3).map((tag) => <span key={tag}>{tag}</span>)}</div><span className="syn-history-open">OPEN INVESTIGATION <ArrowUpRight size={13} /></span></button>)}</div>}
            <div className="syn-history-foot"><span><Activity size={13} /> YOUR DISCOVERY HISTORY</span><span>{investigations.length} RUNS</span></div>
          </aside>
        </div>
      </section>
      <section className="syn-bottom-quote"><span>“</span><p>Great things happen when the right minds<br /><em>find each other.</em></p><small>SYNAPSE / THE CONNECTION LAYER</small></section>
    </div>
  )
}
