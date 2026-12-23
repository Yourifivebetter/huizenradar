"""Auto's: ophalen en opslaan (aparte tabel `cars` in dezelfde huizen.db). Gebruik: python -m cars  of  python app.py --auto"""
import json, time, traceback, importlib, sqlite3, os
import db, bewaking, markt

COLS = ["source","ext_id","url","make","model","variant","title","price","mileage","year","month","fuel","transmission","power_kw","power_hp",
        "engine_cc","seller_type","seller_name","city","zip","price_label","images","details","prev_price","price_changed","first_seen","last_seen"]
CFG = os.path.join(os.path.dirname(__file__), "..", "cars.json")
STATUS = {"bezig": None, "aantal": 0}

def init():
    with db.conn() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS cars(
            source TEXT, ext_id TEXT, url TEXT, make TEXT, model TEXT, variant TEXT, title TEXT, price INTEGER, mileage INTEGER, year INTEGER, month INTEGER,
            fuel TEXT, transmission TEXT, power_kw INTEGER, power_hp INTEGER, engine_cc INTEGER, seller_type TEXT, seller_name TEXT, city TEXT, zip TEXT,
            price_label TEXT, images TEXT, details TEXT, prev_price INTEGER, price_changed REAL, first_seen REAL, last_seen REAL,
            PRIMARY KEY(source, ext_id))""")
        c.execute("CREATE INDEX IF NOT EXISTS i_cars_make ON cars(make, model)")
        have = {r["name"] for r in c.execute("PRAGMA table_info(cars)")}
        for col, typ in (("dubbel", "INTEGER NOT NULL DEFAULT 0"), ("sites", "INTEGER NOT NULL DEFAULT 1"), ("marktprijs", "INTEGER"), ("markt_n", "INTEGER")):
            if col not in have: c.execute(f"ALTER TABLE cars ADD COLUMN {col} {typ}")

def markeer_dubbel():
    """Zelfde merk, bouwjaar, kilometerstand en prijs op verschillende sites: maar een keer tonen (online doet Supabase dit)."""
    init()
    with db.conn() as c:
        c.execute("UPDATE cars SET dubbel=0, sites=1 WHERE dubbel OR sites>1")
        rows = c.execute("""SELECT source, ext_id, rn, a<>z AS meer FROM (
              SELECT source, ext_id, row_number() OVER w AS rn, min(source) OVER g AS a, max(source) OVER g AS z
              FROM cars WHERE mileage>1000 AND price IS NOT NULL AND make IS NOT NULL AND year IS NOT NULL
              WINDOW g AS (PARTITION BY lower(make), year, mileage, price),
                     w AS (PARTITION BY lower(make), year, mileage, price ORDER BY length(images) DESC, source, ext_id)) WHERE a<>z""").fetchall()
        c.executemany("UPDATE cars SET dubbel=?, sites=? WHERE source=? AND ext_id=?",
                      [(int(r["rn"] > 1), 2 if r["rn"] == 1 else 1, r["source"], r["ext_id"]) for r in rows])

def upsert(rows):
    if not rows: return
    now = time.time()
    with db.conn() as c:
        for r in rows:
            _norm(r, c)
            old = c.execute("SELECT first_seen, price, prev_price, price_changed FROM cars WHERE source=? AND ext_id=?", (r["source"], r["ext_id"])).fetchone()
            r["first_seen"] = old["first_seen"] if old else now
            r["last_seen"] = now
            r["prev_price"], r["price_changed"] = (old["prev_price"], old["price_changed"]) if old else (None, None)
            if old and old["price"] and r.get("price") and old["price"] != r["price"]:
                r["prev_price"], r["price_changed"] = old["price"], now
            r["images"] = json.dumps(r.get("images") or [], ensure_ascii=False); r["details"] = json.dumps(r.get("details") or {}, ensure_ascii=False)
            c.execute(f"INSERT OR REPLACE INTO cars({','.join(COLS)}) VALUES({','.join('?'*len(COLS))})", [r.get(k) for k in COLS])

_CANON = {}; _CANONM = {}
def _norm(r, c):
    """Schrijfwijze van merk/model gelijktrekken (AUDI/Audi, Xc60/XC60) en onzinwaarden leegmaken, zodat filters niet dubbel zijn.
    Voorkeur: de schrijfwijze van AutoScout24/Marktplaats (ViaBOVAG schrijft merken in hoofdletters en modellen in Title-case)."""
    if not _CANON:
        for row in c.execute("SELECT make, SUM(source!='viabovag') nn, COUNT(*) n FROM cars WHERE make IS NOT NULL GROUP BY make ORDER BY nn ASC, n ASC"): _CANON[row["make"].lower()] = row["make"]
        for row in c.execute("SELECT make, model, SUM(source!='viabovag') nn, COUNT(*) n FROM cars WHERE model IS NOT NULL GROUP BY make, model ORDER BY nn ASC, n ASC"): _CANONM[(row["make"].lower(), row["model"].lower())] = row["model"]
    m = r.get("make")
    if m:
        if m.isupper() and len(m) > 3 and m.lower() not in _CANON: m = m.title()
        r["make"] = _CANON.setdefault(m.lower(), m)
        if r.get("model"): r["model"] = _CANONM.setdefault((r["make"].lower(), r["model"].lower()), r["model"])
    if r.get("price") is not None and r["price"] < 500: r["price"] = None
    if r.get("mileage") is not None and (r["mileage"] < 0 or r["mileage"] > 1500000): r["mileage"] = None
    if r.get("power_hp") is not None and r["power_hp"] < 5: r["power_hp"] = None; r["power_kw"] = None
    if r.get("fuel") == "CNG": r["fuel"] = "Gecomprimeerd aardgas"

def prune(source, before):
    with db.conn() as c: c.execute("DELETE FROM cars WHERE source=? AND last_seen < ?", (source, before))

def refresh(only=None, full=False):
    init(); cfgs = json.load(open(CFG, encoding="utf8")); report = {}
    for name, cfg in cfgs.items():
        if only and name != only: continue
        if not cfg.get("enabled", True): report[name] = "uitgeschakeld"; continue
        if full: cfg = {**cfg, "pages_per_run": 10**6}
        if os.environ.get("DEEL"): cfg = {**cfg, "deel": [int(x) for x in os.environ["DEEL"].split("/")]}
        n, batch = 0, []
        try:
            mod = importlib.import_module(f"cars.{cfg['adapter']}")
            for r in mod.fetch(name, cfg):
                batch.append(r); n += 1
                if len(batch) >= 100:
                    upsert(batch); batch = []; STATUS.update(bezig=name, aantal=n)
                    if n % 1000 == 0: print(f"[{name}] {n} auto's opgehaald", flush=True)
            upsert(batch)
            # een volledige ronde is veel groter dan een gewone en telt daarom niet mee voor wat normaal is
            if not full and bewaking.meting(name, n): prune(name, time.time() - 86400 * cfg.get("stale_days", 10))
            report[name] = f"{n} auto's"; print(f"[{name}] klaar: {n} auto's", flush=True)
        except Exception as e:
            traceback.print_exc(); report[name] = f"FOUT: {e}"; print(f"[{name}] FOUT: {e}", flush=True)
            if not full:
                bewaking.meting(name, n, fout=e)
                # Marktplaats stopt elke nacht met een 403 en komt daardoor nooit aan het gewone opruimen toe. Is er wel flink
                # wat opgehaald, dan toch wissen wat al stale_days lang niet meer gezien is.
                if cfg.get("opruimen_bij_fout") and n >= 1000:
                    upsert(batch)
                    dagen = cfg.get("stale_days", 10); prune(name, time.time() - 86400 * dagen)
                    print(f"[{name}] advertenties die {dagen} dagen niet gezien zijn, zijn wel gewist", flush=True)
    markeer_dubbel()
    markt.autos()
    STATUS.update(bezig=None)
    return report

if __name__ == "__main__":
    import sys
    print(refresh(sys.argv[1] if len(sys.argv) > 1 else None, full="--volledig" in sys.argv))
