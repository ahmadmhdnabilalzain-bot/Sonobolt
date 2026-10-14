-- DJAI initial schema draft.
-- Review against the existing repository before applying.
-- Run only in development or staging until the audit and RLS tests are approved.

create extension if not exists pgcrypto;

do $$
begin
  if not exists (select 1 from pg_type where typname = 'project_status') then
    create type public.project_status as enum (
      'DRAFT',
      'UPLOADING',
      'INGESTING',
      'ANALYZING',
      'NEEDS_CUSTOMER_INPUT',
      'PLAN_READY',
      'PREVIEWS_READY',
      'AWAITING_APPROVAL',
      'AWAITING_PAYMENT',
      'QUEUED_FOR_RENDER',
      'RENDERING',
      'QUALITY_CHECK',
      'MANUAL_REVIEW',
      'DELIVERED',
      'EXPIRED',
      'PURGED'
    );
  end if;

  if not exists (select 1 from pg_type where typname = 'organization_role') then
    create type public.organization_role as enum ('owner', 'admin', 'reviewer', 'viewer');
  end if;

  if not exists (select 1 from pg_type where typname = 'job_status') then
    create type public.job_status as enum (
      'queued', 'leased', 'succeeded', 'failed', 'dead_letter'
    );
  end if;
end
$$;

create table if not exists public.profiles (
  user_id uuid primary key references auth.users(id) on delete cascade,
  display_name text not null,
  phone_e164 text,
  country_code text,
  phone_verified_at timestamptz,
  marketing_consent_at timestamptz,
  created_at timestamptz not null default now(),
  deleted_at timestamptz
);

create table if not exists public.organizations (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  organization_type text not null default 'personal'
    check (organization_type in ('personal', 'business')),
  created_at timestamptz not null default now()
);

create table if not exists public.organization_members (
  organization_id uuid not null references public.organizations(id) on delete cascade,
  user_id uuid not null references auth.users(id) on delete cascade,
  role public.organization_role not null,
  created_at timestamptz not null default now(),
  primary key (organization_id, user_id)
);

create table if not exists public.mix_projects (
  id uuid primary key default gen_random_uuid(),
  organization_id uuid not null references public.organizations(id) on delete cascade,
  created_by uuid not null references auth.users(id),
  status public.project_status not null default 'DRAFT',
  state_version bigint not null default 1,
  attention_reason text,
  last_successful_stage text,
  recoverable boolean not null default true,
  event_preset text,
  requested_duration_seconds integer check (requested_duration_seconds > 0),
  track_exposure_mode text,
  energy_curve jsonb not null default '{}'::jsonb,
  style_preferences jsonb not null default '{}'::jsonb,
  rights_declaration_version text,
  rights_declared_at timestamptz,
  rights_declared_ip inet,
  active_plan_version integer,
  delivered_at timestamptz,
  expires_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  deleted_at timestamptz
);
create index if not exists mix_projects_org_idx
  on public.mix_projects(organization_id, created_at desc);

create table if not exists public.audio_assets (
  id uuid primary key default gen_random_uuid(),
  project_id uuid not null references public.mix_projects(id) on delete cascade,
  asset_type text not null
    check (asset_type in ('source', 'normalized', 'stem', 'preview', 'output', 'temporary')),
  storage_provider text not null,
  object_key text not null unique,
  original_name text,
  sha256 text check (sha256 is null or sha256 ~ '^[0-9a-fA-F]{64}$'),
  mime_type text,
  bytes bigint check (bytes is null or bytes >= 0),
  duration_ms integer check (duration_ms is null or duration_ms > 0),
  metadata jsonb not null default '{}'::jsonb,
  expires_at timestamptz,
  created_at timestamptz not null default now(),
  deleted_at timestamptz
);
create index if not exists audio_assets_project_idx
  on public.audio_assets(project_id, asset_type);

create table if not exists public.track_analyses (
  asset_id uuid not null references public.audio_assets(id) on delete cascade,
  analysis_version text not null,
  bpm numeric,
  bpm_confidence numeric check (bpm_confidence between 0 and 1),
  key_code text,
  key_confidence numeric check (key_confidence between 0 and 1),
  tempo_stability numeric check (tempo_stability between 0 and 1),
  beat_grid jsonb not null default '[]'::jsonb,
  downbeats jsonb not null default '[]'::jsonb,
  sections jsonb not null default '[]'::jsonb,
  energy_curve jsonb not null default '[]'::jsonb,
  vocal_curve jsonb not null default '[]'::jsonb,
  quality_flags jsonb not null default '[]'::jsonb,
  features_object_key text,
  created_at timestamptz not null default now(),
  primary key (asset_id, analysis_version)
);

