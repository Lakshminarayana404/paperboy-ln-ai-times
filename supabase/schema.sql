-- Paperboy LN AI Times: Supabase schema
-- Run this once in Supabase: SQL Editor -> New query -> paste -> Run.

create extension if not exists pgcrypto;

create table if not exists public.subscribers (
  id                uuid primary key default gen_random_uuid(),
  created_at        timestamptz not null default now(),
  name              text not null check (char_length(name) between 1 and 80),
  email             text not null unique check (email ~* '^[^@\s]+@[^@\s]+\.[^@\s]+$'),
  role              text not null check (char_length(role) between 2 and 80),
  experience_years  int  check (experience_years between 0 and 50),
  tech_stack        text check (char_length(tech_stack) <= 300),
  sections          text[] not null default '{career,ai}',
  sport             text check (char_length(sport) <= 60),
  city              text check (char_length(city) <= 80),
  timezone          text not null default 'America/Phoenix',
  delivery_hour     int  not null default 8 check (delivery_hour between 0 and 23),
  status            text not null default 'pending' check (status in ('pending','active','unsubscribed')),
  token             uuid not null default gen_random_uuid(),   -- used in confirm / unsubscribe links
  confirm_sent_at   timestamptz,
  last_sent_on      date
);

-- Row-level security: the public sign-up page can only INSERT. It can never read anyone's data.
alter table public.subscribers enable row level security;

drop policy if exists "public can sign up" on public.subscribers;
create policy "public can sign up" on public.subscribers
  for insert to anon
  with check (status = 'pending' and confirm_sent_at is null and last_sent_on is null);

-- Confirm and unsubscribe through narrow functions, keyed by the secret token in the email link.
create or replace function public.confirm_subscription(p_token uuid)
returns boolean language sql security definer set search_path = public as $$
  update subscribers set status = 'active'
   where token = p_token and status = 'pending'
  returning true;
$$;

create or replace function public.unsubscribe(p_token uuid)
returns boolean language sql security definer set search_path = public as $$
  update subscribers set status = 'unsubscribed'
   where token = p_token and status <> 'unsubscribed'
  returning true;
$$;

revoke all on function public.confirm_subscription(uuid) from public;
revoke all on function public.unsubscribe(uuid) from public;
grant execute on function public.confirm_subscription(uuid) to anon;
grant execute on function public.unsubscribe(uuid) to anon;
