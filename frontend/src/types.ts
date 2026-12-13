export type PlatformName = 'github' | 'devto' | 'discord'
export type EntityType = 'person' | 'project' | 'article' | 'community'

export interface EvidenceItem {
  type: string
  url: string
  title?: string | null
  description: string
  source_platform?: PlatformName | null
  raw_metadata?: Record<string, unknown>
}

export interface DiscoveredResult {
  id?: string | null
  entity_type: EntityType
  platform: PlatformName
  external_id?: string | null
  name: string
  profile_url: string
  description: string
  matched_interests: string[]
  evidence: EvidenceItem[]
  relevance_score: number
  explanation: string
  conversation_starter?: string | null
  metadata?: Record<string, unknown>
}

export interface InterestNode {
  topic: string
  category: string
  origin: 'explicit' | 'inferred'
  confidence: number
  related_topics: string[]
}

export interface InterestEdge {
  source: string
  target: string
  relationship: string
  weight: number
}

export interface AgentTaskRecord {
  agent_name: string
  a2a_task_id: string
  a2a_context_id: string
  status: string
  error_message?: string | null
  started_at?: string | null
  completed_at?: string | null
}

export interface InvestigationResponse {
  investigation_id: string
  status: 'pending' | 'running' | 'completed' | 'partial' | 'failed'
  objective: string
  user_interests: string[]
  interest_graph: InterestNode[]
  interest_edges: InterestEdge[]
  results: DiscoveredResult[]
  platform_status: Record<string, string>
  agent_tasks: AgentTaskRecord[]
  memory_used: Record<string, unknown>
  summary?: string | null
  error_message?: string | null
  created_at?: string | null
  completed_at?: string | null
}

export interface InvestigationSummary {
  investigation_id: string
  objective: string
  user_interests: string[]
  status: 'pending' | 'running' | 'completed' | 'partial' | 'failed'
  platform_status: Record<string, string>
  result_count: number
  created_at?: string | null
  completed_at?: string | null
}

export interface MemoryContext {
  prior_interests: string[]
  recent_objectives: string[]
  known_entities: Array<Record<string, unknown>>
  past_results_count: number
}

export interface HealthStatus {
  status: string
  platforms: Record<string, string>
  llm: string
}
