-- Upgrade 5: rijen die niet veranderd zijn niet opnieuw wegschrijven. De nachtrun uploadt alles; zonder deze rem
-- wordt elke rij herschreven en groeit de database hard (lege ruimte in tabel en indexen).
-- cars heeft een berekende kolom (zoek) die in een "before update"-trigger nog leeg is; daarom een eigen functie.
create or replace function public.zelfde_overslaan() returns trigger language plpgsql set search_path = public as $f$
begin
  if to_jsonb(new) - 'zoek' = to_jsonb(old) - 'zoek' then return null; end if;
  return new;
end $f$;
create or replace trigger z_zelfde_overslaan before update on public.cars
  for each row execute function public.zelfde_overslaan();
create or replace trigger z_zelfde_overslaan before update on public.listings
  for each row execute function suppress_redundant_updates_trigger();
