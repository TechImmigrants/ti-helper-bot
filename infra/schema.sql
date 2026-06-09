-- Schema for TIHelperBot member tracking & moderation logs.
--
-- Apply with the Supabase SQL editor, or:
--   psql "$SUPABASE_DB_URL" -f infra/schema.sql
--
-- Tables are created idempotently so this file doubles as the migration.

-- Members approved into the community.
create table if not exists members (
    user_id     bigint primary key,
    username    text,
    join_date   timestamptz not null default now(),
    approved_by text check (approved_by in ('bot', 'manual')),
    spam_score  real
);

-- Moderation violations (warn / mute / ban events).
create table if not exists violations (
    id             bigserial primary key,
    user_id        bigint not null,
    message_text   text,
    violation_type text,
    action_taken   text,
    timestamp      timestamptz not null default now()
);

create index if not exists violations_user_id_idx on violations (user_id);

-- Audit log of join request decisions.
create table if not exists join_requests (
    id               bigserial primary key,
    user_id          bigint not null,
    assessment_score real,
    approved         boolean not null,
    reason           text,
    timestamp        timestamptz not null default now()
);

create index if not exists join_requests_user_id_idx on join_requests (user_id);
