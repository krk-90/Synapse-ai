import type {
  HealthStatus,
  InvestigationResponse,
  InvestigationSummary,
  MemoryContext,
  PlatformName,
} from '../types'

const envApiBase = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, '')
const API_BASE = envApiBase || (import.meta.env.DEV ? 'http://127.0.0.1:8000' : '')

async function requestJson<T>(
  path: string,
  options: RequestInit = {},
  token?: string,
): Promise<T> {
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...((options.headers as Record<string, string>) || {}),
  }
  if (token) {
    headers.Authorization = `Bearer ${token}`
  }

  const resp = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  })
  if (!resp.ok) {
    let detail = `Request failed (${resp.status})`
    try {
      const err = await resp.json()
      if (err?.detail) detail = typeof err.detail === 'string' ? err.detail : JSON.stringify(err.detail)
    } catch {
      // ignore json parse error
    }
    throw new Error(detail)
  }
  return resp.json() as Promise<T>
}

export const api = {
  health: () => requestJson<HealthStatus>('/api/health'),
  getMemory: (token: string) => requestJson<MemoryContext>('/api/memory', {}, token),
  listInvestigations: (token: string) =>
    requestJson<InvestigationSummary[]>('/api/investigations', {}, token),
  getInvestigation: (token: string, id: string) =>
    requestJson<InvestigationResponse>(`/api/investigations/${id}`, {}, token),
  startInvestigation: (
    token: string,
    body: {
      interests: string[]
      objective: string
      platforms: PlatformName[]
      max_results_per_platform?: number
    },
  ) =>
    requestJson<InvestigationResponse>(
      '/api/investigations',
      {
        method: 'POST',
        body: JSON.stringify(body),
      },
      token,
    ),
}
