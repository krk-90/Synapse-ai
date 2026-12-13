-- Synapse AI initial schema for multi-agent discovery prototype
-- Enables pgcrypto / uuid-ossp already installed in extensions schema

-- Helper trigger function for updated_at (SECURITY INVOKER with empty search_path)
create or replace function public.set_updated_at()
returns trigger
language plpgsql
security invoker
set search_path = ''
as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

-- 1. User profiles (owned by authenticated user)
create table if not exists public.profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  email text,
  full_name text,
  headline text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create trigger trg_profiles_updated_at
before update on public.profiles
for each row execute function public.set_updated_at();

-- 2. User interests
create table if not exists public.user_interests (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  topic text not null,
  category text,
  is_explicit boolean not null default true,
  weight numeric(4,3) not null default 1.000 check (weight >= 0 and weight <= 1),
  created_at timestamptz not null default now(),
  unique (user_id, topic)
);

-- 3. Connected / referenced platform accounts (optional user handles, never secrets)
create table if not exists public.platform_accounts (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  platform text not null check (platform in ('github', 'devto', 'discord')),
  handle text not null,
  profile_url text,
  metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  unique (user_id, platform, handle)
);

-- 4. Discovery investigations
create table if not exists public.investigations (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  objective text not null,
  user_interests text[] not null default '{}',
  status text not null default 'pending'
    check (status in ('pending', 'running', 'completed', 'partial', 'failed')),
  platform_status jsonb not null default '{}'::jsonb,
  interest_graph jsonb not null default '[]'::jsonb,
  summary text,
  error_message text,
  created_at timestamptz not null default now(),
  completed_at timestamptz
);

-- 5. A2A agent task executions per investigation
create table if not exists public.agent_tasks (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  investigation_id uuid not null references public.investigations(id) on delete cascade,
  agent_name text not null,
  a2a_task_id text not null,
  a2a_context_id text not null,
  status text not null default 'submitted'
    check (status in ('submitted', 'working', 'completed', 'failed', 'not_configured', 'timeout')),
  input_payload jsonb not null default '{}'::jsonb,
  output_payload jsonb not null default '{}'::jsonb,
  error_message text,
  started_at timestamptz not null default now(),
  completed_at timestamptz,
  unique (investigation_id, agent_name)
);

-- 6. Discovered entities (people, projects, articles, communities)
create table if not exists public.discovered_entities (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  investigation_id uuid not null references public.investigations(id) on delete cascade,
  entity_type text not null check (entity_type in ('person', 'project', 'article', 'community')),
  platform text not null check (platform in ('github', 'devto', 'discord')),
  external_id text,
  name text not null,
  profile_url text not null,
  description text,
  matched_interests text[] not null default '{}',
  metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  unique (investigation_id, platform, profile_url)
);

-- 7. Verifiable factual evidence (strictly separated from LLM explanations)
create table if not exists public.evidence (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  investigation_id uuid not null references public.investigations(id) on delete cascade,
  entity_id uuid not null references public.discovered_entities(id) on delete cascade,
  evidence_type text not null,
  url text not null,
  title text,
  description text,
  source_platform text not null check (source_platform in ('github', 'devto', 'discord')),
  raw_metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

-- 8. Recommendations & generated relevance explanations
create table if not exists public.recommendations (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  investigation_id uuid not null references public.investigations(id) on delete cascade,
  entity_id uuid not null references public.discovered_entities(id) on delete cascade,
  relevance_score numeric(4,3) not null default 0.500
    check (relevance_score >= 0 and relevance_score <= 1),
  explanation text not null,
  conversation_starter text,
  matched_interests text[] not null default '{}',
  created_at timestamptz not null default now(),
  unique (investigation_id, entity_id)
);

-- 9. Basic memory system
create table if not exists public.memory (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users(id) on delete cascade,
  memory_type text not null
    check (memory_type in ('interest', 'investigation_context', 'discovered_entity', 'past_result')),
  memory_key text not null,
  content jsonb not null default '{}'::jsonb,
  source_investigation_id uuid references public.investigations(id) on delete set null,
  relevance_weight numeric(4,3) not null default 1.000 check (relevance_weight >= 0 and relevance_weight <= 1),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (user_id, memory_type, memory_key)
);

create trigger trg_memory_updated_at
before update on public.memory
for each row execute function public.set_updated_at();

-- Indexes on foreign keys and common lookup columns
create index if not exists idx_user_interests_user_id on public.user_interests(user_id);
create index if not exists idx_platform_accounts_user_id on public.platform_accounts(user_id);
create index if not exists idx_investigations_user_created on public.investigations(user_id, created_at desc);
create index if not exists idx_agent_tasks_user_id on public.agent_tasks(user_id);
create index if not exists idx_agent_tasks_investigation_id on public.agent_tasks(investigation_id);
create index if not exists idx_discovered_entities_user_id on public.discovered_entities(user_id);
create index if not exists idx_discovered_entities_investigation_id on public.discovered_entities(investigation_id);
create index if not exists idx_evidence_user_id on public.evidence(user_id);
create index if not exists idx_evidence_investigation_id on public.evidence(investigation_id);
create index if not exists idx_evidence_entity_id on public.evidence(entity_id);
create index if not exists idx_recommendations_user_id on public.recommendations(user_id);
create index if not exists idx_recommendations_investigation_id on public.recommendations(investigation_id);
create index if not exists idx_recommendations_entity_id on public.recommendations(entity_id);
create index if not exists idx_memory_user_type on public.memory(user_id, memory_type, updated_at desc);
create index if not exists idx_memory_source_investigation_id on public.memory(source_investigation_id);

-- Enable Row Level Security on every public table
alter table public.profiles enable row level security;
alter table public.user_interests enable row level security;
alter table public.platform_accounts enable row level security;
alter table public.investigations enable row level security;
alter table public.agent_tasks enable row level security;
alter table public.discovered_entities enable row level security;
alter table public.evidence enable row level security;
alter table public.recommendations enable row level security;
alter table public.memory enable row level security;

-- RLS Policies: Profiles (id = auth.uid())
create policy "profiles_select_own" on public.profiles
  for select to authenticated using ((select auth.uid()) = id);
create policy "profiles_insert_own" on public.profiles
  for insert to authenticated with check ((select auth.uid()) = id);
create policy "profiles_update_own" on public.profiles
  for update to authenticated using ((select auth.uid()) = id) with check ((select auth.uid()) = id);
create policy "profiles_delete_own" on public.profiles
  for delete to authenticated using ((select auth.uid()) = id);

-- RLS Policies: user_interests
create policy "user_interests_select_own" on public.user_interests
  for select to authenticated using ((select auth.uid()) = user_id);
create policy "user_interests_insert_own" on public.user_interests
  for insert to authenticated with check ((select auth.uid()) = user_id);
create policy "user_interests_update_own" on public.user_interests
  for update to authenticated using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);
