# Huizenradar
Start: `python app.py` → http://localhost:8000  (eerste keer vult hij zichzelf met demo-data)
Bronnen aan/uit: `sources.json`. Nieuwe site = nieuw bestand in `sources/` met `fetch(name, cfg)` dat dicts levert (zie `sources/demo.py` voor de velden).
Ververs: knop "Ververs bronnen" of `python app.py --ververs`.
