"""Kopieert de lokale huizen.db naar Supabase (tabel public.listings).
Gebruik:  set SUPABASE_URL=https://xxxx.supabase.co   set SUPABASE_SERVICE_KEY=<service_role-sleutel>
          python sync_supabase.py          (eerst `python app.py --ververs` of de knop gebruikt om lokaal te verversen)
De service_role-sleutel blijft op je pc; zet hem NOOIT in de website of in een bestand dat je deelt."""
import json, os, re, sys, time, requests, db, geo

URL = os.environ.get("SUPABASE_URL", "").rstrip("/"); KEY = os.environ.get("SUPABASE_SERVICE_KEY", "")
if not URL or not KEY: sys.exit("Zet SUPABASE_URL en SUPABASE_SERVICE_KEY (zie SETUP-SUPABASE.md).")
H = {"apikey": KEY, "Authorization": f"Bearer {KEY}", "Content-Type": "application/json"}
COLS = ["source","ext_id","url","address","postcode","city","province","offer","ptype","price","living_area",
        "plot_area","rooms","bedrooms","bathrooms","year_built","energy","features","image","description","images","details","prev_price","price_changed",
        "dkey","first_seen","last_seen"]

def opruimen(tabel, bron, oudste):
    """Verdwenen advertenties in kleine porties wissen: in een keer loopt de database tegen de tijdslimiet aan."""
    if os.environ.get("GEEN_OPRUIMEN"): return      # onvolledige ronde: niets wissen, anders verdwijnt wat niet is opgehaald
    filt = f"source=eq.{bron}&last_seen=lt.{oudste}"
    while True:
        r = requests.get(f"{URL}/rest/v1/{tabel}?select=ext_id&{filt}&limit=100", headers=H, timeout=120)
        if r.status_code >= 300: sys.exit(f"{bron}: opruimen mislukt ({r.status_code}): {r.text[:300]}")
        ids = [x["ext_id"] for x in r.json()]
        if not ids: return
        inlist = ",".join('"' + x.replace('\\', '\\\\').replace('"', '\\"') + '"' for x in ids)
        d = requests.delete(f"{URL}/rest/v1/{tabel}", params={"source": f"eq.{bron}", "last_seen": f"lt.{oudste}", "ext_id": f"in.({inlist})"},
                            headers={**H, "Prefer": "return=representation"}, timeout=120)
        if d.status_code >= 300 or not d.json(): sys.exit(f"{bron}: opruimen mislukt ({d.status_code}): {d.text[:300]}")


INTS = {"price", "living_area", "plot_area", "rooms", "bedrooms", "bathrooms", "year_built", "prev_price",
        "mileage", "year", "month", "power_kw", "power_hp", "engine_cc"}
MISLUKT = []          # een kapotte bron mag de rest van de upload niet tegenhouden; aan het eind wel een foutmelding


def schoon(k, v):
    if k not in INTS or v is None or isinstance(v, int): return v
    try: return round(float(v))
    except (TypeError, ValueError): return None


BLOK = 200            # rijen per verzoek; een grotere blok haalt de tijdslimiet van de database niet


