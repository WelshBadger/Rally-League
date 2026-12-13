-- Rally League: points ledger + leaderboard function. Paste into Supabase > SQL Editor > Run.

create table if not exists points_ledger (
  id          bigserial primary key,
  codriver_id uuid not null references people(id),
  event_id    uuid references events(id) on delete cascade,
  award_date  date not null,
  kind        text not null,          -- start / finish / class / overall / international / championship_*
  points      int  not null,
  version     text not null default 'v1'
);
create index if not exists points_ledger_codriver_idx on points_ledger (codriver_id);
create index if not exists points_ledger_date_idx on points_ledger (award_date);

-- Season-end championship standings (filled in later; scored by python -m scraper.score)
create table if not exists championship_standings (
  id              bigserial primary key,
  championship_id int references championships(id),
  season          int not null,
  level           text not null check (level in ('national','international','world')),
  codriver_id     uuid not null references people(id),
  overall_pos     int,
  class_pos       int
);

alter table points_ledger          enable row level security;
alter table championship_standings enable row level security;
drop policy if exists "public read" on points_ledger;
drop policy if exists "public read" on championship_standings;
create policy "public read" on points_ledger          for select using (true);
create policy "public read" on championship_standings for select using (true);

grant all on points_ledger, championship_standings to service_role;
grant usage, select on all sequences in schema public to service_role;
grant select on points_ledger, championship_standings to anon, authenticated;

-- League table for any date window. UK co-drivers only by default
-- (blank nationality counts as UK, because UK results rarely show a flag).
create or replace function league_table(
  p_since date,
  p_until date default current_date,
  p_uk_only boolean default true
) returns table (
  rank int, codriver_id uuid, full_name text, nationality text,
  points int, starts int, finishes int, rally_wins int
) language sql stable as $$
  select (rank() over (order by sum(l.points) desc))::int,
         p.id, p.full_name, p.nationality,
         sum(l.points)::int,
         count(distinct l.event_id) filter (where l.kind = 'start')::int,
         count(distinct l.event_id) filter (where l.kind = 'finish')::int,
         count(*) filter (where l.kind = 'overall' and l.points = 25)::int
  from points_ledger l
  join people p on p.id = l.codriver_id
  where l.award_date between p_since and p_until
    and (not p_uk_only or p.nationality is null or p.nationality in ('GB','UK'))
  group by p.id, p.full_name, p.nationality
  order by 5 desc, 2;
$$;

grant execute on function league_table(date, date, boolean) to anon, authenticated, service_role;
