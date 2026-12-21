import sqlite3, json, time, re, os
DB = os.path.join(os.path.dirname(__file__), "huizen.db")

def conn():
    c = sqlite3.connect(DB)
    c.row_factory = sqlite3.Row
    import geo
    c.create_function('in_radius', 5, geo.in_radius)
    return c

def init():
    with conn() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS listings(
            source TEXT, ext_id TEXT, url TEXT, address TEXT, postcode TEXT, city TEXT, province TEXT,
            offer TEXT, ptype TEXT, price INTEGER, living_area INTEGER, plot_area INTEGER,
            rooms INTEGER, bedrooms INTEGER, bathrooms INTEGER, year_built INTEGER, energy TEXT,
            features TEXT, image TEXT, description TEXT, images TEXT, details TEXT, prev_price INTEGER, price_changed REAL, dkey TEXT, first_seen REAL, last_seen REAL,
            PRIMARY KEY(source, ext_id))""")
        have = {r["name"] for r in c.execute("PRAGMA table_info(listings)")}
        for col, typ in (("images", "TEXT"), ("details", "TEXT"), ("prev_price", "INTEGER"), ("price_changed", "REAL"), ("marktprijs", "INTEGER"), ("markt_n", "INTEGER")):   # bestaande database bijwerken
            if col not in have: c.execute(f"ALTER TABLE listings ADD COLUMN {col} {typ}")
        c.execute("CREATE INDEX IF NOT EXISTS i_dkey ON listings(dkey)")
    fix_up()

CITY_ALIAS = {"sgravenhage": "denhaag", "shertogenbosch": "denbosch", "denbosch": "denbosch"}   # zelfde plaats, andere schrijfwijze

def dedupe_key(l):
    """Zelfde woning op meerdere sites: plaats + straat + huisnummer (postcode ontbreekt op sommige sites)."""
    city = re.sub(r"[^a-z0-9]", "", (l.get("city") or "").lower())
    city = CITY_ALIAS.get(city, city)
    addr = re.sub(r"[^a-z0-9]", "", (l.get("address") or "").lower())
    return f"{city}|{addr}" if city and re.search(r"\d", addr) else f"{l['source']}|{l['ext_id']}"

def fix_up():
    """Provincie aanvullen vanuit andere advertenties in dezelfde plaats; sleutels herberekenen."""
    with conn() as c:
        c.execute("""UPDATE listings SET province=(SELECT l2.province FROM listings l2
                     WHERE l2.city=listings.city AND l2.province IS NOT NULL LIMIT 1) WHERE province IS NULL""")
        for r in c.execute("SELECT source,ext_id,city,address FROM listings").fetchall():
            k = dedupe_key(dict(r))
            c.execute("UPDATE listings SET dkey=? WHERE source=? AND ext_id=?", (k, r["source"], r["ext_id"]))

def upsert(listings):
    now = time.time()
    with conn() as c:
        for l in listings:
            if l.get("offer") == "koop" and l.get("price") and l["price"] < 5000: l["offer"] = "huur"      # Huislijn zet verhuur soms onder koop: € 1.050 = huur per maand
            l["dkey"] = dedupe_key(l)
            l["features"] = json.dumps(l.get("features") or [])
            l["images"] = json.dumps(l.get("images") or ([l["image"]] if l.get("image") else []))
            l["details"] = json.dumps(l.get("details") or {}, ensure_ascii=False)
            old = c.execute("SELECT first_seen, price, prev_price, price_changed, images, details, description FROM listings WHERE source=? AND ext_id=?",
                            (l["source"], l["ext_id"])).fetchone()
            if old and old["images"] and len(json.loads(old["images"])) > len(json.loads(l["images"])):   # eerder opgehaalde fotogalerij niet overschrijven met alleen de coverfoto
                l["images"] = old["images"]
            l["first_seen"] = old["first_seen"] if old else l.get("first_seen", now)
            if old and not l.get("description"): l["description"] = old["description"]
            # prijsverandering bijhouden: alleen als er voorheen en nu een prijs is en die verschilt
            l["prev_price"], l["price_changed"] = (old["prev_price"], old["price_changed"]) if old else (None, None)
            if old and old["price"] and l.get("price") and old["price"] != l["price"]:
                l["prev_price"], l["price_changed"] = old["price"], now
            l["last_seen"] = now
            cols = ["source","ext_id","url","address","postcode","city","province","offer","ptype","price",
                    "living_area","plot_area","rooms","bedrooms","bathrooms","year_built","energy",
                    "features","image","description","images","details","prev_price","price_changed","dkey","first_seen","last_seen"]
            c.execute(f"INSERT OR REPLACE INTO listings({','.join(cols)}) VALUES({','.join('?'*len(cols))})",
                      [l.get(k) for k in cols])

def prune(source, before):
    """Verwijder aanbod van een bron dat sinds `before` niet meer gezien is (verkocht/verhuurd)."""
    with conn() as c:
        c.execute("DELETE FROM listings WHERE source=? AND last_seen<?", (source, before))

def recent(source, ext_id, max_age_hours=12):
    """True als deze woning al met foto's is opgehaald in de laatste uren (hervatten na een onderbreking)."""
    with conn() as c:
        r = c.execute("SELECT images, last_seen FROM listings WHERE source=? AND ext_id=?", (source, ext_id)).fetchone()
        if r and r["images"] and len(r["images"]) > 5 and time.time() - r["last_seen"] < max_age_hours * 3600:
            c.execute("UPDATE listings SET last_seen=? WHERE source=? AND ext_id=?", (time.time(), source, ext_id))
            return True
    return False
