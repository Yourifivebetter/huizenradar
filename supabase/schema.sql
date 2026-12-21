-- Huizenradar op Supabase. Plak dit geheel in: Dashboard -> SQL Editor -> Run.
-- Alleen ingelogde gebruikers kunnen lezen. Schrijven kan alleen met de service_role-sleutel (sync-script).

create table if not exists public.listings (
  source text not null, ext_id text not null,
  url text, address text, postcode text, city text, province text,
  offer text, ptype text, price integer, living_area integer, plot_area integer,
  rooms integer, bedrooms integer, bathrooms integer, year_built integer, energy text,
  features text[] not null default '{}', image text, description text,
  images text[] not null default '{}', details jsonb not null default '{}'::jsonb,
  prev_price integer, price_changed double precision,
  dkey text, first_seen double precision, last_seen double precision,
  primary key (source, ext_id)
);
create index if not exists i_listings_dkey on public.listings(dkey);
create index if not exists i_listings_offer_price on public.listings(offer, price);

alter table public.listings add column if not exists images text[] not null default '{}';
alter table public.listings add column if not exists details jsonb not null default '{}'::jsonb;
alter table public.listings add column if not exists prev_price integer;
alter table public.listings add column if not exists price_changed double precision;
alter table public.listings enable row level security;
drop policy if exists "ingelogd mag lezen" on public.listings;
create policy "ingelogd mag lezen" on public.listings for select to authenticated using (true);
-- bewust geen insert/update/delete-policies: alleen service_role (omzeilt RLS) mag schrijven

create or replace function public.zoek(p jsonb) returns jsonb
language plpgsql stable security invoker set search_path = public as $$
declare
  pagina int := greatest(coalesce((p->>'pagina')::int, 1), 1);
  per int := 24;
  s text := coalesce(p->>'sorteer', 'nieuw');
  tot int; ruw int; nbronnen int; items jsonb; laatst double precision; perbron jsonb;
begin
  with f as (
    select l.source, l.ext_id, l.dkey, l.price, l.living_area, l.first_seen from listings l where
      (p->>'offer' is null or l.offer = p->>'offer')
      and (p->>'prijs_min' is null or l.price >= (p->>'prijs_min')::numeric)
      and (p->>'prijs_max' is null or l.price <= (p->>'prijs_max')::numeric)
      and (p->>'m2_min' is null or l.living_area >= (p->>'m2_min')::numeric)
      and (p->>'m2_max' is null or l.living_area <= (p->>'m2_max')::numeric)
      and (p->>'perceel_min' is null or l.plot_area >= (p->>'perceel_min')::numeric)
      and (p->>'perceel_max' is null or l.plot_area <= (p->>'perceel_max')::numeric)
      and (p->>'bouw_min' is null or l.year_built >= (p->>'bouw_min')::int)
      and (p->>'bouw_max' is null or l.year_built <= (p->>'bouw_max')::int)
      and (p->>'kamers_min' is null or l.rooms >= (p->>'kamers_min')::int)
      and (p->>'slaap_min' is null or l.bedrooms >= (p->>'slaap_min')::int)
      and (p->>'bad_min' is null or l.bathrooms >= (p->>'bad_min')::int)
      and (not p ? 'type' or l.ptype = any(array(select jsonb_array_elements_text(p->'type'))))
      and (not p ? 'provincie' or l.province = any(array(select jsonb_array_elements_text(p->'provincie'))))
      and (not p ? 'bron' or l.source = any(array(select jsonb_array_elements_text(p->'bron'))))
      and (not p ? 'label' or l.energy = any(array(select jsonb_array_elements_text(p->'label'))))
      and (not p ? 'kenmerk' or l.features @> array(select jsonb_array_elements_text(p->'kenmerk')))
      and (p->>'plaats' is null or l.city ilike '%'||(p->>'plaats')||'%'
           or l.postcode ilike '%'||(p->>'plaats')||'%' or l.address ilike '%'||(p->>'plaats')||'%')
      and (p->>'beschikbaar' is null or not coalesce(l.features && array['verkocht','verkocht onder voorbehoud','onder bod','onder optie'], false))
      and public.in_straal(p, l.lat, l.lon)
      and (p->>'verlaagd' is null or l.prev_price > l.price)
      and (p->>'dagen' is null or l.first_seen >= extract(epoch from now()) - 86400 * (p->>'dagen')::int)
  ), g as (
    -- zelfde woning op meerdere sites = één kaart; dezelfde bron twee keer = twee woningen (bv. nieuwbouw)
    select f.*, case when row_number() over (partition by dkey, source order by ext_id) > 1
                     then dkey||'|'||source||'|'||ext_id else dkey end as gk from f
  ), a as (
    select gk, min(price) as minp, max(living_area) as la, min(first_seen) as fs,
           max(case when ext_id ~ '^[0-9]+$' then ext_id::bigint end) as eid
    from g group by gk
  ), af as (
    select * from a where (not p ? 'favs') or gk = any(array(select jsonb_array_elements_text(p->'favs')))
  ), pg as (
    select gk, minp, fs, row_number() over (order by
        case s when 'prijs_op' then minp end asc nulls last,
        case s when 'prijs_af' then minp end desc nulls last,
        case s when 'm2_af' then la end desc nulls last,
        case s when 'ppm2' then minp::numeric / nullif(la, 0) end asc nulls last,
        fs desc, eid desc nulls last, gk) as rn
    from af
  ), pp as (
    select * from pg where rn > (pagina - 1) * per and rn <= pagina * per
  ), gl as (
    -- alleen de 24 getoonde woningen; zonder omschrijving, kenmerken en alle foto's (lichte lijst)
    select g.gk, g.source, g.url, g.price, g.prev_price, g.price_changed, g.images, g.image,
           (to_jsonb(g) - 'description' - 'details' - 'images' - 'gk') as lj
    from (select g0.gk, l2.* from g g0 join pp p0 on p0.gk = g0.gk join listings l2 on l2.source = g0.source and l2.ext_id = g0.ext_id) g join pp on pp.gk = g.gk
  )
  select (select count(*) from f), (select count(*) from af), (select count(distinct source) from listings),
    (select max(last_seen) from listings),
    (select coalesce(jsonb_object_agg(source, n), '{}') from (select source, count(*) n from listings group by source) x),
    coalesce((select jsonb_agg(it order by rn) from (
      select pp.rn,
        (array_agg(gl.lj order by coalesce(cardinality(gl.images), 0) desc, gl.price nulls last))[1]
        || jsonb_build_object(
             'bronnen', jsonb_agg(jsonb_build_object('bron', gl.source, 'url', gl.url, 'prijs', gl.price) order by gl.price nulls last),
             'prev_price', (array_agg(gl.prev_price order by gl.price nulls last))[1],
             'price_changed', (array_agg(gl.price_changed order by gl.price nulls last))[1],
             'first_seen', pp.fs, 'price', pp.minp, 'dkey', pp.gk,
             'n_images', greatest(max(coalesce(cardinality(gl.images), 0)), case when bool_or(gl.image is not null) then 1 else 0 end),
             'images', case when (array_agg(coalesce(gl.images[1], gl.image) order by coalesce(cardinality(gl.images), 0) desc, gl.price nulls last))[1] is null
                            then '[]'::jsonb
                            else jsonb_build_array((array_agg(coalesce(gl.images[1], gl.image) order by coalesce(cardinality(gl.images), 0) desc, gl.price nulls last))[1]) end
           ) as it
      from pp join gl on gl.gk = pp.gk group by pp.rn, pp.gk, pp.fs, pp.minp) q), '[]'::jsonb)
  into ruw, tot, nbronnen, laatst, perbron, items;
  return jsonb_build_object('totaal', tot, 'ruw', ruw, 'bronnen', nbronnen, 'laatst', laatst, 'per_bron', perbron,
                            'pagina', pagina, 'per', per, 'items', items);
