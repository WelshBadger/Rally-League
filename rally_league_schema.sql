-- Rally League: initial schema (co-driver first)
-- Paste into Supabase > SQL Editor > New query > Run

create extension if not exists pg_trgm;

-- 1. Where results come from
create table sources (
  id          serial primary key,
  slug        text unique not null,          -- e.g. 'ewrc', 'rallyresults-uk'
  name        text not null,
  base_url    text,
  coverage    text,                          -- notes on era / region
  active      boolean default true,
  created_at  timestamptz default now()
);

-- 2. People (every driver and co-driver is a person)
create table people (
  id            uuid primary key default gen_random_uuid(),
  full_name     text not null,
  nationality   text,                        -- ISO 3166 alpha-2, e.g. 'GB', 'IE'
  is_uk         boolean generated always as (nationality in ('GB','UK')) stored,
  born_year     int,
  created_at    timestamptz default now()
);
create index people_name_trgm on people using gin (full_name gin_trgm_ops);
create index people_uk_idx on people (is_uk);

-- Same person, many source IDs / spellings (key to matching across sites)
create table person_source_ids (
  id           bigserial primary key,
  person_id    uuid not null references people(id) on delete cascade,
  source_id    int  not null references sources(id),
  source_ref   text not null,                -- the site's own person ID
  name_seen    text,                         -- spelling on that site
  unique (source_id, source_ref)
);

-- 3. Championships / series
create table championships (
  id          serial primary key,
  name        text not null,                 -- 'British Rally Championship'
  country     text,
  unique (name, country)
);

-- 4. Events
create table events (
  id               uuid primary key default gen_random_uuid(),
  name             text not null,
  event_date       date not null,
  end_date         date,
  country          text,                     -- ISO alpha-2
  surface          text,                     -- tarmac / gravel / mixed
  championship_id  int references championships(id),
  coefficient      numeric default 1.0,      -- event strength weighting
  created_at       timestamptz default now()
);
create index events_date_idx on events (event_date);

create table event_source_refs (
  event_id    uuid not null references events(id) on delete cascade,
  source_id   int  not null references sources(id),
  source_ref  text not null,
  url         text,
  last_scraped_at timestamptz,
  primary key (source_id, source_ref)
);

-- 5. Entries: one crew on one event
create table entries (
  id             uuid primary key default gen_random_uuid(),
  event_id       uuid not null references events(id) on delete cascade,
  driver_id      uuid references people(id),
  codriver_id    uuid not null references people(id),
  car_number     text,
  car            text,
  class          text,
  unique (event_id, driver_id, codriver_id)
);
create index entries_codriver_idx on entries (codriver_id);
create index entries_event_idx on entries (event_id);

-- 6. Results for each entry
create table results (
  entry_id        uuid primary key references entries(id) on delete cascade,
  overall_pos     int,
  class_pos       int,
  status          text not null default 'finished',  -- finished / retired / dns / dsq
  total_time_ms   bigint,
  field_size      int,                       -- starters, for rating maths
  championship_points numeric,
  source_id       int references sources(id),
  scraped_at      timestamptz default now()
);

-- 7. Rankings (recalculated after each weekend; keep history)
create table rating_snapshots (
  id             bigserial primary key,
  codriver_id    uuid not null references people(id),
  as_of_date     date not null,
  rating         numeric not null,
  rank           int,
  events_counted int,
  method         text not null default 'v1',
  unique (codriver_id, as_of_date, method)
);
create index rating_rank_idx on rating_snapshots (as_of_date, method, rank);

-- 8. Scraper housekeeping
create table scrape_runs (
  id            bigserial primary key,
  source_id     int references sources(id),
  started_at    timestamptz default now(),
  finished_at   timestamptz,
  events_found  int default 0,
  events_new    int default 0,
  status        text default 'running',      -- running / ok / failed
  error         text
);

-- Seed the sources to investigate first
insert into sources (slug, name, base_url, coverage) values
  ('ewrc',           'eWRC-results',                'https://www.ewrc-results.com', 'Worldwide, structured person pages'),
  ('tynecomp',       'Tynemouth Computer Services', 'https://www.rallyresults.org', 'UK events 1972-2026; PDFs to 2010, web results from 2011'),
  ('rallyresults-uk','Rally Results (UK archive)',  null, 'UK events, long history'),
  ('shannon-it',     'Shannon Sports IT',           null, 'Irish events');

-- Row level security: public read, writes only via service role (scraper)
alter table sources           enable row level security;
alter table people            enable row level security;
alter table person_source_ids enable row level security;
alter table championships     enable row level security;
alter table events            enable row level security;
alter table event_source_refs enable row level security;
alter table entries           enable row level security;
alter table results           enable row level security;
alter table rating_snapshots  enable row level security;
alter table scrape_runs       enable row level security;

create policy "public read" on people            for select using (true);
create policy "public read" on championships     for select using (true);
create policy "public read" on events            for select using (true);
create policy "public read" on entries           for select using (true);
create policy "public read" on results           for select using (true);
create policy "public read" on rating_snapshots  for select using (true);