create table if not exists public.mix_plans (
  project_id uuid not null references public.mix_projects(id) on delete cascade,
  version integer not null check (version > 0),
  status text not null
    check (status in ('draft', 'presented', 'approved', 'superseded')),
  planner_version text not null,
  renderer_version text not null,
  ruleset_version text not null,
  random_seed bigint not null,
  estimated_duration_ms bigint not null check (estimated_duration_ms > 0),
  overall_score numeric,
  plan_json jsonb not null,
  approved_at timestamptz,
  created_at timestamptz not null default now(),
  primary key (project_id, version)
);

create table if not exists public.planned_transitions (
  project_id uuid not null,
  plan_version integer not null,
  sequence_index integer not null check (sequence_index >= 0),
  from_asset_id uuid not null references public.audio_assets(id),
  to_asset_id uuid not null references public.audio_assets(id),
  technique text not null,
  confidence numeric check (confidence between 0 and 1),
  preview_asset_id uuid references public.audio_assets(id),
  review_status text,
  review_notes text,
  created_at timestamptz not null default now(),
  primary key (project_id, plan_version, sequence_index),
  foreign key (project_id, plan_version)
    references public.mix_plans(project_id, version) on delete cascade
);

create table if not exists public.quotes (
  id uuid primary key default gen_random_uuid(),
  project_id uuid not null,
  plan_version integer not null,
  tier text not null,
  duration_seconds integer not null check (duration_seconds > 0),
  currency text not null,
  subtotal_minor bigint not null check (subtotal_minor >= 0),
  tax_minor bigint not null default 0 check (tax_minor >= 0),
  total_minor bigint not null check (total_minor >= 0),
  status text not null
    check (status in ('draft', 'open', 'paid', 'expired', 'cancelled')),
  expires_at timestamptz not null,
  created_at timestamptz not null default now(),
  foreign key (project_id, plan_version)
    references public.mix_plans(project_id, version)
);

create table if not exists public.payment_events (
  provider text not null,
  provider_event_id text not null,
  payload_safe jsonb not null default '{}'::jsonb,
  processed_at timestamptz,
  created_at timestamptz not null default now(),
  primary key (provider, provider_event_id)
);

create table if not exists public.payments (
  id uuid primary key default gen_random_uuid(),
  quote_id uuid not null unique references public.quotes(id),
  provider text not null,
  provider_customer_id text,
  checkout_session_id text unique,
  payment_intent_id text unique,
  amount_minor bigint not null,
  currency text not null,
  status text not null,
  refunded_minor bigint not null default 0,
  paid_at timestamptz,
  created_at timestamptz not null default now()
);

