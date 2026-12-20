"""Kopieert de lokale huizen.db naar Supabase (tabel public.listings).
Gebruik:  set SUPABASE_URL=https://xxxx.supabase.co   set SUPABASE_SERVICE_KEY=<service_role-sleutel>
          python sync_supabase.py          (eerst `python app.py --ververs` of de knop gebruikt om lokaal te verversen)
De service_role-sleutel blijft op je pc; zet hem NOOIT in de website of in een bestand dat je deelt."""
import json, os, sys, requests, db

URL = os.environ.get("SUPABASE_URL", "").rstrip("/"); KEY = os.environ.get("SUPABASE_SERVICE_KEY", "")
if not URL or not KEY: sys.exit("Zet SUPABASE_URL en SUPABASE_SERVICE_KEY (zie SETUP-SUPABASE.md).")
H = {"apikey": KEY, "Authorization": f"Bearer {KEY}", "Content-Type": "application/json"}
COLS = ["source","ext_id","url","address","postcode","city","province","offer","ptype","price","living_area",
        "plot_area","rooms","bedrooms","bathrooms","year_built","energy","features","image","description","images","details","prev_price","price_changed",
        "dkey","first_seen","last_seen"]

db.init()
with db.conn() as c:
    rows = [dict(r) for r in c.execute("SELECT * FROM listings")]
if not rows: sys.exit("Lokale database is leeg: ververs eerst de bronnen.")
for r in rows:
    r["features"] = json.loads(r["features"] or "[]"); r["images"] = json.loads(r.get("images") or "[]"); r["details"] = json.loads(r.get("details") or "{}")
by_source = {}
for r in rows: by_source.setdefault(r["source"], []).append(r)

for src, items in by_source.items():
    for i in range(0, len(items), 500):
        chunk = [{k: x.get(k) for k in COLS} for x in items[i:i+500]]
        r = requests.post(f"{URL}/rest/v1/listings?on_conflict=source,ext_id", headers={**H, "Prefer": "resolution=merge-duplicates,return=minimal"},
                          data=json.dumps(chunk), timeout=120)
        if r.status_code >= 300: sys.exit(f"{src}: upload mislukt ({r.status_code}): {r.text[:300]}")
    oldest = min(x["last_seen"] for x in items) - 1
    d = requests.delete(f"{URL}/rest/v1/listings?source=eq.{src}&last_seen=lt.{oldest}", headers=H, timeout=120)  # verkocht/verdwenen
    if d.status_code >= 300: sys.exit(f"{src}: opruimen mislukt ({d.status_code}): {d.text[:300]}")
    print(f"{src}: {len(items)} woningen gesynchroniseerd")
