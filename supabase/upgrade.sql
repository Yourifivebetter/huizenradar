-- Verbeteringen 22-12-2026: dubbele auto's, bronfilter, prijsverloop, favorieten per account, bronoverzicht.
-- Uitgevoerd in de Supabase SQL-editor. Veilig om opnieuw te draaien.

alter table public.cars add column if not exists dubbel boolean not null default false, add column if not exists sites smallint not null default 1,
  add column if not exists prijzen jsonb not null default '[]'::jsonb;
alter table public.listings add column if not exists prijzen jsonb not null default '[]'::jsonb;

-- prijsverloop: elke oude prijs bewaren zodra de prijs verandert
create or replace function public.prijs_bewaren() returns trigger language plpgsql set search_path = public as $f$
begin
  if old.price is not null and new.price is not null and new.price <> old.price and jsonb_array_length(old.prijzen) < 30 then
    new.prijzen := old.prijzen || jsonb_build_array(jsonb_build_object('t', floor(extract(epoch from now())), 'p', old.price));
  end if;
  return new;
end $f$;
drop trigger if exists prijs_cars on public.cars;
create trigger prijs_cars before update of price on public.cars for each row execute function public.prijs_bewaren();
drop trigger if exists prijs_listings on public.listings;
create trigger prijs_listings before update of price on public.listings for each row execute function public.prijs_bewaren();

-- dubbele auto's: zelfde merk, bouwjaar, kilometerstand en prijs op verschillende sites
create index if not exists i_cars_dubbel on public.cars(price, mileage, year);
create or replace function public.markeer_dubbel() returns void language plpgsql set search_path = public as $f$
begin
  with k as (
    select source, ext_id, row_number() over w as rn, min(source) over g as a, max(source) over g as z
    from cars where mileage > 1000 and price is not null and make is not null and year is not null
    window g as (partition by lower(make), year, mileage, price),
           w as (partition by lower(make), year, mileage, price order by coalesce(cardinality(images), 0) desc, source, ext_id)
  )
  update cars c set dubbel = (k.a <> k.z and k.rn > 1), sites = case when k.a <> k.z and k.rn = 1 then 2 else 1 end
  from k where c.source = k.source and c.ext_id = k.ext_id
    and (c.dubbel, c.sites::int) is distinct from ((k.a <> k.z and k.rn > 1), case when k.a <> k.z and k.rn = 1 then 2 else 1 end);
  update cars set dubbel = false, sites = 1 where (dubbel or sites > 1) and not coalesce(mileage > 1000 and price is not null and make is not null and year is not null, false);
end $f$;

create or replace function public.refresh_car_stats() returns void language plpgsql set search_path = public as $f$
begin
  perform markeer_dubbel();
  insert into car_stats(id, data) values (1, jsonb_build_object(
    'totaal', (select count(*) from cars where not dubbel),
    'laatst', (select max(last_seen) from cars),
    'per_bron', (select coalesce(jsonb_object_agg(source, n), '{}'::jsonb) from (select source, count(*) n from cars group by source) x),
    'bron', coalesce((select jsonb_agg(v order by v) from (select distinct source v from cars) x), '[]'::jsonb),
    'merken', coalesce((select jsonb_agg(jsonb_build_object('naam', make, 'n', n) order by make) from (select make, count(*) n from cars where make is not null and not dubbel group by 1) m), '[]'::jsonb),
    'modellen', coalesce((select jsonb_agg(model order by model) from (select distinct model from cars where model is not null) x), '[]'::jsonb),
    'brandstof', coalesce((select jsonb_agg(v order by v) from (select distinct fuel v from cars where fuel is not null) x), '[]'::jsonb),
    'transmissie', coalesce((select jsonb_agg(v order by v) from (select distinct transmission v from cars where transmission is not null) x), '[]'::jsonb),
    'verkoper', coalesce((select jsonb_agg(v order by v) from (select distinct seller_type v from cars where seller_type is not null) x), '[]'::jsonb)))
  on conflict (id) do update set data = excluded.data;
end $f$;

