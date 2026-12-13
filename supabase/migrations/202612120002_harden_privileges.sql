-- Harden table privileges: revoke direct anon and DDL/trigger privileges
revoke all on
  public.profiles,
  public.user_interests,
  public.platform_accounts,
  public.investigations,
  public.agent_tasks,
  public.discovered_entities,
  public.evidence,
  public.recommendations,
  public.memory
from anon;

revoke truncate, references, trigger on
  public.profiles,
  public.user_interests,
  public.platform_accounts,
  public.investigations,
  public.agent_tasks,
  public.discovered_entities,
  public.evidence,
  public.recommendations,
  public.memory
from authenticated;
