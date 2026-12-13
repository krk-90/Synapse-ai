import { BookOpen, ExternalLink, FolderGit2, MessageSquare, User, Users } from 'lucide-react'
import type { DiscoveredResult } from '../types'

const ENTITY_META = {
  person: { label: 'Person', icon: User, color: 'bg-sky-500/15 text-sky-300 border-sky-500/30' },
  project: { label: 'Project', icon: FolderGit2, color: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30' },
  article: { label: 'Article', icon: BookOpen, color: 'bg-amber-500/15 text-amber-300 border-amber-500/30' },
  community: { label: 'Community', icon: Users, color: 'bg-purple-500/15 text-purple-300 border-purple-500/30' },
} as const

const PLATFORM_LABELS: Record<string, string> = {
  github: 'GitHub',
  devto: 'DEV.to',
  discord: 'Discord',
}

export function ResultCard({ item }: { item: DiscoveredResult }) {
  const meta = ENTITY_META[item.entity_type] || ENTITY_META.person
  const Icon = meta.icon
  const scorePct = Math.round(item.relevance_score * 100)

  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5 flex flex-col justify-between gap-4 hover:border-slate-700 transition">
      <div className="space-y-3">
        <div className="flex items-start justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <span className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium ${meta.color}`}>
              <Icon className="h-3.5 w-3.5" />
              {meta.label}
            </span>
            <span className="rounded-full border border-slate-700 bg-slate-800 px-2.5 py-0.5 text-xs text-slate-300">
              {PLATFORM_LABELS[item.platform] ?? item.platform}
            </span>
          </div>
          <div className="text-right shrink-0">
            <span className="text-xs font-semibold text-indigo-300">{scorePct}% match</span>
            <div className="mt-1 h-1.5 w-16 rounded-full bg-slate-800 overflow-hidden">
              <div className="h-full bg-indigo-400" style={{ width: `${scorePct}%` }} />
            </div>
          </div>
        </div>

        <div>
          <a
            href={item.profile_url}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1.5 text-base font-semibold text-white hover:text-indigo-300 transition"
          >
            <span>{item.name}</span>
            <ExternalLink className="h-3.5 w-3.5 shrink-0 text-slate-400" />
          </a>
          {item.description && (
            <p className="mt-1 text-sm text-slate-300 line-clamp-3">{item.description}</p>
          )}
        </div>

        {item.matched_interests.length > 0 && (
          <div className="flex flex-wrap gap-1.5">
            {item.matched_interests.map((interest) => (
              <span
                key={interest}
                className="rounded-md bg-indigo-500/10 border border-indigo-500/20 px-2 py-0.5 text-xs text-indigo-200"
              >
                {interest}
              </span>
            ))}
          </div>
        )}

        {/* Factual Evidence Section (kept separate from generated explanation) */}
        {item.evidence.length > 0 && (
          <div className="rounded-lg border border-slate-800 bg-slate-950/70 p-3 space-y-2">
            <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">
              Observed Evidence ({item.evidence.length})
            </div>
            <ul className="space-y-1.5">
              {item.evidence.slice(0, 3).map((ev, idx) => (
                <li key={`${ev.url}-${idx}`} className="text-xs text-slate-300">
                  <a
                    href={ev.url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 font-medium text-sky-300 hover:underline"
                  >
                    <span>{ev.title || ev.type}</span>
                    <ExternalLink className="h-3 w-3" />
                  </a>
                  {ev.description && <p className="text-slate-400 mt-0.5">{ev.description}</p>}
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>

      {/* Relevance Explanation & Conversation Starter */}
      {(item.explanation || item.conversation_starter) && (
        <div className="border-t border-slate-800 pt-3 space-y-2">
          {item.explanation && (
            <p className="text-xs text-slate-300 leading-relaxed">
              <span className="font-semibold text-slate-200">Why relevant: </span>
              {item.explanation}
            </p>
          )}
          {item.conversation_starter && (
            <div className="flex items-start gap-2 rounded-lg bg-slate-800/60 px-3 py-2 text-xs text-slate-300">
              <MessageSquare className="h-3.5 w-3.5 text-indigo-300 shrink-0 mt-0.5" />
              <span>{item.conversation_starter}</span>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
