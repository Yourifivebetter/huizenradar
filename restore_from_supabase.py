"""Zet de woningen uit Supabase terug in een lege lokale huizen.db (voor de cloud-run, die elke keer met een schone machine begint).
Zo blijven first_seen, vorige prijzen en eerder gevonden woningen behouden. Leest SUPABASE_URL en SUPABASE_SERVICE_KEY uit de omgeving."""
import json, os, sys, requests, db

URL = os.environ.get("SUPABASE_URL", "").rstrip("/"); KEY = os.environ.get("SUPABASE_SERVICE_KEY", "")
if not URL or not KEY: sys.exit("SUPABASE_URL / SUPABASE_SERVICE_KEY ontbreken")
H = {"apikey": KEY, "Authorization": f"Bearer {KEY}"}
COLS = ["source","ext_id","url","address","postcode","city","province","offer","ptype","price","living_area","plot_area","rooms","bedrooms",
        "bathrooms","year_built","energy","features","image","description","images","details","prev_price","price_changed","dkey","first_seen","last_seen"]
db.init(); n = 0
while True:
    r = requests.get(f"{URL}/rest/v1/listings?select=*&order=source,ext_id&limit=500&offset={n}", headers=H, timeout=120)
    if r.status_code != 200: sys.exit(f"Terugzetten mislukt ({r.status_code}): {r.text[:200]}")
    rows = r.json()
    if not rows: break
    with db.conn() as c:
        for x in rows:
            for k in ("features", "images", "details"): x[k] = json.dumps(x.get(k) if x.get(k) is not None else ([] if k != "details" else {}), ensure_ascii=False)
            c.execute(f"INSERT OR REPLACE INTO listings({','.join(COLS)}) VALUES({','.join('?'*len(COLS))})", [x.get(k) for k in COLS])
    n += len(rows)
print(f"{n} woningen teruggezet uit Supabase")
if n == 0: sys.exit("Supabase gaf 0 woningen terug: stop (niet verder met een lege database)")

# ---- auto's ----
import cars
cars.init(); m = 0
CC = cars.COLS
while True:
    r = requests.get(f"{URL}/rest/v1/cars?select=*&order=source,ext_id&limit=500&offset={m}", headers=H, timeout=120)
    if r.status_code == 404 or (r.status_code == 400 and "cars" in r.text): print("auto's: tabel bestaat nog niet, overgeslagen"); break
    if r.status_code != 200: sys.exit(f"Auto's terugzetten mislukt ({r.status_code}): {r.text[:200]}")
    rows = r.json()
    if not rows: break
    with db.conn() as c:
        for x in rows:
            for k in ("images", "details"): x[k] = json.dumps(x.get(k) if x.get(k) is not None else ([] if k == "images" else {}), ensure_ascii=False)
            c.execute(f"INSERT OR REPLACE INTO cars({','.join(CC)}) VALUES({','.join('?'*len(CC))})", [x.get(k) for k in CC])
    m += len(rows)
print(f"{m} auto's teruggezet uit Supabase")