def stuur(tabel, rijen):
    """Voegt toe of werkt bij. Bij een time-out of serverfout: even wachten en met de helft opnieuw. Geeft de laatste
    mislukte respons terug, of None als alles is aangekomen."""
    i, blok, pogingen = 0, BLOK, 0
    while i < len(rijen):
        try:
            r = requests.post(f"{URL}/rest/v1/{tabel}?on_conflict=source,ext_id", headers={**H, "Prefer": "resolution=merge-duplicates,return=minimal"},
                              data=json.dumps(rijen[i:i+blok]), timeout=120)
        except requests.RequestException as ex:
            r = ex
        status = getattr(r, "status_code", 599)
        if status < 300:
            i += blok; pogingen = 0; blok = min(BLOK, blok * 2)
            continue
        pogingen += 1
        if (status < 500 and status != 429) or pogingen > 6:      # een fout in de gegevens wordt niet beter van herhalen
            return r
        blok = max(25, blok // 2)
        time.sleep(5 * pogingen)
    return None


def fout(r):
    return f"({r.status_code}): {r.text[:300]}" if hasattr(r, "status_code") else f": {r!r}"


ALLEEN_AUTO = os.environ.get("ALLEEN_AUTO")          # bv. "viabovag": alleen die autobron synchroniseren, huizen overslaan
db.init()
with db.conn() as c:
    rows = [] if ALLEEN_AUTO else [dict(r) for r in c.execute("SELECT * FROM listings")]
if not rows and not ALLEEN_AUTO and not os.environ.get("ALLEEN"): sys.exit("Lokale database is leeg: ververs eerst de bronnen.")
for r in rows:
    r["features"] = json.loads(r["features"] or "[]"); r["images"] = json.loads(r.get("images") or "[]"); r["details"] = json.loads(r.get("details") or "{}")
by_source = {}
for r in rows: by_source.setdefault(r["source"], []).append(r)

for src, items in by_source.items():
    r = stuur("listings", [{k: schoon(k, x.get(k)) for k in COLS} for x in items])
    if r is not None: print(f"{src}: upload mislukt {fout(r)}"); MISLUKT.append(src); continue     # dan ook niets opruimen
    oldest = min(x["last_seen"] for x in items) - 1
    opruimen("listings", src, oldest)                # verkocht/verdwenen
    print(f"{src}: {len(items)} woningen gesynchroniseerd")


# ---- auto's (tabel public.cars) ----
CARCOLS = ["source","ext_id","url","make","model","variant","title","price","mileage","year","month","fuel","transmission","power_kw","power_hp",
           "engine_cc","seller_type","seller_name","city","zip","price_label","images","details","prev_price","price_changed","first_seen","last_seen"]
with db.conn() as c:
    has = c.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='cars'").fetchone()
    crows = [dict(r) for r in c.execute("SELECT * FROM cars" + (" WHERE source=?" if ALLEEN_AUTO else ""), ((ALLEEN_AUTO,) if ALLEEN_AUTO else ()))] if has else []
if not crows:
    print("auto's: geen lokale auto's, overgeslagen")
else:
    for r in crows:
        r["images"] = json.loads(r.get("images") or "[]"); r["details"] = json.loads(r.get("details") or "{}")
    by = {}
    for r in crows: by.setdefault(r["source"], []).append(r)
    for src, items in by.items():
        r = stuur("cars", [{k: schoon(k, x.get(k)) for k in CARCOLS} for x in items])
        if r is not None: print(f"auto's {src}: upload mislukt {fout(r)}"); MISLUKT.append(src); continue
        oldest = min(x["last_seen"] for x in items) - 1
        opruimen("cars", src, oldest)
        print(f"auto's {src}: {len(items)} gesynchroniseerd")


# ---- verwijderde (verkochte) advertenties ook uit Supabase halen ----
import urllib.parse
RJ = os.path.join(os.path.dirname(os.path.abspath(__file__)), "removed.json")
if os.path.exists(RJ):
    rem = json.load(open(RJ)); tot = 0
    for table, pairs in rem.items():
        bysrc = {}
        for src, ext in pairs: bysrc.setdefault(src, []).append(ext)
        for src, ids in bysrc.items():
            for i in range(0, len(ids), 80):
                inlist = ",".join('"' + x.replace('"', '') + '"' for x in ids[i:i+80])
                d = requests.delete(f"{URL}/rest/v1/{table}?source=eq.{src}&ext_id=in.({urllib.parse.quote(inlist, safe='\",')})", headers=H, timeout=120)
                if d.status_code >= 300: print(f"verwijderen uit {table}/{src} mislukt ({d.status_code}): {d.text[:200]}")
                else: tot += len(ids[i:i+80])
    print(f"verkocht/verdwenen: {tot} advertenties ook uit Supabase verwijderd")


# ---- coordinaten voor de straalfilter ----
def zoek_ontbrekende():
    """Plaatsen die alleen in Supabase voorkomen (bronnen die niet in deze ronde zaten) alsnog opzoeken."""
    r = requests.post(f"{URL}/rest/v1/rpc/geo_ontbrekend", headers=H, data="{}", timeout=120)
    r.raise_for_status()
    nieuw = []
    for plaats in r.json():
        v = geo.lookup(re.sub(r"\s+\(?(ov|gld|nh|zh|nb|lb|ut|fr|gr|dr|fl|zl)\)?$", "", plaats), "woonplaats")
        if v == "fout":
            break
        if v:
            nieuw.append({"key": f"pl:{plaats}", "lat": v[0], "lon": v[1]})
        time.sleep(0.05)
    for i in range(0, len(nieuw), 100):
        requests.post(f"{URL}/rest/v1/geo?on_conflict=key", headers={**H, "Prefer": "resolution=merge-duplicates,return=minimal"},
                      data=json.dumps(nieuw[i:i+100]), timeout=280).raise_for_status()
    print(f"geo: {len(nieuw)} ontbrekende plaatsen gevonden")


GC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "geo_cache.json")
if os.path.exists(GC):
    g = json.load(open(GC, encoding="utf8"))
    grows = [{"key": k, "lat": v[0], "lon": v[1]} for k, v in g.items() if v]
    for i in range(0, len(grows), 1000):
        r = requests.post(f"{URL}/rest/v1/geo?on_conflict=key", headers={**H, "Prefer": "resolution=merge-duplicates,return=minimal"}, data=json.dumps(grows[i:i+1000]), timeout=120)
        if r.status_code >= 300: print(f"geo upload mislukt ({r.status_code}): {r.text[:200]}"); break
    else:
        print(f"geo: {len(grows)} locaties gesynchroniseerd")
        try:
            zoek_ontbrekende()
        except Exception as ex:                 # niet erg: volgende ronde opnieuw
            print(f"ontbrekende plaatsen niet opgezocht: {ex!r}")
        b = requests.post(f"{URL}/rest/v1/rpc/geo_backfill", headers=H, data="{}", timeout=300)      # rijen zonder coördinaten alsnog koppelen
        print("coördinaten gekoppeld" if b.status_code < 300 else f"koppelen mislukt ({b.status_code}): {b.text[:200]}")


# ---- voorberekende cijfers voor de autopagina (totaal, merken, bronnen) verversen: dat maakt de pagina snel ----
def stats_bij(sinds):
    """Bij een 502/504 verbreekt de poort de verbinding, maar rekent de database vaak door: even kijken of het toch gelukt is."""
    for _ in range(12):
        time.sleep(20)
        try:
            r = requests.get(f"{URL}/rest/v1/car_stats?select=laatst:data->laatst&id=eq.1", headers=H, timeout=30)
            if r.status_code < 300 and r.json() and (r.json()[0]["laatst"] or 0) >= sinds:
                return True
        except requests.RequestException:
            pass
    return False


rs = requests.post(f"{URL}/rest/v1/rpc/refresh_car_stats", headers=H, data="{}", timeout=300)
gelukt = rs.status_code < 300 or (rs.status_code in (502, 504) and crows and stats_bij(max(x["last_seen"] for x in crows) - 1))
print("autostatistieken ververst" if gelukt else f"statistieken verversen mislukt ({rs.status_code}): {rs.text[:200]}")
if MISLUKT: sys.exit("Upload mislukt voor: " + ", ".join(MISLUKT))
