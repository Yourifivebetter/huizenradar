"""Coördinaten voor de straalfilter: 4-cijferige postcodes en plaatsnamen via PDOK Locatieserver (open data, geen sleutel).
Cache in geo_cache.json: {"pc:1011": [lat, lon], "pl:amsterdam": [lat, lon]}. Huizen/auto's zelf krijgen geen coördinaten:
de zoekfunctie zoekt de coördinaten op via postcode (anders plaatsnaam)."""
import json, math, os, re, sys, time, requests
import db, cars

CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "geo_cache.json")
API = "https://api.pdok.nl/bzk/locatieserver/search/v3_1/free"
_mem = None
NLPC = re.compile(r"^\d{4}(\s?[A-Za-z]{2})?$").match      # 52538 (Duits) is geen Nederlandse postcode

def load():
    global _mem
    if _mem is None:
        try: _mem = json.load(open(CACHE, encoding="utf8"))
        except Exception: _mem = {}
    return _mem

def save(): json.dump(load(), open(CACHE, "w", encoding="utf8"), separators=(",", ":"), sort_keys=True)

def lookup(q, typ):
    for i in range(3):
        try:
            r = requests.get(API, params={"q": q, "fq": f"type:{typ}", "rows": 1, "fl": "centroide_ll"}, timeout=20)
            if r.status_code == 200:
                d = r.json()["response"]["docs"]
                if not d: return None
                lon, lat = map(float, re.findall(r"[-\d.]+", d[0]["centroide_ll"]))
                return [round(lat, 4), round(lon, 4)]
        except Exception: pass
        time.sleep(2 * (i + 1))
    return "fout"

def distance(a, b):
    p = math.pi / 180
    h = math.sin((b[0]-a[0])*p/2)**2 + math.cos(a[0]*p)*math.cos(b[0]*p)*math.sin((b[1]-a[1])*p/2)**2
    return 12742 * math.asin(math.sqrt(min(1, h)))

def key_for(pc, city):
    g = load()
    for k in ((f"pc:{pc[:4]}" if NLPC(pc or "") else None), (f"pl:{city.strip().lower()}" if city else None)):
        if k and g.get(k): return k
    return None

def in_radius(lat, lon, km, pc, city):
    """SQLite-functie voor de lokale zoekopdracht."""
    k = key_for(pc, city)
    return 1 if k and distance((lat, lon), load()[k]) <= km else 0

def fill():
    g = load(); todo = {}
    with db.conn() as c:
        rows = [tuple(r) for r in c.execute("SELECT DISTINCT substr(postcode,1,4), lower(trim(city)) FROM listings")]
        try: rows += [tuple(r) for r in c.execute("SELECT DISTINCT substr(zip,1,4), lower(trim(city)) FROM cars")]
        except Exception: pass
    for pc, city in rows:
        if pc and pc.isdigit() and f"pc:{pc}" not in g: todo[f"pc:{pc}"] = ("postcode", pc)
        if city and f"pl:{city}" not in g and not (pc and pc.isdigit()): todo[f"pl:{city}"] = ("woonplaats", city)
    print(f"[geo] {len(g)} bekend, {len(todo)} op te zoeken", flush=True)
    n = 0
    for k, (typ, q) in todo.items():
        v = lookup(q, typ)
        if v == "fout": print("[geo] PDOK niet bereikbaar, gestopt"); break
        g[k] = v or []                       # leeg = niet gevonden (niet opnieuw proberen)
        n += 1
        if n % 500 == 0: save(); print(f"[geo] {n} opgezocht", flush=True)
        time.sleep(0.05)
    save(); print(f"[geo] klaar: {n} nieuw")

if __name__ == "__main__":
    db.init(); cars.init(); fill()
