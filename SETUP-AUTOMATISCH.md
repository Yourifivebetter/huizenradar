# Automatisch bijwerken

## In de cloud (nu actief)
GitHub Actions draait elke nacht om 03:00 UTC (04:00/05:00 Nederlandse tijd) de workflow `Dagelijks bijwerken`
in de repository `Yourifivebetter/huizenradar` (publiek gemaakt zodat de Actions-minuten onbeperkt gratis zijn; er staan geen geheimen in, de Supabase-sleutel zit alleen in GitHub Secrets):
1. stand terugzetten uit Supabase (`restore_from_supabase.py`), zodat "Nieuw" en prijsverlagingen kloppen
2. bronnen ophalen (`python app.py --ververs`, max. 100 minuten)
3. auto's ophalen (`python app.py --auto`: AutoScout24, Marktplaats, ViaBOVAG)
4. verkochte/verdwenen advertenties verwijderen (`verify_gone.py`: opent de advertentie, 404/410 of doorverwijzing = weg)
5. uploaden naar Supabase (`sync_supabase.py`, verwijdert de verkochte ook daar)

Een volledige ViaBOVAG-ronde (alle ~135.000 auto's) start je met de workflow `ViaBOVAG volledig ophalen`.

De geheime sleutel staat alleen als GitHub-geheim `SUPABASE_SERVICE_KEY` (Settings > Secrets and variables > Actions).
Handmatig starten: repository > Actions > Dagelijks bijwerken > Run workflow.
Voortgang en fouten per bron staan in het log van de stap "Bronnen ophalen".

## Op je pc (reserve)
`daily.ps1` doet hetzelfde lokaal en vraagt om je sleutel (verschijnt niet op het scherm):
```
powershell -NoProfile -ExecutionPolicy Bypass -File C:\Users\PC\Desktop\huizenradar\daily.ps1
```

## De website (map `web/`)
Na een wijziging: `python make_web.py`, daarna op Netlify zetten.
