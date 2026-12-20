# Huizenradar op Supabase (besloten, met inlog)

1. **Project**: maak op supabase.com een gratis project.
2. **Database**: Dashboard → SQL Editor → plak `supabase/schema.sql` → Run.
3. **Alleen jij**: Authentication → Users → *Add user* (jouw e-mail + wachtwoord, "Auto confirm").
   Authentication → Sign In / Providers → zet **Allow new users to sign up** UIT. Anders kan iedereen een account maken.
4. **Sleutels**: Project Settings → API. Zet `web/config.js` op de Project URL + **anon**-sleutel.
5. **Data uploaden** (PowerShell, in deze map; de service_role-sleutel staat ook op die API-pagina, deel hem met niemand):
   ```
   $env:SUPABASE_URL="https://xxxx.supabase.co"; $env:SUPABASE_SERVICE_KEY="<service_role>"
   python sync_supabase.py
   ```
   Herhaal na elke verversing (of plan het in Taakplanner).
6. **Website**: de map `web/` is een statische site. Supabase Storage serveert geen HTML als webpagina,
   dus zet `web/` op een statische host (Cloudflare Pages, Netlify of GitHub Pages) of test lokaal: `python -m http.server 9000 -d web`.
   Voeg die URL toe bij Authentication → URL Configuration → Site URL.
