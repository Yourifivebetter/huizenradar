# Automatisch bijwerken en uploaden

Er zijn twee soorten updates, met elk een eigen route:

## 1. Woningen (data): elke dag
`daily.ps1` haalt alle bronnen op en uploadt ze naar Supabase.

Handmatig draaien:
```
powershell -NoProfile -ExecutionPolicy Bypass -File C:\Users\PC\Desktop\huizenradar\daily.ps1
```
Het script vraagt om je secret key (verschijnt niet op het scherm), tenzij de omgevingsvariabele
`SUPABASE_SERVICE_KEY` al gezet is. Resultaat komt in `daily.log`.

**Volledig automatisch** kan alleen als de secret key op deze pc staat opgeslagen. Dat is een bewuste keuze:
- Zet hem als gebruikersvariabele: `setx SUPABASE_SERVICE_KEY "sb_secret_..."` (alleen jouw Windows-account kan hem lezen,
  maar hij staat wel leesbaar in het register).
- Plan dan een dagtaak: `schtasks /Create /SC DAILY /ST 07:00 /TN Huizenradar /TR "powershell -NoProfile -ExecutionPolicy Bypass -File C:\Users\PC\Desktop\huizenradar\daily.ps1"`
- De pc moet op dat moment aan staan.

Zonder opgeslagen sleutel blijft het handmatig: één opdracht, één plak, klaar.

## 2. De website (de map `web/`)
Elke keer dat de weergave verandert, wordt `web/index.html` opnieuw gemaakt met `python make_web.py` en
daarna op Netlify gezet. Dat doet Claude voor je via de browser-extensie zodra een update klaar is.
