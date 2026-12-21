-- Bij de vernieuwde website (21-12-2026). Uitgevoerd in de Supabase SQL-editor. Veilig om opnieuw te draaien.
-- 1. huizen: filter 'beschikbaar' (verberg verkocht / onder voorbehoud / onder bod / onder optie)
-- 2. auto's: 'goede prijs' telt ook 'top-price' mee (AutoScout24 gebruikt die naam)
do $do$
declare d text;
begin
  d := pg_get_functiondef('public.zoek(jsonb)'::regprocedure);
  if position('beschikbaar' in d) = 0 then
    if position('and public.in_straal(p, l.lat, l.lon)' in d) = 0 then raise exception 'zoek: ankerpunt niet gevonden'; end if;
    execute replace(d, 'and public.in_straal(p, l.lat, l.lon)',
      'and (p->>''beschikbaar'' is null or not coalesce(l.features && array[''verkocht'',''verkocht onder voorbehoud'',''onder bod'',''onder optie''], false))
      and public.in_straal(p, l.lat, l.lon)');
  end if;
  d := pg_get_functiondef('public.zoek_auto(jsonb)'::regprocedure);
  if position('top-price' in d) = 0 then
    if position('''good-price''' in d) = 0 then raise exception 'zoek_auto: ankerpunt niet gevonden'; end if;
    execute replace(d, '''good-price''', '''good-price'',''top-price''');
  end if;
end $do$;