end $$;

-- Eén woning volledig (alle foto's, omschrijving, kenmerken) voor het detailvenster
create or replace function public.woning(k text) returns jsonb
language sql stable security invoker set search_path = public as $$
  with base as (
    select l.*, case when row_number() over (partition by l.dkey, l.source order by l.ext_id) > 1
                     then l.dkey||'|'||l.source||'|'||l.ext_id else l.dkey end as gk
    from listings l
    where l.dkey = split_part(k, '|', 1) || '|' || split_part(k, '|', 2)
  ), r as (select * from base where gk = k)
  select case when not exists (select 1 from r) then null else
    ((select to_jsonb(x) - 'gk' - 'images' - 'details' - 'description'
        from (select * from r order by price nulls last limit 1) x)
     || jsonb_build_object(
          'dkey', k,
          'bronnen', (select jsonb_agg(jsonb_build_object('bron', source, 'url', url, 'prijs', price) order by price nulls last) from r),
          'price', (select min(price) from r),
          'first_seen', (select min(first_seen) from r),
          'description', (select coalesce(description, '') from r order by length(coalesce(description, '')) desc limit 1),
          'details', (select coalesce(jsonb_object_agg(e.key, e.value), '{}'::jsonb) from r, jsonb_each(r.details) e),
          'images', (select coalesce(jsonb_agg(z.x order by z.o), '[]'::jsonb) from (
                       select u.x, min(u.o) as o from (
                         select im as x, row_number() over () as o from (
                           select unnest(ri.images) as im from (
                             select coalesce(nullif(images, '{}'::text[]), case when image is null then '{}'::text[] else array[image] end) as images
                             from r order by coalesce(cardinality(images), 0) desc, price nulls last) ri) q0) u
                       group by u.x) z)
        )) end;
$$;

create or replace function public.facetten() returns jsonb
language sql stable security invoker set search_path = public as $$
  select jsonb_build_object(
    'type',      coalesce((select jsonb_agg(v order by v) from (select distinct ptype v from listings where ptype is not null) t), '[]'),
    'provincie', coalesce((select jsonb_agg(v order by v) from (select distinct province v from listings where province is not null) t), '[]'),
    'bron',      coalesce((select jsonb_agg(v order by v) from (select distinct source v from listings) t), '[]'),
    'label',     coalesce((select jsonb_agg(v order by v) from (select distinct energy v from listings where energy is not null) t), '[]'),
    'kenmerk',   coalesce((select jsonb_agg(v order by v) from (select distinct unnest(features) v from listings) t), '[]'),
    'aanbod',    coalesce((select jsonb_agg(v order by v) from (select distinct offer v from listings where offer is not null) t), '[]'));
$$;

revoke all on function public.zoek(jsonb), public.woning(text), public.facetten() from public, anon;
grant execute on function public.zoek(jsonb), public.woning(text), public.facetten() to authenticated;

-- Rechten op de tabel (nieuwe Supabase-projecten geven API-rollen niet automatisch rechten)
grant select on public.listings to authenticated;
grant select, insert, update, delete on public.listings to service_role;
