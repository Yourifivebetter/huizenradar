import json, time
import db, cars

SORTS = {"nieuw": "first_seen DESC", "prijs_op": "price IS NULL, price ASC", "prijs_af": "price IS NULL, price DESC", "km_op": "mileage IS NULL, mileage ASC",
         "jaar_af": "year IS NULL, year DESC, month DESC", "jaar_op": "year IS NULL, year ASC, month ASC", "pk_af": "power_hp IS NULL, power_hp DESC"}

def _light(r):
    imgs = json.loads(r.get("images") or "[]")
    r["image"] = imgs[0] if imgs else None; r["n_images"] = len(imgs)
    r.pop("images", None); r.pop("details", None)
    return r

def search(q):
    cars.init()
    g = lambda k, d=None: (q.get(k) or [d])[0]
    where, args = ["1=1"], []
    if g("q"):
        for w in g("q").split():
            where.append("(title LIKE ? OR variant LIKE ? OR city LIKE ? OR make || ' ' || model LIKE ?)"); args += [f"%{w}%"] * 4
    for key, col in (("merk", "make"), ("model", "model"), ("brandstof", "fuel"), ("transmissie", "transmission"), ("verkoper", "seller_type"), ("bron", "source")):
        v = q.get(key) or []
        if v: where.append(f"{col} IN ({','.join('?'*len(v))})"); args += v
    for key, col, op in (("prijs_min", "price", ">="), ("prijs_max", "price", "<="), ("km_max", "mileage", "<="), ("jaar_min", "year", ">="), ("jaar_max", "year", "<="), ("pk_min", "power_hp", ">=")):
        if g(key): where.append(f"{col} {op} ?"); args.append(int(g(key)))
    if g("lat") and g("lon") and g("straal"): where.append("in_radius(?,?,?,zip,city)"); args += [float(g("lat")), float(g("lon")), float(g("straal"))]
    if g("goed"): where.append("price_label IN ('good-price','great-price','top-price')")
    if g("verlaagd"): where.append("prev_price IS NOT NULL AND price < prev_price")
    if g("dagen"): where.append("first_seen >= ?"); args.append(time.time() - 86400 * int(g("dagen")))
    if "favs" in q: where.append(f"ext_id IN ({','.join('?'*len(q['favs']))})"); args += q["favs"]
    if "favs" not in q and "bron" not in q: where.append("NOT dubbel")
    order = SORTS.get(g("sorteer", "nieuw"), SORTS["nieuw"])
    page, per = max(int(g("pagina", 1)), 1), 24
    with db.conn() as c:
        tot = c.execute(f"SELECT COUNT(*) FROM cars WHERE {' AND '.join(where)}", args).fetchone()[0]
        rows = [dict(r) for r in c.execute(f"SELECT * FROM cars WHERE {' AND '.join(where)} ORDER BY {order}, ext_id LIMIT ? OFFSET ?", args + [per, (page-1)*per])]
        laatst = c.execute("SELECT MAX(last_seen) FROM cars").fetchone()[0]
        per_bron = {r[0]: r[1] for r in c.execute("SELECT source, COUNT(*) FROM cars GROUP BY source")}
    return {"totaal": tot, "laatst": laatst, "per_bron": per_bron, "pagina": page, "per": per, "items": [_light(r) for r in rows]}

def one(i):
    with db.conn() as c:
        r = c.execute("SELECT * FROM cars WHERE ext_id=?", (i,)).fetchone()
    if not r: return None
    r = dict(r); r["images"] = json.loads(r["images"] or "[]"); r["details"] = json.loads(r["details"] or "{}")
    r["ook"] = []
    if r["dubbel"] or r["sites"] > 1:
        with db.conn() as c:
            r["ook"] = [dict(x) for x in c.execute("SELECT source, url FROM cars WHERE price=? AND mileage=? AND year=? AND lower(make)=lower(?) AND source<>?",
                                                    (r["price"], r["mileage"], r["year"], r["make"], r["source"]))]
    return r

def facets(q=None):
    cars.init(); sel = (q or {}).get("merk") or []
    with db.conn() as c:
        makes = [{"naam": r[0], "n": r[1]} for r in c.execute("SELECT make, COUNT(*) FROM cars WHERE make IS NOT NULL GROUP BY 1 ORDER BY 1")]
        mw, ma = (f"WHERE make IN ({','.join('?'*len(sel))})", sel) if sel else ("", [])
        models = [r[0] for r in c.execute(f"SELECT DISTINCT model FROM cars {mw}{' AND' if sel else ' WHERE'} model IS NOT NULL ORDER BY 1", ma)]
        f = lambda col: [r[0] for r in c.execute(f"SELECT DISTINCT {col} FROM cars WHERE {col} IS NOT NULL ORDER BY 1")]
        return {"merken": makes, "modellen": models, "brandstof": f("fuel"), "transmissie": f("transmission"), "verkoper": f("seller_type"), "bron": f("source")}
