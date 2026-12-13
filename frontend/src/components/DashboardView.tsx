import { useState } from 'react'
import { Brain, Clock, Plus, Rocket, X } from 'lucide-react'
import type { InvestigationSummary, MemoryContext, PlatformName } from '../types'

interface DashboardViewProps {
  memory: MemoryContext | null
  investigations: InvestigationSummary[]
  submitting: boolean
  onStart: (payload: {
    interests: string[]
    objective: string
    platforms: PlatformName[]
  }) => Promise<void>
  onSelectInvestigation: (id: string) => void
}

const SUGGESTED_INTERESTS = ['Agentic AI', 'AI Security', 'LangGraph', 'FastAPI', 'Open Source']

const STATUS_STYLES: Record<string, string> = {
  completed: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
  partial: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
  running: 'bg-indigo-500/15 text-indigo-300 border-indigo-500/30',
  pending: 'bg-slate-700 text-slate-300 border-slate-600',
  failed: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
}

export function DashboardView({
  memory,
  investigations,
  submitting,
  onStart,
  onSelectInvestigation,
}: DashboardViewProps) {
  const [interestInput, setInterestInput] = useState('')
  const [interests, setInterests] = useState<string[]>(['Agentic AI', 'AI Security'])
  const [objective, setObjective] = useState(
    'Discover active builders, open-source projects, technical authors, and communities to collaborate with.',
  )
  const [platforms, setPlatforms] = useState<PlatformName[]>(['github', 'devto', 'discord'])
  const [formError, setFormError] = useState<string | null>(null)

  const addInterest = (raw: string) => {
    const clean = raw.trim()
    if (!clean) return
    if (interests.some((i) => i.toLowerCase() === clean.toLowerCase())) {
      setInterestInput('')
      return
    }
    setInterests((prev) => [...prev, clean].slice(0, 15))
    setInterestInput('')
  }

  const removeInterest = (target: string) => {
    setInterests((prev) => prev.filter((item) => item !== target))
  }

  const togglePlatform = (p: PlatformName) => {
    setPlatforms((prev) =>
      prev.includes(p) ? prev.filter((item) => item !== p) : [...prev, p],
    )
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setFormError(null)
    if (interests.length === 0) {
      setFormError('Add at least one interest before starting.')
      return
    }
    if (platforms.length === 0) {
      setFormError('Select at least one platform to investigate.')
      return
    }
    if (objective.trim().length < 3) {
      setFormError('Please enter a discovery objective.')
      return
    }
    try {
      await onStart({ interests, objective: objective.trim(), platforms })
    } catch (err) {
      setFormError(err instanceof Error ? err.message : 'Failed to start investigation')
    }
  }

  return (
    <div className="space-y-8">
      {/* Welcome Banner */}
      <section className="rounded-2xl border border-slate-800 bg-gradient-to-br from-slate-900 via-slate-900 to-indigo-950/50 p-6 sm:p-8">
        <h2 className="text-2xl font-semibold text-white">
          Discover people, projects, and communities aligned with your work
        </h2>
        <p className="mt-2 text-sm text-slate-300 max-w-3xl">
          Share your technical interests and what you hope to find. Synapse coordinates specialized A2A research agents across GitHub, DEV.to, and authorized Discord servers, returning evidence-backed recommendations.
        </p>

        {memory && (memory.prior_interests.length > 0 || memory.past_results_count > 0) && (
          <div className="mt-4 flex flex-wrap items-center gap-2 rounded-xl border border-indigo-500/20 bg-indigo-500/10 px-4 py-2.5 text-xs text-indigo-200">
            <Brain className="h-4 w-4 shrink-0 text-indigo-300" />
            <span className="font-medium">Memory loaded:</span>
            <span>
              {memory.past_results_count} past signal(s) remembered
              {memory.prior_interests.length > 0
                ? ` · Prior interests: ${memory.prior_interests.slice(0, 4).join(', ')}`
                : ''}
            </span>
          </div>
        )}
      </section>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* New Investigation Form */}
        <form
          onSubmit={handleSubmit}
          className="lg:col-span-2 rounded-2xl border border-slate-800 bg-slate-900/70 p-6 space-y-5"
        >
          <h3 className="text-lg font-semibold text-white">New Discovery Investigation</h3>

          {/* Interests */}
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-2">
              Interests & Technologies
            </label>
            <div className="flex gap-2">
              <input
                type="text"
                value={interestInput}
                onChange={(e) => setInterestInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') {
                    e.preventDefault()
                    addInterest(interestInput)
                  }
                }}
                placeholder="Type an interest (e.g., MCP, Rust, LLM Eval) and press Enter"
                className="flex-1 rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white placeholder-slate-500 focus:border-indigo-400 focus:outline-none"
              />
              <button
                type="button"
                onClick={() => addInterest(interestInput)}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-800 hover:bg-slate-700 px-3 py-2 text-sm text-slate-200 cursor-pointer"
              >
                <Plus className="h-4 w-4" />
                Add
              </button>
            </div>

            {interests.length > 0 && (
              <div className="mt-3 flex flex-wrap gap-2">
                {interests.map((item) => (
                  <span
                    key={item}
                    className="inline-flex items-center gap-1.5 rounded-full border border-indigo-400/30 bg-indigo-500/15 px-3 py-1 text-xs font-medium text-indigo-200"
                  >
                    {item}
                    <button
                      type="button"
                      onClick={() => removeInterest(item)}
                      className="text-indigo-300 hover:text-white cursor-pointer"
                      aria-label={`Remove ${item}`}
                    >
                      <X className="h-3.5 w-3.5" />
                    </button>
                  </span>
                ))}
              </div>
            )}

            <div className="mt-3 flex flex-wrap items-center gap-1.5 text-xs text-slate-400">
              <span>Quick add:</span>
              {SUGGESTED_INTERESTS.filter(
                (s) => !interests.some((i) => i.toLowerCase() === s.toLowerCase()),
              ).map((s) => (
                <button
                  key={s}
                  type="button"
                  onClick={() => addInterest(s)}
                  className="rounded-md border border-slate-800 bg-slate-950 px-2 py-0.5 text-slate-300 hover:border-slate-600 cursor-pointer"
                >
                  + {s}
                </button>
              ))}
            </div>
          </div>

          {/* Objective */}
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-2">
              Discovery Objective
            </label>
            <textarea
              rows={3}
              value={objective}
              onChange={(e) => setObjective(e.target.value)}
              placeholder="What are you looking for? (e.g., collaborators building multi-agent security tools, mentors, active OSS repos)"
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-white placeholder-slate-500 focus:border-indigo-400 focus:outline-none"
            />
          </div>

          {/* Platforms */}
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-2">
              Target Platforms
            </label>
            <div className="flex flex-wrap gap-3">
              {(
                [
                  { id: 'github', label: 'GitHub' },
                  { id: 'devto', label: 'DEV.to' },
                  { id: 'discord', label: 'Discord (Authorized Server)' },
                ] as const
              ).map((p) => {
                const active = platforms.includes(p.id)
                return (
                  <button
                    key={p.id}
                    type="button"
                    onClick={() => togglePlatform(p.id)}
                    className={`rounded-lg border px-3.5 py-2 text-xs font-medium transition cursor-pointer ${
                      active
                        ? 'border-indigo-400 bg-indigo-500/20 text-indigo-200'
                        : 'border-slate-700 bg-slate-950 text-slate-400 hover:text-slate-200'
                    }`}
                  >
                    {p.label}
                  </button>
                )
              })}
            </div>
          </div>

          {formError && (
            <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 px-3 py-2 text-xs text-rose-200">
              {formError}
            </div>
          )}

          <button
            type="submit"
            disabled={submitting}
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-500 hover:bg-indigo-400 disabled:opacity-50 px-5 py-2.5 text-sm font-medium text-white transition cursor-pointer"
          >
            <Rocket className="h-4 w-4" />
            {submitting ? 'Starting Investigation...' : 'Start Investigation'}
          </button>
        </form>

        {/* Recent Investigations */}
        <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-6 flex flex-col">
          <div className="flex items-center gap-2 mb-4">
            <Clock className="h-4 w-4 text-slate-400" />
            <h3 className="text-lg font-semibold text-white">Recent Investigations</h3>
          </div>

          {investigations.length === 0 ? (
            <p className="text-sm text-slate-400">
              No investigations yet. Launch your first discovery run on the left.
            </p>
          ) : (
            <div className="space-y-3 overflow-y-auto max-h-[420px] pr-1">
              {investigations.map((inv) => (
                <button
                  key={inv.investigation_id}
                  type="button"
                  onClick={() => onSelectInvestigation(inv.investigation_id)}
                  className="w-full text-left rounded-xl border border-slate-800 bg-slate-950/70 hover:border-slate-600 p-3.5 transition cursor-pointer"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span
                      className={`rounded-full border px-2 py-0.5 text-[11px] font-medium ${
                        STATUS_STYLES[inv.status] ?? STATUS_STYLES.pending
                      }`}
                    >
                      {inv.status}
                    </span>
                    <span className="text-xs text-slate-400">{inv.result_count} results</span>
                  </div>
                  <p className="mt-2 text-sm font-medium text-slate-200 line-clamp-2">
                    {inv.objective}
                  </p>
                  <div className="mt-2 flex flex-wrap gap-1">
                    {inv.user_interests.slice(0, 3).map((tag) => (
                      <span
                        key={tag}
                        className="rounded bg-slate-800 px-1.5 py-0.5 text-[11px] text-slate-300"
                      >
                        {tag}
                      </span>
                    ))}
                  </div>
                </button>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
