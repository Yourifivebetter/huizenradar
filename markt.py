"""Prijsvergelijking: de middelste prijs van vergelijkbare advertenties (online doet Supabase dit, zie supabase/upgrade2.sql).
Auto's: zelfde merk, model, bouwjaar, brandstof, kilometerklasse en vermogensklasse.
Huizen: prijs per m² van hetzelfde soort woning in dezelfde plaats, omgerekend naar de eigen oppervlakte."""
from statistics import median
import db

MIN = 8                # minder vergelijkbare advertenties: geen uitspraak


def km_klasse(km):
    return sum(km >= g for g in (15000, 50000, 100000, 150000, 250000))


def autos():
    with db.conn() as c:
        rows = c.execute("""SELECT source, ext_id, lower(make) m, lower(model) md, year, fuel, mileage, power_hp, price FROM cars
                            WHERE NOT dubbel AND price>=500 AND make IS NOT NULL AND model IS NOT NULL AND year IS NOT NULL AND mileage IS NOT NULL""").fetchall()
        g = {}
        for r in rows:
            g.setdefault((r["m"], r["md"], r["year"], r["fuel"], km_klasse(r["mileage"]), round((r["power_hp"] or 0) / 25)), []).append(r)
        uit = []
        for l in g.values():
            if len(l) >= MIN:
                p = round(median(r["price"] for r in l) / 250) * 250
                uit += [(p, len(l), r["source"], r["ext_id"]) for r in l]
        c.execute("UPDATE cars SET marktprijs=NULL, markt_n=NULL WHERE marktprijs IS NOT NULL")
        c.executemany("UPDATE cars SET marktprijs=?, markt_n=? WHERE source=? AND ext_id=?", uit)


def huizen():
    with db.conn() as c:
        rows = c.execute("""SELECT source, ext_id, lower(city) stad, offer, price, living_area,
                                   lower(coalesce(ptype,'')) LIKE '%appartement%' app FROM listings
                            WHERE price>0 AND living_area BETWEEN 20 AND 1000 AND city IS NOT NULL""").fetchall()
        g = {}
        for r in rows:
            g.setdefault((r["stad"], r["offer"], r["app"]), []).append(r)
        uit = []
        for (_, offer, _), l in g.items():
            if len(l) >= MIN:
                m2, stap = median(r["price"] / r["living_area"] for r in l), 25 if offer == "huur" else 1000
                uit += [(round(m2 * r["living_area"] / stap) * stap, len(l), r["source"], r["ext_id"]) for r in l]
        c.execute("UPDATE listings SET marktprijs=NULL, markt_n=NULL WHERE marktprijs IS NOT NULL")
        c.executemany("UPDATE listings SET marktprijs=?, markt_n=? WHERE source=? AND ext_id=?", uit)
