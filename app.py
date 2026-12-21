import json, os, sys, time, threading
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
import db
import bewaking
import cars, cars.search as car_search, sources

STATIC = os.path.join(os.path.dirname(__file__), "static")
SORTS = {"prijs_op": "price IS NULL, price ASC", "prijs_af": "price IS NULL, price DESC",
         "nieuw": "first_seen DESC, CAST(ext_id AS INTEGER) DESC",
         "m2_af": "living_area IS NULL, living_area DESC",
         "ppm2": "(price IS NULL OR COALESCE(living_area,0)=0), CAST(price AS REAL)/NULLIF(living_area,0) ASC"}

def group_rows(rows):
    """Dezelfde woning op meerdere sites -> één kaart, met alle bronnen, laagste prijs en alle foto's."""
    groups = {}
    for r in rows:
        r["features"] = json.loads(r["features"] or "[]")
        r["images"] = json.loads(r.get("images") or "[]"); r["details"] = json.loads(r.get("details") or "{}")
        k = r["dkey"]
        if k in groups and any(b["bron"] == r["source"] for b in groups[k]["bronnen"]):
            k = f'{k}|{r["source"]}|{r["ext_id"]}'      # zelfde bron = andere woning (bv. nieuwbouwproject)
        gr = groups.setdefault(k, {**r, "dkey": k, "bronnen": []})
        gr["bronnen"].append({"bron": r["source"], "url": r["url"], "prijs": r["price"]})
        if r["price"] and (not gr["price"] or r["price"] < gr["price"]):
            gr.update(price=r["price"], url=r["url"], prev_price=r.get("prev_price"), price_changed=r.get("price_changed"))
        gr["first_seen"] = min(gr["first_seen"], r["first_seen"])
        gr["images"] = list(dict.fromkeys(gr["images"] + r["images"]))
        gr["details"] = {**r["details"], **gr["details"]}
        if len(r.get("description") or "") > len(gr.get("description") or ""): gr["description"] = r["description"]
        for f in ("postcode", "province", "energy", "plot_area", "bathrooms", "year_built", "living_area"):
            if not gr.get(f) and r.get(f): gr[f] = r[f]
    return groups

def light(g):
    """Lijstweergave: zonder omschrijving, kenmerkentabel en alle foto's (die komen pas bij het openen)."""
    o = {k: v for k, v in g.items() if k not in ("description", "details")}
    o["n_images"] = len(g["images"]) or (1 if g.get("image") else 0)
    o["images"] = g["images"][:1] or ([g["image"]] if g.get("image") else [])
    return o

def one(k):
    d = "|".join(k.split("|")[:2])
    with db.conn() as c:
        rows = [dict(r) for r in c.execute("SELECT * FROM listings WHERE dkey=? ORDER BY ext_id", (d,))]
    return group_rows(rows).get(k)

def search(q):
    g = lambda k, d=None: (q.get(k) or [d])[0]
    where, args = ["1=1"], []
    def num(col, lo, hi):
        if g(lo): where.append(f"{col} >= ?"); args.append(float(g(lo)))
        if g(hi): where.append(f"{col} <= ?"); args.append(float(g(hi)))
    if g("offer"): where.append("offer=?"); args.append(g("offer"))
    num("price","prijs_min","prijs_max"); num("living_area","m2_min","m2_max"); num("plot_area","perceel_min","perceel_max")
    num("year_built","bouw_min","bouw_max")
    for col, k in (("rooms","kamers_min"),("bedrooms","slaap_min"),("bathrooms","bad_min")):
        if g(k): where.append(f"{col} >= ?"); args.append(int(g(k)))
    for col, k in (("ptype","type"),("province","provincie"),("source","bron"),("energy","label")):
        vals = q.get(k) or []
        if vals: where.append(f"{col} IN ({','.join('?'*len(vals))})"); args += vals
    if g("lat") and g("lon") and g("straal"): where.append("in_radius(?,?,?,postcode,city)"); args += [float(g("lat")), float(g("lon")), float(g("straal"))]
    if g("plaats"): where.append("(city LIKE ? OR postcode LIKE ? OR address LIKE ?)"); args += [f"%{g('plaats')}%"]*3
    for f in q.get("kenmerk") or []: where.append("features LIKE ?"); args.append(f'%"{f}"%')
    if g("verlaagd"): where.append("prev_price IS NOT NULL AND price < prev_price")
    if g("beschikbaar"): where.append("(features IS NULL OR (features NOT LIKE '%\"verkocht%' AND features NOT LIKE '%\"onder bod\"%' AND features NOT LIKE '%\"onder optie\"%'))")
    if g("dagen"): where.append("first_seen >= ?"); args.append(time.time() - 86400 * int(g("dagen")))
    order = SORTS.get(g("sorteer", "nieuw"), SORTS["nieuw"])
    with db.conn() as c:
        rows = [dict(r) for r in c.execute(f"SELECT * FROM listings WHERE {' AND '.join(where)} ORDER BY {order}", args)]
        total_sources = c.execute("SELECT COUNT(DISTINCT source) n FROM listings").fetchone()["n"]
        laatst = c.execute("SELECT MAX(last_seen) m FROM listings").fetchone()["m"]
        per_bron = {r["source"]: r["n"] for r in c.execute("SELECT source, COUNT(*) n FROM listings GROUP BY source")}
    groups = group_rows(rows)
    out = list(groups.values())
    if "favs" in q: out = [x for x in out if x["dkey"] in set(q["favs"])]
    page, per = int(g("pagina", 1)), 24
    return {"totaal": len(out), "ruw": len(rows), "bronnen": total_sources, "laatst": laatst, "per_bron": per_bron,
            "pagina": page, "per": per, "items": [light(x) for x in out[(page-1)*per: page*per]]}

