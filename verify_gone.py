"""Nachtelijke controle: bestaat een advertentie die niet in de laatste lijst zat nog wel? Zo niet (verkocht/verwijderd), dan gaat ze weg.
Verdwenen = HTTP 404/410, of een doorverwijzing naar een lijstpagina (id staat niet meer in de eind-URL). Bij twijfel of een fout blijft de advertentie staan.
Bij 403/429 stopt de controle van die site; de andere sites gaan door. Levende advertenties krijgen last_seen = nu, zodat ze niet door veroudering verdwijnen.
Verwijderde sleutels komen in removed.json; sync_supabase.py verwijdert ze ook uit Supabase."""
import json, os, sys, time, requests
import db, cars, bewaking

UA = {"User-Agent": "Mozilla/5.0 (compatible; Huizenradar/1.0; persoonlijk gebruik)"}
OUD = float(os.environ.get("VERIFY_MIN_DAYS", "1.5"))          # alleen advertenties die zo lang niet in een lijst zaten
LIMIT = {"listings": {"huislijn": int(os.environ.get("VERIFY_HUIZEN", "1500"))},
         "cars": {s: int(os.environ.get("VERIFY_AUTOS", "1000")) for s in ("autoscout24", "marktplaats", "viabovag")}}
DELAY = float(os.environ.get("VERIFY_DELAY", "0.8"))

def levend(source, ext, r):
    """True = nog te koop, False = weg, None = onzeker."""
    if r.status_code in (404, 410): return False
    if r.status_code != 200: return None
    u = r.url
    if source == "autoscout24": return ("/aanbod/" in u) and ext in u
    return ext in u

def verdacht(weg, levend_):
    return weg + levend_ >= 50 and weg > 0.85 * (weg + levend_)

def run():
    db.init(); cars.init(); removed = {"listings": [], "cars": []}; stats = {}
    now = time.time()
    for table, per in LIMIT.items():
        for source, lim in per.items():
            with db.conn() as c:
                rows = [dict(r) for r in c.execute(f"SELECT source, ext_id, url FROM {table} WHERE source=? AND last_seen < ? ORDER BY last_seen ASC LIMIT ?", (source, now - OUD * 86400, lim))]
            alive = unsure = bekeken = 0; weg = []
            for r in rows:
                try: resp = requests.get(r["url"], headers=UA, timeout=(10, 25), allow_redirects=True)
                except requests.RequestException: unsure += 1; time.sleep(2); continue
                if resp.status_code in (403, 429):
                    print(f"[controle] {source}: HTTP {resp.status_code}, gestopt", flush=True); break
                bekeken += 1
                v = levend(source, r["ext_id"], resp); time.sleep(DELAY)
                if v is False: weg.append((r["source"], r["ext_id"]))
                elif v:
                    with db.conn() as c: c.execute(f"UPDATE {table} SET last_seen=? WHERE source=? AND ext_id=?", (time.time(), r["source"], r["ext_id"]))
                    alive += 1
                else: unsure += 1
            gone = len(weg)
            if verdacht(gone, alive):          # bijna alles "weg": dan is de site veranderd, niet alles verkocht
                bewaking.meting(source, bekeken, fout=f"controle vond {gone} van {gone + alive} verdwenen")
                gone = 0
            else:
                with db.conn() as c: c.executemany(f"DELETE FROM {table} WHERE source=? AND ext_id=?", weg)
                removed[table] += [list(x) for x in weg]
            stats[f"{table}/{source}"] = f"{bekeken} gecontroleerd: {alive} nog te koop, {gone} verwijderd, {unsure} onzeker"
            print(f"[controle] {source}: {stats[f'{table}/{source}']}", flush=True)
            json.dump(removed, open(os.path.join(os.path.dirname(__file__), "removed.json"), "w"))      # na elke site: een afgebroken ronde houdt wat al gevonden is
    return stats

if __name__ == "__main__":
    run()
