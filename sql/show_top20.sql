-- The 2026 Stage league, top 20.
select rank, full_name, points, starts, finishes, rally_wins as wins, nationality as nat
from league_table('2026-01-01') limit 20;