def facets():
    with db.conn() as c:
        f = lambda col: [r[0] for r in c.execute(f"SELECT DISTINCT {col} FROM listings WHERE {col} IS NOT NULL ORDER BY 1")]
        feats = set()
        for (x,) in c.execute("SELECT features FROM listings"): feats.update(json.loads(x or "[]"))
        return {"type": f("ptype"), "provincie": f("province"), "bron": f("source"), "label": f("energy"), "kenmerk": sorted(feats), "aanbod": f("offer")}

def bron_status():
    cars.init()
    with db.conn() as c:
        q = lambda soort, t: [{"soort": soort, "bron": r[0], "n": r[1], "laatst": r[2]} for r in c.execute(f"SELECT source, COUNT(*), MAX(last_seen) FROM {t} GROUP BY source")]
        return {"db": os.path.getsize(db.DB), "bronnen": q("huizen", "listings") + q("auto", "cars"), "meldingen": bewaking.lijst()}

class H(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=STATIC, **k)
    def log_message(self, *a): pass
    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")      # telefoon haalt altijd de nieuwste pagina op
        super().end_headers()
    def _json(self, obj, code=200):
        b = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        try: return self._get()
        except (ValueError, TypeError) as e:          # bv. prijs_min=abc: nette 400 in plaats van een afgebroken verbinding
            self.send_response(400); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(json.dumps({"error": "ongeldige parameter"}).encode())
    def _get(self):
        u = urlparse(self.path)
        if u.path == "/api/zoek": return self._json(search(parse_qs(u.query)))
        if u.path == "/api/status": return self._json(sources.STATUS)
        if u.path == "/api/bronnen": return self._json(bron_status())
        if u.path == "/api/woning": return self._json(one((parse_qs(u.query).get("k") or [""])[0]))
        if u.path == "/api/facetten": return self._json(facets())
        if u.path == "/api/auto/status": return self._json(cars.STATUS)
        if u.path == "/api/auto/zoek": return self._json(car_search.search(parse_qs(u.query)))
        if u.path == "/api/auto/facetten": return self._json(car_search.facets(parse_qs(u.query)))
        if u.path == "/api/auto/auto": return self._json(car_search.one((parse_qs(u.query).get("id") or [""])[0]))
        return super().do_GET()
    def do_POST(self):
        if urlparse(self.path).path == "/api/auto/ververs":
            if not cars.STATUS["bezig"]:
                cars.STATUS.update(bezig="start", aantal=0); threading.Thread(target=lambda: cars.refresh(), daemon=True).start()
            return self._json({"gestart": True, **cars.STATUS})
        if urlparse(self.path).path == "/api/ververs":
            bron = (parse_qs(urlparse(self.path).query).get("bron") or [None])[0]
            return self._json({"gestart": sources.refresh_async(bron), **sources.STATUS})
        self.send_error(404)

if __name__ == "__main__":
    db.init()
    with db.conn() as c: empty = c.execute("SELECT COUNT(*) FROM listings").fetchone()[0] == 0
    if "--auto" in sys.argv:
        print(cars.refresh()); sys.exit(0)
    if "--ververs" in sys.argv:
        print(sources.refresh()); sys.exit(0)          # alleen ophalen en stoppen (geen webserver)
    elif empty: sources.refresh_async()
    port = int(os.environ.get("PORT", 8000))
    import socket
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.connect(("192.168.255.255", 1)); ip = s.getsockname()[0]; s.close()
    except Exception: ip = "?"
    print(f"Huizenradar draait op http://localhost:{port}  |  telefoon/tablet (zelfde wifi): http://{ip}:{port}")
    ThreadingHTTPServer((os.environ.get("HOST", "0.0.0.0"), port), H).serve_forever()
