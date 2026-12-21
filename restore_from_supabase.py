"""Zet de woningen uit Supabase terug in een lege lokale huizen.db (voor de cloud-run, die elke keer met een schone machine begint).
Zo blijven first_seen, vorige prijzen en eerder gevonden woningen behouden. Leest SUPABASE_URL en SUPABASE_SERVICE_KEY uit de omgeving."""
import json, os, sys, requests, db

URL = os.environ.get("SUPABASE_URL", "").rstrip("/"); KEY = os.environ.get("SUPABASE_SERVICE_KEY", "")
if not URL or not KEY: sys.exit("SUPABASE_URL / SUPABASE_SERVICE_KEY ontbreken")
H = {"apikey": KEY, "Authorization": f"Bearer {KEY}"}
COLS = ["source","ext_id","url","address","postcode","city","province","offer","ptype","price","living_area","plot_area","rooms","bedrooms",
        "bathrooms","year_built","energy","features","image","description","images","details","prev_price","price_changed","dkey","first_seen","last_seen"]
db.init(); n = 0
ALLEEN = os.environ.get("ALLEEN")            # bv. "era,wensink": alleen deze bronnen terugzetten (voor de run met extra bronnen)
BRON = f"&source=in.({ALLEEN})" if ALLEEN else ""
while True:
    r = requests.get(f"{URL}/rest/v1/listings?select=*&order=source,ext_id&limit=500&offset={n}{BRON}", headers=H, timeout=120)
    if r.status_code != 200: sys.exit(f"Terugzetten mislukt ({r.status_code}): {r.text[:200]}")
    rows = r.json()
    if not rows: break
    with db.conn() as c:
        for x in rows:
            for k in ("features", "images", "details"): x[k] = json.dumps(x.get(k) if x.get(k) is not None else ([] if k != "details" else {}), ensure_ascii=False)
            c.execute(f"INSERT OR REPLACE INTO listings({','.join(COLS)}) VALUES({','.join('?'*len(COLS))})", [x.get(k) for k in COLS])
    n += len(rows)
print(f"{n} woningen teruggezet uit Supabase")
if n == 0 and not ALLEEN: sys.exit("Supabase gaf 0 woningen terug: stop (niet verder met een lege database)")

# ---- auto's ----
import cars
cars.init(); m = 0; last = None
CC = cars.COLS
while True:
    flt = "" if not last else '&or=(source.gt."%s",and(source.eq."%s",ext_id.gt."%s"))' % (last[0], last[0], last[1].replace('"', ""))   # keyset-paginering: blijft snel bij 100.000+ rijen
    r = requests.get(f"{URL}/rest/v1/cars?select={','.join(CC)}&order=source,ext_id&limit=1000{flt}{BRON}", headers=H, timeout=180)
    if r.status_code not in (200, 404) and last:             # keyset werkt niet: terugvallen op offset-paginering
        r = requests.get(f"{URL}/rest/v1/cars?select={','.join(CC)}&order=source,ext_id&limit=1000&offset={m}{BRON}", headers=H, timeout=300)
    if r.status_code == 404 or (r.status_code == 400 and "cars" in r.text): print("auto's: tabel bestaat nog niet, overgeslagen"); break
    if r.status_code != 200: sys.exit(f"Auto's terugzetten mislukt ({r.status_code}): {r.text[:200]}")
    rows = r.json()
    if not rows: break
    with db.conn() as c:
        for x in rows:
            for k in ("images", "details"): x[k] = json.dumps(x.get(k) if x.get(k) is not None else ([] if k == "images" else {}), ensure_ascii=False)
            c.execute(f"INSERT OR REPLACE INTO cars({','.join(CC)}) VALUES({','.join('?'*len(CC))})", [x.get(k) for k in CC])
    m += len(rows); last = (rows[-1]["source"], rows[-1]["ext_id"])
print(f"{m} auto's teruggezet uit Supabase")
