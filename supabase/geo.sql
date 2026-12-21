-- Straalfilter: coordinaten per 4-cijferige postcode / plaatsnaam
create table if not exists public.geo(key text primary key, lat double precision, lon double precision);
alter table public.geo enable row level security;
drop policy if exists geo_lezen on public.geo;
create policy geo_lezen on public.geo for select to authenticated using (true);
grant select on public.geo to authenticated; grant all on public.geo to service_role;
create or replace function public.in_straal(p jsonb, pc text, city text) returns boolean
language sql stable security invoker set search_path = public as $f$
  select p->>'lat' is null or coalesce((
    select 12742*asin(sqrt(least(1, sin(radians(g.lat-(p->>'lat')::float8)/2)^2
           + cos(radians((p->>'lat')::float8))*cos(radians(g.lat))*sin(radians(g.lon-(p->>'lon')::float8)/2)^2))) <= (p->>'straal')::float8
    from geo g where g.key in ('pc:'||left(coalesce(pc,''),4), 'pl:'||lower(trim(coalesce(city,'')))) order by g.key limit 1), false)
$f$;
revoke all on function public.in_straal(jsonb,text,text) from public, anon;
grant execute on function public.in_straal(jsonb,text,text) to authenticated;

-- Coordinaten per rij (snel filteren): kolommen lat/lon, gevuld door triggers uit de geo-tabel
alter table public.cars add column if not exists lat float8, add column if not exists lon float8;
alter table public.listings add column if not exists lat float8, add column if not exists lon float8;
create or replace function public.in_straal(p jsonb, la float8, lo float8) returns boolean
language sql immutable parallel safe set search_path = public as $f$
  select p->>'lat' is null or (la is not null and 12742*asin(sqrt(least(1, sin(radians(la-(p->>'lat')::float8)/2)^2
    + cos(radians((p->>'lat')::float8))*cos(radians(la))*sin(radians(lo-(p->>'lon')::float8)/2)^2))) <= (p->>'straal')::float8)
$f$;
-- geo_backfill() koppelt rijen zonder coördinaten (aangeroepen door sync_supabase.py)
-- (triggers coords_cars / coords_listings / geo_nieuw en de backfill zijn in de SQL-editor uitgevoerd; zie git-geschiedenis)
