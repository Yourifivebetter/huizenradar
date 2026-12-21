-- Bewaking per bron en prijsvergelijking. Uitgevoerd in de Supabase SQL-editor; veilig om opnieuw te draaien.

create table if not exists public.bron_meting (bron text primary key, tijd bigint, opgehaald int, normaal int, missers int, melding text);
alter table public.bron_meting enable row level security;          -- geen policies: alleen de service-sleutel
revoke all on public.bron_meting from anon, authenticated;
grant all on public.bron_meting to service_role;

-- advertenties zonder bruikbare inhoud (verkocht/verhuurd): 14 dagen niet opnieuw ophalen
create table if not exists public.bron_leeg (bron text, ext_id text, tijd bigint, primary key (bron, ext_id));
alter table public.bron_leeg enable row level security;          -- geen policies: alleen de service-sleutel
revoke all on public.bron_leeg from anon, authenticated;
grant all on public.bron_leeg to service_role;

create or replace function public.bron_status() returns jsonb language sql stable security definer set search_path = public as $f$
  select jsonb_build_object('db', pg_database_size(current_database()), 'bronnen',
    coalesce((select jsonb_agg(x) from (
      select 'huizen' as soort, source as bron, count(*) as n, max(last_seen) as laatst from listings group by source
      union all select 'auto', source, count(*), max(last_seen) from cars group by source) x), '[]'::jsonb),
    'meldingen', coalesce((select jsonb_agg(jsonb_build_object('bron', bron, 'melding', melding)) from bron_meting where melding is not null), '[]'::jsonb))
$f$;
revoke all on function public.bron_status() from public, anon;
grant execute on function public.bron_status() to authenticated;

alter table public.cars add column if not exists marktprijs int, add column if not exists markt_n int;
alter table public.listings add column if not exists marktprijs int, add column if not exists markt_n int;

create or replace function public.markeer_markt() returns void language plpgsql set search_path = public as $f$
begin
  -- auto's: zelfde merk, model, bouwjaar, brandstof, kilometerklasse en vermogensklasse
  with basis as (
    select source, ext_id, price, lower(make) m, lower(model) md, year y, fuel f,
      (mileage >= 15000)::int + (mileage >= 50000)::int + (mileage >= 100000)::int + (mileage >= 150000)::int + (mileage >= 250000)::int as km,
      round(coalesce(power_hp, 0) / 25.0) as pk
    from cars where not dubbel and price >= 500 and make is not null and model is not null and year is not null and mileage is not null
  ), groep as (
    select m, md, y, f, km, pk, count(*) n, round(percentile_cont(0.5) within group (order by price) / 250) * 250 as med
    from basis group by m, md, y, f, km, pk having count(*) >= 8
  ), doel as (
    select c.source, c.ext_id, g.med::int as med, g.n::int as n
    from cars c
    left join basis b on b.source = c.source and b.ext_id = c.ext_id
    left join groep g on g.m = b.m and g.md = b.md and g.y = b.y and g.f is not distinct from b.f and g.km = b.km and g.pk = b.pk
  )
  update cars c set marktprijs = d.med, markt_n = d.n from doel d
  where c.source = d.source and c.ext_id = d.ext_id and c.marktprijs is distinct from d.med;

  -- huizen: prijs per m² van hetzelfde soort woning in dezelfde plaats
  with basis as (
    select source, ext_id, price, living_area a, lower(city) stad, offer, coalesce(ptype ilike '%appartement%', false) app
    from listings where price > 0 and living_area between 20 and 1000 and city is not null
  ), groep as (
    select stad, offer, app, count(*) n, percentile_cont(0.5) within group (order by price::float / a) as m2
    from basis group by stad, offer, app having count(*) >= 8
  ), doel as (
    select l.source, l.ext_id, g.n::int as n,
      (round(g.m2 * b.a / case when b.offer = 'huur' then 25 else 1000 end) * case when b.offer = 'huur' then 25 else 1000 end)::int as med
    from listings l
    left join basis b on b.source = l.source and b.ext_id = l.ext_id
    left join groep g on g.stad = b.stad and g.offer = b.offer and g.app = b.app
  )
  update listings l set marktprijs = d.med, markt_n = d.n from doel d
  where l.source = d.source and l.ext_id = d.ext_id and l.marktprijs is distinct from d.med;
end $f$;
revoke all on function public.markeer_markt() from public, anon, authenticated;
grant execute on function public.markeer_markt() to service_role;

-- verversen rekent nu ook de prijsvergelijking uit
do $do$
declare d text := pg_get_functiondef('public.refresh_car_stats()'::regprocedure);
begin
  if position('markeer_markt' in d) > 0 then return; end if;
  if position('perform markeer_dubbel();' in d) = 0 then raise exception 'refresh_car_stats: ankerpunt niet gevonden'; end if;
  execute replace(d, 'perform markeer_dubbel();', 'perform markeer_dubbel(); perform markeer_markt();');
end $do$;
alter function public.refresh_car_stats() set statement_timeout = '280s';

-- de autolijst geeft de vergelijking mee
do $do$
declare d text := pg_get_functiondef('public.zoek_auto(jsonb)'::regprocedure);
begin
  if position('marktprijs' in d) > 0 then return; end if;
  if position('''''sites'''', sites' in d) = 0 or position('''sites'', sites' in d) = 0 then raise exception 'zoek_auto: ankerpunt niet gevonden'; end if;
  d := replace(d, '''''sites'''', sites', '''''sites'''', sites, ''''marktprijs'''', marktprijs, ''''markt_n'''', markt_n');
  d := replace(d, '''sites'', sites', '''sites'', sites, ''marktprijs'', marktprijs, ''markt_n'', markt_n');
  execute d;
end $do$;

select public.refresh_car_stats();