create or replace function public.auto(k text) returns jsonb language sql stable set search_path = public as $f$
  select to_jsonb(c) || jsonb_build_object('ook', case when c.dubbel or c.sites > 1 then coalesce((
      select jsonb_agg(jsonb_build_object('source', o.source, 'url', o.url)) from cars o
      where o.price = c.price and o.mileage = c.mileage and o.year = c.year and lower(o.make) = lower(c.make) and o.source <> c.source), '[]'::jsonb) else '[]'::jsonb end)
  from cars c where c.ext_id = k limit 1
$f$;

-- zoek_auto: dubbele verbergen (behalve bij favorieten of een bronfilter), filteren op bron
do $do$
declare d text;
  procedure_ontbreekt text := 'zoek_auto: ankerpunt niet gevonden';
begin
  d := pg_get_functiondef('public.zoek_auto(jsonb)'::regprocedure);
  if position('dubbel' in d) > 0 then return; end if;
  if position('''dagen'',''favs''' in d) = 0 or position('from (select * from cars order by %s' in d) = 0 or position('and public.in_straal(p, l.lat, l.lon)' in d) = 0
     or position('''''n_images'''', cardinality(images)' in d) = 0 or position('''n_images'', cardinality(images)' in d) = 0 then
    raise exception '%', procedure_ontbreekt;
  end if;
  d := replace(d, '''dagen'',''favs''', '''dagen'',''favs'',''bron''');
  d := replace(d, 'from (select * from cars order by %s', 'from (select * from cars where not dubbel order by %s');
  d := replace(d, '''''n_images'''', cardinality(images)', '''''n_images'''', cardinality(images), ''''sites'''', sites');
  d := replace(d, '''n_images'', cardinality(images)', '''n_images'', cardinality(images), ''sites'', sites');
  d := replace(d, 'and public.in_straal(p, l.lat, l.lon)',
    'and (p ? ''favs'' or p ? ''bron'' or not l.dubbel) and (not (p ? ''bron'') or l.source in (select jsonb_array_elements_text(p->''bron'')))
      and public.in_straal(p, l.lat, l.lon)');
  execute d;
end $do$;

-- favorieten en bewaarde zoekopdrachten per account
create table if not exists public.voorkeuren (
  user_id uuid not null default auth.uid() references auth.users(id) on delete cascade,
  naam text not null check (naam in ('favs', 'carfavs', 'zr_bewaard_huizen', 'zr_bewaard_auto')),
  waarde jsonb not null check (pg_column_size(waarde) < 200000),
  primary key (user_id, naam)
);
alter table public.voorkeuren enable row level security;
drop policy if exists "eigen voorkeuren" on public.voorkeuren;
create policy "eigen voorkeuren" on public.voorkeuren for all to authenticated using (user_id = auth.uid()) with check (user_id = auth.uid());
revoke all on public.voorkeuren from anon;
grant select, insert, update, delete on public.voorkeuren to authenticated;

-- overzicht per bron en databasegrootte
create or replace function public.bron_status() returns jsonb language sql stable set search_path = public as $f$
  select jsonb_build_object('db', pg_database_size(current_database()), 'bronnen',
    coalesce((select jsonb_agg(x) from (
      select 'huizen' as soort, source as bron, count(*) as n, max(last_seen) as laatst from listings group by source
      union all select 'auto', source, count(*), max(last_seen) from cars group by source) x), '[]'::jsonb))
$f$;
revoke all on function public.bron_status(), public.markeer_dubbel(), public.prijs_bewaren() from public, anon;
grant execute on function public.bron_status() to authenticated;
grant execute on function public.markeer_dubbel(), public.refresh_car_stats() to service_role;

-- verversen mag bij de nachtelijke synchronisatie langer duren dan 8 seconden
alter function public.refresh_car_stats() set statement_timeout = '120s';
-- index voor filteren met de dubbelcontrole erbij (vervangt i_cars_cover)
create index if not exists i_cars_cover2 on public.cars (make, model, fuel, transmission, seller_type, price, mileage, year, power_hp, price_label, lat, lon)
  include (source, ext_id, first_seen, month, prev_price, dubbel);
drop index if exists public.i_cars_cover;

select public.refresh_car_stats();
