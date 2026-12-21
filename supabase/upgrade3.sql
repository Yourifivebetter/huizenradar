-- Coördinaten koppelen liep tegen de tijdslimiet aan: meer tijd, en een index op de rijen die nog niets hebben
create index if not exists i_cars_zonder_coord on public.cars (source) where lat is null;
create index if not exists i_listings_zonder_coord on public.listings (source) where lat is null;
alter function public.geo_backfill() set statement_timeout = '280s';

-- Plaatsen van advertenties die nog geen coördinaten hebben en nog niet in de geo-tabel staan
create or replace function public.geo_ontbrekend() returns json language sql stable
set search_path = public set statement_timeout = '60s' as $$
  select coalesce(json_agg(k), '[]'::json) from (
    select k from (select lower(trim(city)) k from cars where lat is null and city <> ''
                   union select lower(trim(city)) from listings where lat is null and city <> '') a
    where not exists (select 1 from geo g where g.key = 'pl:' || k) limit 3000) b
$$;
revoke all on function public.geo_ontbrekend() from public, anon, authenticated;
grant execute on function public.geo_ontbrekend() to service_role;
