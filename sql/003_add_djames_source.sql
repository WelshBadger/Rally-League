-- Adds the David James results site as a source (same Tynemouth software as the BTRDA site).
insert into sources (slug, name, base_url, coverage)
values ('djames', 'David James results (Tynemouth software)', 'https://results.djames.org.uk',
        'UK events 2009-2026')
on conflict (slug) do nothing;