create table if not exists public.jobs (
  id uuid primary key default gen_random_uuid(),
  project_id uuid references public.mix_projects(id) on delete cascade,
  job_type text not null,
  dedupe_key text not null unique,
  status public.job_status not null default 'queued',
  priority integer not null default 100,
  attempt_count integer not null default 0,
  max_attempts integer not null default 5,
  available_at timestamptz not null default now(),
  lease_expires_at timestamptz,
  heartbeat_at timestamptz,
  worker_id text,
  payload_version integer not null default 1,
  payload jsonb not null default '{}'::jsonb,
  result jsonb,
  error_code text,
  error_detail_safe text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index if not exists jobs_claim_idx
  on public.jobs(status, available_at, priority);

create table if not exists public.deliveries (
  id uuid primary key default gen_random_uuid(),
  project_id uuid not null unique references public.mix_projects(id) on delete cascade,
  token_hash text not null unique,
  output_asset_id uuid not null references public.audio_assets(id),
  tracklist_asset_id uuid references public.audio_assets(id),
  expires_at timestamptz not null,
  download_count integer not null default 0,
  last_downloaded_at timestamptz,
  revoked_at timestamptz,
  created_at timestamptz not null default now()
);

create table if not exists public.notification_outbox (
  id uuid primary key default gen_random_uuid(),
  dedupe_key text not null unique,
  project_id uuid references public.mix_projects(id) on delete cascade,
  channel text not null check (channel in ('email', 'whatsapp', 'sms', 'push')),
  template_key text not null,
  recipient text not null,
  payload jsonb not null default '{}'::jsonb,
  status text not null default 'queued',
  attempt_count integer not null default 0,
  available_at timestamptz not null default now(),
  created_at timestamptz not null default now(),
  sent_at timestamptz
);

create table if not exists public.feedback (
  id uuid primary key default gen_random_uuid(),
  project_id uuid not null references public.mix_projects(id) on delete cascade,
  plan_version integer not null,
  transition_index integer,
  rating integer check (rating between 1 and 5),
  category text,
  comment text,
  created_by uuid not null references auth.users(id),
  created_at timestamptz not null default now(),
  foreign key (project_id, plan_version)
    references public.mix_plans(project_id, version) on delete cascade
);

create table if not exists public.deletion_ledger (
  project_id uuid primary key references public.mix_projects(id) on delete cascade,
  scheduled_at timestamptz not null,
  started_at timestamptz,
  completed_at timestamptz,
  verification_completed_at timestamptz,
  attempt_count integer not null default 0,
  status text not null
    check (status in ('scheduled', 'running', 'verified', 'failed')),
  error_code text
);

create table if not exists public.audit_events (
  id bigint generated always as identity primary key,
  project_id uuid references public.mix_projects(id) on delete cascade,
  actor_user_id uuid references auth.users(id),
  event_type text not null,
  metadata_safe jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

alter table public.profiles enable row level security;
alter table public.organizations enable row level security;
alter table public.organization_members enable row level security;
alter table public.mix_projects enable row level security;
alter table public.audio_assets enable row level security;
alter table public.track_analyses enable row level security;
alter table public.mix_plans enable row level security;
alter table public.planned_transitions enable row level security;
alter table public.quotes enable row level security;
alter table public.payments enable row level security;
alter table public.deliveries enable row level security;
alter table public.feedback enable row level security;

create or replace function public.is_org_member(target_org uuid)
returns boolean
language sql
stable
security definer
set search_path = public
as $$
  select exists (
    select 1
    from public.organization_members m
    where m.organization_id = target_org
      and m.user_id = auth.uid()
  );
$$;

revoke all on function public.is_org_member(uuid) from public;
grant execute on function public.is_org_member(uuid) to authenticated;

drop policy if exists profiles_read_self on public.profiles;
create policy profiles_read_self on public.profiles
for select using (user_id = auth.uid());

drop policy if exists profiles_update_self on public.profiles;
create policy profiles_update_self on public.profiles
for update using (user_id = auth.uid())
with check (user_id = auth.uid());

drop policy if exists organizations_read_member on public.organizations;
create policy organizations_read_member on public.organizations
for select using (public.is_org_member(id));

drop policy if exists members_read_same_org on public.organization_members;
create policy members_read_same_org on public.organization_members
for select using (public.is_org_member(organization_id));

drop policy if exists projects_read_member on public.mix_projects;
create policy projects_read_member on public.mix_projects
for select using (public.is_org_member(organization_id));

drop policy if exists projects_insert_member on public.mix_projects;
create policy projects_insert_member on public.mix_projects
for insert with check (
  created_by = auth.uid()
  and public.is_org_member(organization_id)
);

drop policy if exists assets_read_project_member on public.audio_assets;
create policy assets_read_project_member on public.audio_assets
for select using (
  exists (
    select 1
    from public.mix_projects p
    where p.id = project_id
      and public.is_org_member(p.organization_id)
  )
);

drop policy if exists analyses_read_project_member on public.track_analyses;
create policy analyses_read_project_member on public.track_analyses
for select using (
  exists (
    select 1
    from public.audio_assets a
    join public.mix_projects p on p.id = a.project_id
    where a.id = asset_id
      and public.is_org_member(p.organization_id)
  )
);

drop policy if exists plans_read_project_member on public.mix_plans;
create policy plans_read_project_member on public.mix_plans
for select using (
  exists (
    select 1
    from public.mix_projects p
    where p.id = project_id
      and public.is_org_member(p.organization_id)
  )
);

drop policy if exists transitions_read_project_member on public.planned_transitions;
create policy transitions_read_project_member on public.planned_transitions
for select using (
  exists (
    select 1
    from public.mix_projects p
    where p.id = project_id
      and public.is_org_member(p.organization_id)
  )
);

drop policy if exists quotes_read_project_member on public.quotes;
create policy quotes_read_project_member on public.quotes
for select using (
  exists (
    select 1
    from public.mix_projects p
    where p.id = project_id
      and public.is_org_member(p.organization_id)
  )
);

drop policy if exists payments_read_quote_member on public.payments;
create policy payments_read_quote_member on public.payments
for select using (
  exists (
    select 1
    from public.quotes q
    join public.mix_projects p on p.id = q.project_id
    where q.id = quote_id
      and public.is_org_member(p.organization_id)
  )
);

drop policy if exists deliveries_read_project_member on public.deliveries;
create policy deliveries_read_project_member on public.deliveries
for select using (
  exists (
    select 1
    from public.mix_projects p
    where p.id = project_id
      and public.is_org_member(p.organization_id)
  )
);

drop policy if exists feedback_read_project_member on public.feedback;
create policy feedback_read_project_member on public.feedback
for select using (
  exists (
    select 1
    from public.mix_projects p
    where p.id = project_id
      and public.is_org_member(p.organization_id)
  )
);

drop policy if exists feedback_insert_project_member on public.feedback;
create policy feedback_insert_project_member on public.feedback
for insert with check (
  created_by = auth.uid()
  and exists (
    select 1
    from public.mix_projects p
    where p.id = project_id
      and public.is_org_member(p.organization_id)
  )
);

-- No direct client policies are created for jobs, payment_events,
-- notification_outbox, deletion_ledger, or audit_events.
-- Access them only through trusted server roles and audited functions.
