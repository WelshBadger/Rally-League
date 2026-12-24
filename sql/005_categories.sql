-- Categories: stage, road, hill, junior. Paste into Supabase > SQL Editor > Run. Safe to run twice.
begin;

-- Works out the category from the rally's name.
create or replace function event_category(p_name text) returns text language sql immutable as $$
  select case
    when p_name ~* '\mjuniors?\M'                                   then 'junior'
    when p_name ~* '\mhill ?rally\M'                                then 'hill'
    when p_name ~* '\m(targa|regularity|navigational|road rally)\M' then 'road'
    else 'stage'
  end
$$;

-- category_fix corrects a rally whose name misleads:
--   update events set category_fix = 'road' where name = '...';
alter table events add column if not exists category_fix text
  check (category_fix in ('stage','road','hill','junior'));
alter table events add column if not exists category text
  generated always as (coalesce(category_fix, event_category(name))) stored;
create index if not exists events_category_idx on events (category);

-- One table per category. p_with_junior adds a co-driver's junior results to the stage table:
-- meant for the multi-year and all-time tables, not for a single season.
drop function if exists league_table(date, date, boolean);
create or replace function league_table(
  p_since date,
  p_until date default current_date,
  p_uk_only boolean default true,
  p_category text default 'stage',
  p_with_junior boolean default false
) returns table (
  rank int, codriver_id uuid, full_name text, nationality text,
  points int, starts int, finishes int, rally_wins int
) language sql stable as $$
  select (rank() over (order by sum(l.points) desc))::int,
         p.id, p.full_name, p.nationality,
         sum(l.points)::int,
         count(distinct l.event_id) filter (where l.kind = 'start')::int,
         count(distinct l.event_id) filter (where l.kind = 'finish')::int,
         count(*) filter (where (l.kind = 'overall' and l.points = 25)
                            or (l.kind = 'overall_small' and l.points = 13))::int
  from points_ledger l
  join people p on p.id = l.codriver_id
  left join events e on e.id = l.event_id
  where l.award_date between greatest(p_since, league_start()) and p_until
    and (coalesce(e.category, 'stage') = p_category
         or (p_with_junior and p_category = 'stage' and e.category = 'junior'))
    and (not p_uk_only or p.nationality is null or p.nationality in ('GB','UK'))
  group by p.id, p.full_name, p.nationality
  order by 5 desc, 2;
$$;

grant execute on function event_category(text) to anon, authenticated, service_role;
grant execute on function league_table(date, date, boolean, text, boolean) to anon, authenticated, service_role;

commit;

-- Shows how many rallies landed in each category.
select category, count(*) as rallies, min(event_date) as earliest, max(event_date) as latest
from events group by category order by rallies desc;
