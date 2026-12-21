-- Auto's (tweede onderdeel van de site). Uitvoeren in de Supabase SQL-editor, na schema.sql.
create table if not exists public.cars (
  source text not null, ext_id text not null,
  url text, make text, model text, variant text, title text,
  price integer, mileage integer, year integer, month integer,
  fuel text, transmission text, power_kw integer, power_hp integer, engine_cc integer,
  seller_type text, seller_name text, city text, zip text, price_label text,
  images text[] not null default '{}', details jsonb not null default '{}'::jsonb,
  prev_price integer, price_changed double precision,
  first_seen double precision, last_seen double precision,
  primary key (source, ext_id)
);
create index if not exists i_cars_make on public.cars(make, model);
create index if not exists i_cars_price on public.cars(price);
create index if not exists i_cars_seen on public.cars(first_seen);
alter table public.cars enable row level security;
drop policy if exists "ingelogd mag lezen" on public.cars;
create policy "ingelogd mag lezen" on public.cars for select to authenticated using (true);
grant select on public.cars to authenticated;
grant select, insert, update, delete on public.cars to service_role;

create or replace function public.zoek_auto(p jsonb) returns jsonb
language plpgsql stable security invoker set search_path = public as $$
declare
  pagina int := greatest(coalesce((p->>'pagina')::int, 1), 1);
  per int := 24;
  s text := coalesce(p->>'sorteer', 'nieuw');
  tot int; items jsonb; laatst double precision; perbron jsonb;
begin
  with f as (
    select l.source, l.ext_id from cars l where
      (p->>'q' is null or not exists (select 1 from regexp_split_to_table(trim(p->>'q'), '\s+') w
         where w <> '' and not (l.title ilike '%'||w||'%' or l.variant ilike '%'||w||'%' or l.city ilike '%'||w||'%' or (l.make||' '||l.model) ilike '%'||w||'%')))
      and (not (p ? 'merk') or l.make in (select jsonb_array_elements_text(p->'merk')))
      and (not (p ? 'model') or l.model in (select jsonb_array_elements_text(p->'model')))
      and (not (p ? 'brandstof') or l.fuel in (select jsonb_array_elements_text(p->'brandstof')))
      and (not (p ? 'transmissie') or l.transmission in (select jsonb_array_elements_text(p->'transmissie')))
      and (not (p ? 'verkoper') or l.seller_type in (select jsonb_array_elements_text(p->'verkoper')))
      and (p->>'prijs_min' is null or l.price >= (p->>'prijs_min')::int)
      and (p->>'prijs_max' is null or l.price <= (p->>'prijs_max')::int)
      and (p->>'km_max' is null or l.mileage <= (p->>'km_max')::int)
      and (p->>'jaar_min' is null or l.year >= (p->>'jaar_min')::int)
      and (p->>'jaar_max' is null or l.year <= (p->>'jaar_max')::int)
      and (p->>'pk_min' is null or l.power_hp >= (p->>'pk_min')::int)
      and (p->>'goed' is null or l.price_label in ('good-price','top-price','great-price'))
      and public.in_straal(p, l.lat, l.lon)
      and (p->>'verlaagd' is null or l.prev_price > l.price)
      and (p->>'dagen' is null or l.first_seen >= extract(epoch from now()) - 86400 * (p->>'dagen')::int)
      and (not (p ? 'favs') or l.ext_id in (select jsonb_array_elements_text(p->'favs')))
  ), pg as (
    select c.* from f join cars c using (source, ext_id) order by
      case when s = 'nieuw' then first_seen end desc nulls last,
      case when s = 'prijs_op' then price end asc nulls last,
      case when s = 'prijs_af' then price end desc nulls last,
      case when s = 'km_op' then mileage end asc nulls last,
      case when s = 'jaar_af' then year * 100 + coalesce(month, 0) end desc nulls last,
      case when s = 'jaar_op' then year * 100 + coalesce(month, 0) end asc nulls last,
      case when s = 'pk_af' then power_hp end desc nulls last,
      ext_id
    limit per offset (pagina - 1) * per
  )
  select (select count(*) from f),
         coalesce((select jsonb_agg(jsonb_build_object(
           'ext_id', ext_id, 'source', source, 'url', url, 'make', make, 'model', model, 'variant', variant, 'title', title,
           'price', price, 'prev_price', prev_price, 'price_changed', price_changed, 'mileage', mileage, 'year', year, 'month', month,
           'fuel', fuel, 'transmission', transmission, 'power_hp', power_hp, 'power_kw', power_kw, 'seller_type', seller_type,
           'city', city, 'price_label', price_label, 'first_seen', first_seen, 'image', images[1], 'n_images', cardinality(images))) from pg), '[]'::jsonb)
  into tot, items;
  select max(last_seen) into laatst from cars;
  select coalesce(jsonb_object_agg(source, n), '{}'::jsonb) into perbron from (select source, count(*) n from cars group by source) x;
  return jsonb_build_object('totaal', tot, 'laatst', laatst, 'per_bron', perbron, 'pagina', pagina, 'per', per, 'items', items);
end $$;

create or replace function public.auto(k text) returns jsonb
language sql stable security invoker set search_path = public as $$
  select to_jsonb(c) from cars c where c.ext_id = k limit 1
$$;

create or replace function public.facetten_auto(p jsonb default '{}'::jsonb) returns jsonb
language sql stable security invoker set search_path = public as $$
  select jsonb_build_object(
    'merken', coalesce((select jsonb_agg(jsonb_build_object('naam', make, 'n', n) order by make) from (select make, count(*) n from cars where make is not null group by 1) m), '[]'::jsonb),
    'modellen', coalesce((select jsonb_agg(model order by model) from (select distinct model from cars where model is not null
        and (not (p ? 'merk') or make in (select jsonb_array_elements_text(p->'merk')))) x), '[]'::jsonb),
    'brandstof', coalesce((select jsonb_agg(v order by v) from (select distinct fuel v from cars where fuel is not null) x), '[]'::jsonb),
    'transmissie', coalesce((select jsonb_agg(v order by v) from (select distinct transmission v from cars where transmission is not null) x), '[]'::jsonb),
    'verkoper', coalesce((select jsonb_agg(v order by v) from (select distinct seller_type v from cars where seller_type is not null) x), '[]'::jsonb))
$$;

revoke all on function public.zoek_auto(jsonb), public.auto(text), public.facetten_auto(jsonb) from public, anon;
grant execute on function public.zoek_auto(jsonb), public.auto(text), public.facetten_auto(jsonb) to authenticated;
