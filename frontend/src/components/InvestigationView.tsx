import { useMemo, useState } from 'react'
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  GitBranch,
  Loader2,
  XCircle,
} from 'lucide-react'
import type { DiscoveredResult, InvestigationResponse } from '../types'
import { ResultCard } from './ResultCard'

interface InvestigationViewProps {
  investigation: InvestigationResponse
  onBack: () => void
}

const STATUS_BADGE: Record<string, string> = {
  completed: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
  partial: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
  running: 'bg-indigo-500/15 text-indigo-300 border-indigo-500/30',
  pending: 'bg-slate-700 text-slate-300 border-slate-600',
  submitted: 'bg-slate-700 text-slate-300 border-slate-600',
  working: 'bg-indigo-500/15 text-indigo-300 border-indigo-500/30',
  not_configured: 'bg-slate-800 text-slate-400 border-slate-700',
  failed: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
  timeout: 'bg-rose-500/15 text-rose-300 border-rose-500/30',
}

function StatusIcon({ status }: { status: string }) {
  if (status === 'completed') return <CheckCircle2 className="h-4 w-4 text-emerald-400" />
  if (status === 'failed' || status === 'timeout')
    return <XCircle className="h-4 w-4 text-rose-400" />
  if (status === 'partial' || status === 'not_configured')
    return <AlertTriangle className="h-4 w-4 text-amber-400" />
  return <Loader2 className="h-4 w-4 text-indigo-400 animate-spin" />
}