create policy "user_interests_delete_own" on public.user_interests
  for delete to authenticated using ((select auth.uid()) = user_id);

-- RLS Policies: platform_accounts
create policy "platform_accounts_select_own" on public.platform_accounts
  for select to authenticated using ((select auth.uid()) = user_id);
create policy "platform_accounts_insert_own" on public.platform_accounts
  for insert to authenticated with check ((select auth.uid()) = user_id);
create policy "platform_accounts_update_own" on public.platform_accounts
  for update to authenticated using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);
create policy "platform_accounts_delete_own" on public.platform_accounts
  for delete to authenticated using ((select auth.uid()) = user_id);

-- RLS Policies: investigations
create policy "investigations_select_own" on public.investigations
  for select to authenticated using ((select auth.uid()) = user_id);
create policy "investigations_insert_own" on public.investigations
  for insert to authenticated with check ((select auth.uid()) = user_id);
create policy "investigations_update_own" on public.investigations
  for update to authenticated using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);
create policy "investigations_delete_own" on public.investigations
  for delete to authenticated using ((select auth.uid()) = user_id);

-- RLS Policies: agent_tasks
create policy "agent_tasks_select_own" on public.agent_tasks
  for select to authenticated using ((select auth.uid()) = user_id);
create policy "agent_tasks_insert_own" on public.agent_tasks
  for insert to authenticated with check ((select auth.uid()) = user_id);
create policy "agent_tasks_update_own" on public.agent_tasks
  for update to authenticated using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);
create policy "agent_tasks_delete_own" on public.agent_tasks
  for delete to authenticated using ((select auth.uid()) = user_id);

-- RLS Policies: discovered_entities
create policy "discovered_entities_select_own" on public.discovered_entities
  for select to authenticated using ((select auth.uid()) = user_id);
create policy "discovered_entities_insert_own" on public.discovered_entities
  for insert to authenticated with check ((select auth.uid()) = user_id);
create policy "discovered_entities_update_own" on public.discovered_entities
  for update to authenticated using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);
create policy "discovered_entities_delete_own" on public.discovered_entities
  for delete to authenticated using ((select auth.uid()) = user_id);

-- RLS Policies: evidence
create policy "evidence_select_own" on public.evidence
  for select to authenticated using ((select auth.uid()) = user_id);
create policy "evidence_insert_own" on public.evidence
  for insert to authenticated with check ((select auth.uid()) = user_id);
create policy "evidence_update_own" on public.evidence
  for update to authenticated using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);
create policy "evidence_delete_own" on public.evidence
  for delete to authenticated using ((select auth.uid()) = user_id);

-- RLS Policies: recommendations
create policy "recommendations_select_own" on public.recommendations
  for select to authenticated using ((select auth.uid()) = user_id);
create policy "recommendations_insert_own" on public.recommendations
  for insert to authenticated with check ((select auth.uid()) = user_id);
create policy "recommendations_update_own" on public.recommendations
  for update to authenticated using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);
create policy "recommendations_delete_own" on public.recommendations
  for delete to authenticated using ((select auth.uid()) = user_id);

-- RLS Policies: memory
create policy "memory_select_own" on public.memory
  for select to authenticated using ((select auth.uid()) = user_id);
create policy "memory_insert_own" on public.memory
  for insert to authenticated with check ((select auth.uid()) = user_id);
create policy "memory_update_own" on public.memory
  for update to authenticated using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);
create policy "memory_delete_own" on public.memory
  for delete to authenticated using ((select auth.uid()) = user_id);

-- Explicit Data API privileges for authenticated role (RLS enforces row ownership)
grant usage on schema public to authenticated;
grant select, insert, update, delete on
  public.profiles,
  public.user_interests,
  public.platform_accounts,
  public.investigations,
  public.agent_tasks,
  public.discovered_entities,
  public.evidence,
  public.recommendations,
  public.memory
to authenticated;
