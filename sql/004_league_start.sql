-- League start date + clean-up. Paste into Supabase > SQL Editor > Run. Safe to run twice.
begin;

insert into sources (slug, name, base_url, coverage)
values ('djames', 'David James results (Tynemouth software)', 'https://results.djames.org.uk', 'UK events 2009-2026')
on conflict (slug) do nothing;

-- The one place the league's first day is set. Change it to extend the league further back.
create or replace function league_start() returns date language sql immutable as $$
  select date '2015-01-01'
$$;

create or replace function league_table(
  p_since date, p_until date default current_date, p_uk_only boolean default true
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
  where l.award_date between greatest(p_since, league_start()) and p_until
    and (not p_uk_only or p.nationality is null or p.nationality in ('GB','UK'))
  group by p.id, p.full_name, p.nationality
  order by 5 desc, 2;
$$;

grant execute on function league_start() to anon, authenticated, service_role;
grant execute on function league_table(date, date, boolean) to anon, authenticated, service_role;

-- The results site printed "20026" for this rally, which was stored as 2002.
update events set event_date = date '2026-06-07'
where event_date = date '2002-06-07' and name like 'The Scottish Summer Hill Rally 2026%';

-- Remove rallies that were only part saved when a run was stopped. The next run fetches them again.
delete from events e
where (select count(*) from entries n join results r on r.entry_id = n.id where n.event_id = e.id)
    < coalesce((select max(r.field_size) from entries n join results r on r.entry_id = n.id
                where n.event_id = e.id), 1);

commit;