export function InvestigationView({ investigation, onBack }: InvestigationViewProps) {
  const [groupBy, setGroupBy] = useState<'entity_type' | 'platform'>('entity_type')
  const [typeFilter, setTypeFilter] = useState<string>('all')

  const isActive = investigation.status === 'running' || investigation.status === 'pending'

  const filteredResults = useMemo(() => {
    if (typeFilter === 'all') return investigation.results
    return investigation.results.filter(
      (r) => r.entity_type === typeFilter || r.platform === typeFilter,
    )
  }, [investigation.results, typeFilter])

  const groupedResults = useMemo(() => {
    const groups: Record<string, DiscoveredResult[]> = {}
    for (const item of filteredResults) {
      const key = groupBy === 'entity_type' ? item.entity_type : item.platform
      groups[key] = groups[key] || []
      groups[key].push(item)
    }
    return groups
  }, [filteredResults, groupBy])

  const groupLabels: Record<string, string> = {
    person: 'People',
    project: 'Projects',
    article: 'Articles',
    community: 'Communities',
    github: 'GitHub',
    devto: 'DEV.to',
    discord: 'Discord',
  }

  const completedAgents = investigation.agent_tasks.filter((t) =>
    ['completed', 'not_configured', 'failed', 'timeout'].includes(t.status),
  ).length
  const totalAgents = Math.max(investigation.agent_tasks.length, 1)
  const progressPct = isActive
    ? Math.max(15, Math.min(92, Math.round((completedAgents / totalAgents) * 100)))
    : 100

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <button
          type="button"
          onClick={onBack}
          className="inline-flex items-center gap-2 rounded-lg border border-slate-800 bg-slate-900 hover:bg-slate-800 px-3 py-1.5 text-xs font-medium text-slate-200 cursor-pointer"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to Dashboard
        </button>

        <span className="text-xs text-slate-500 font-mono">
          ID: {investigation.investigation_id}
        </span>
      </div>

      {/* Investigation Status & Progress */}
      <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-6 space-y-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="space-y-1">
            <div className="flex items-center gap-2.5">
              <StatusIcon status={investigation.status} />
              <span
                className={`rounded-full border px-2.5 py-0.5 text-xs font-medium ${
                  STATUS_BADGE[investigation.status] ?? STATUS_BADGE.pending
                }`}
              >
                {investigation.status}
              </span>
              {isActive && (
                <span className="text-xs text-indigo-300">
                  Orchestrating A2A agents concurrently...
                </span>
              )}
            </div>
            <h2 className="text-xl font-semibold text-white pt-1">{investigation.objective}</h2>
            {investigation.summary && (
              <p className="text-sm text-slate-300">{investigation.summary}</p>
            )}
          </div>

          <div className="w-48">
            <div className="flex justify-between text-xs text-slate-400 mb-1">
              <span>Progress</span>
              <span>{progressPct}%</span>
            </div>
            <div className="h-2 rounded-full bg-slate-800 overflow-hidden">
              <div
                className="h-full bg-indigo-500 transition-all duration-300"
                style={{ width: `${progressPct}%` }}
              />
            </div>
          </div>
        </div>

        {/* Platform Status & Individual A2A Agent Tasks */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-2">
          <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-4">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-3">
              Platform Status
            </h3>
            <div className="flex flex-wrap gap-2">
              {Object.entries(investigation.platform_status).map(([platform, status]) => (
                <div
                  key={platform}
                  className="inline-flex items-center gap-2 rounded-lg border border-slate-800 bg-slate-900 px-3 py-1.5 text-xs"
                >
                  <StatusIcon status={status} />
                  <span className="font-medium text-slate-200 uppercase">{platform}</span>
                  <span className="text-slate-400">{status}</span>
                </div>
              ))}
            </div>
          </div>

          <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-4">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-3">
              A2A Agent Tasks
            </h3>
            <div className="space-y-2">
              {investigation.agent_tasks.map((task) => (
                <div
                  key={task.agent_name}
                  className="flex items-center justify-between gap-2 text-xs"
                >
                  <div className="flex items-center gap-2 min-w-0">
                    <StatusIcon status={task.status} />
                    <span className="font-medium text-slate-200 truncate">{task.agent_name}</span>
                  </div>
                  <span
                    className={`rounded-full border px-2 py-0.5 text-[11px] ${
                      STATUS_BADGE[task.status] ?? STATUS_BADGE.pending
                    }`}
                  >
                    {task.status}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>

        {/* Any failed/not_configured notices */}
        {investigation.agent_tasks
          .filter((t) => t.error_message)
          .map((t) => (
            <div
              key={`${t.agent_name}-err`}
              className="rounded-lg border border-amber-500/30 bg-amber-500/10 px-3.5 py-2 text-xs text-amber-200"
            >
              <span className="font-semibold">{t.agent_name}: </span>
              {t.error_message}
            </div>
          ))}
      </section>

      {/* Interest Graph */}
      {investigation.interest_graph.length > 0 && (
        <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-6 space-y-4">
          <div className="flex items-center gap-2">
            <GitBranch className="h-4 w-4 text-indigo-300" />
            <h3 className="text-base font-semibold text-white">Interest Graph</h3>
            <span className="text-xs text-slate-400">
              (Explicit user interests vs. inferred topics)
            </span>
          </div>

          <div className="flex flex-wrap gap-2">
            {investigation.interest_graph.map((node) => (
              <div
                key={node.topic}
                className={`rounded-xl border px-3 py-2 text-xs ${
                  node.origin === 'explicit'
                    ? 'border-indigo-400/40 bg-indigo-500/15 text-indigo-100'
                    : 'border-slate-700 bg-slate-950/70 text-slate-300'
                }`}
              >
                <div className="flex items-center gap-2">
                  <span className="font-semibold">{node.topic}</span>
                  <span className="rounded bg-slate-800/90 px-1.5 py-0.5 text-[10px] uppercase text-slate-300">
                    {node.origin}
                  </span>
                </div>
                <div className="mt-1 text-[11px] text-slate-400">{node.category}</div>
              </div>
            ))}
          </div>

          {investigation.interest_edges.length > 0 && (
            <div className="flex flex-wrap gap-2 pt-1 text-xs text-slate-400">
              {investigation.interest_edges.slice(0, 8).map((edge, idx) => (
                <span
                  key={`${edge.source}-${edge.target}-${idx}`}
                  className="rounded-md border border-slate-800 bg-slate-950 px-2.5 py-1"
                >
                  {edge.source} <span className="text-indigo-300">→</span> {edge.target}
                </span>
              ))}
            </div>
          )}
        </section>
      )}

      {/* Discovery Results */}
      <section className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h3 className="text-lg font-semibold text-white">
            Discovery Results ({filteredResults.length})
          </h3>

          <div className="flex flex-wrap items-center gap-2">
            <select
              value={typeFilter}
              onChange={(e) => setTypeFilter(e.target.value)}
              className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs text-slate-200"
            >
              <option value="all">All types & platforms</option>
              <option value="person">People</option>
              <option value="project">Projects</option>
              <option value="article">Articles</option>
              <option value="community">Communities</option>
              <option value="github">GitHub only</option>
              <option value="devto">DEV.to only</option>
              <option value="discord">Discord only</option>
            </select>

            <div className="inline-flex rounded-lg border border-slate-700 bg-slate-900 p-0.5 text-xs">
              <button
                type="button"
                onClick={() => setGroupBy('entity_type')}
                className={`rounded-md px-2.5 py-1 cursor-pointer ${
                  groupBy === 'entity_type'
                    ? 'bg-indigo-500 text-white'
                    : 'text-slate-300 hover:text-white'
                }`}
              >
                By Type
              </button>
              <button
                type="button"
                onClick={() => setGroupBy('platform')}
                className={`rounded-md px-2.5 py-1 cursor-pointer ${
                  groupBy === 'platform'
                    ? 'bg-indigo-500 text-white'
                    : 'text-slate-300 hover:text-white'
                }`}
              >
                By Platform
              </button>
            </div>
          </div>
        </div>

        {filteredResults.length === 0 ? (
          <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-8 text-center text-sm text-slate-400">
            {isActive
              ? 'Waiting for specialized agents to return results...'
              : 'No matching results were found for this filter.'}
          </div>
        ) : (
          <div className="space-y-6">
            {Object.entries(groupedResults).map(([groupKey, items]) => (
              <div key={groupKey} className="space-y-3">
                <h4 className="text-sm font-semibold uppercase tracking-wider text-slate-300">
                  {groupLabels[groupKey] ?? groupKey} ({items.length})
                </h4>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  {items.map((item) => (
                    <ResultCard key={`${item.platform}-${item.profile_url}`} item={item} />
                  ))}
                </div>
              </div>
            ))}
          </div>
        )}
      </section>
    </div>
  )
}
