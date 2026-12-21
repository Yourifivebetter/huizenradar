"""Bewaking per bron: levert een bron ineens niets of veel minder dan gewoonlijk, dan wordt er niets gewist en komt er
een waarschuwing bij "Status per bron". Online staat de meting in Supabase (tabel bron_meting), lokaal in huizen.db."""
import os, time, requests
import db

DREMPEL = 0.4          # minder dan 40% van normaal = verdacht
WENNEN = 7             # zoveel keer achter elkaar lager: dan is dat het nieuwe normaal
URL = os.environ.get("SUPABASE_URL", "").rstrip("/")
KEY = os.environ.get("SUPABASE_SERVICE_KEY", "")


def beoordeel(oud, n, fout=None):
    """Geeft de nieuwe meting terug. oud = vorige meting (dict) of None."""
    normaal = (oud or {}).get("normaal")
    missers = (oud or {}).get("missers") or 0
    reden = None
    if fout:
        reden = "ophalen mislukt: " + str(fout)[:150]
    elif n <= 0:
        reden = "niets opgehaald"
    elif normaal and normaal >= 20 and n < normaal * DREMPEL:
        reden = f"veel minder dan gewoonlijk ({n} tegen ongeveer {normaal})"
    if reden and not fout and n > 0 and missers + 1 >= WENNEN:
        reden, normaal = None, n
    if reden:
        return {"opgehaald": n, "normaal": normaal, "missers": missers + 1, "melding": reden}
    return {"opgehaald": n, "normaal": round(0.7 * normaal + 0.3 * n) if normaal else n, "missers": 0, "melding": None}


def _lokaal():
    c = db.conn()
    c.execute("CREATE TABLE IF NOT EXISTS bron_meting (bron TEXT PRIMARY KEY, tijd INTEGER, opgehaald INTEGER, normaal INTEGER, missers INTEGER, melding TEXT)")
    return c


def meting(bron, n, fout=None):
    """Legt de uitkomst van een ronde vast. True = normaal, dus opruimen mag."""
    try:
        if URL and KEY:
            h = {"apikey": KEY, "Authorization": f"Bearer {KEY}", "Content-Type": "application/json"}
            r = requests.get(f"{URL}/rest/v1/bron_meting", params={"bron": f"eq.{bron}"}, headers=h, timeout=60)
            r.raise_for_status()
            nieuw = beoordeel((r.json() or [None])[0], n, fout)
            requests.post(f"{URL}/rest/v1/bron_meting?on_conflict=bron", headers={**h, "Prefer": "resolution=merge-duplicates,return=minimal"},
                          json={"bron": bron, "tijd": int(time.time()), **nieuw}, timeout=60).raise_for_status()
        else:
            with _lokaal() as c:
                r = c.execute("SELECT * FROM bron_meting WHERE bron=?", (bron,)).fetchone()
                nieuw = beoordeel(dict(r) if r else None, n, fout)
                c.execute("INSERT OR REPLACE INTO bron_meting VALUES(?,?,?,?,?,?)",
                          (bron, int(time.time()), nieuw["opgehaald"], nieuw["normaal"], nieuw["missers"], nieuw["melding"]))
    except Exception as e:                      # bewaking zelf mag een ronde niet breken; wel voorzichtig zijn
        print(f"[bewaking] {bron}: {e!r}", flush=True)
        return not fout and n > 0
    if nieuw["melding"]:
        print(f"[bewaking] LET OP {bron}: {nieuw['melding']}; niets gewist", flush=True)
    return not nieuw["melding"]


def lijst():
    with _lokaal() as c:
        return [dict(r) for r in c.execute("SELECT bron, melding, tijd FROM bron_meting WHERE melding IS NOT NULL")]


# ---- advertenties zonder bruikbare inhoud (meestal al verkocht/verhuurd) onthouden, zodat ze niet elke ronde opnieuw opgehaald worden
OVERSLAAN = 14 * 86400          # daarna nog eens kijken


def _leeg_tabel():
    c = db.conn()
    c.execute("CREATE TABLE IF NOT EXISTS bron_leeg (bron TEXT, ext_id TEXT, tijd INTEGER, PRIMARY KEY(bron, ext_id))")
    return c


def leeg_bekend(bron):
    grens = int(time.time()) - OVERSLAAN
    try:
        if URL and KEY:
            h, uit = {"apikey": KEY, "Authorization": f"Bearer {KEY}"}, set()
            while True:
                r = requests.get(f"{URL}/rest/v1/bron_leeg", headers=h, timeout=60,
                                 params={"select": "ext_id", "bron": f"eq.{bron}", "tijd": f"gte.{grens}", "order": "ext_id", "offset": len(uit), "limit": 1000})
                r.raise_for_status()
                deel = [x["ext_id"] for x in r.json()]
                uit.update(deel)
                if len(deel) < 1000:
                    return uit
        with _leeg_tabel() as c:
            return {r[0] for r in c.execute("SELECT ext_id FROM bron_leeg WHERE bron=? AND tijd>=?", (bron, grens))}
    except Exception as e:
        print(f"[bewaking] {bron}: {e!r}", flush=True)
        return set()


def leeg_onthoud(bron, ids):
    if not ids:
        return
    nu = int(time.time())
    try:
        if URL and KEY:
            h = {"apikey": KEY, "Authorization": f"Bearer {KEY}", "Prefer": "resolution=merge-duplicates,return=minimal"}
            for i in range(0, len(ids), 500):
                requests.post(f"{URL}/rest/v1/bron_leeg?on_conflict=bron,ext_id", headers=h, timeout=60,
                              json=[{"bron": bron, "ext_id": e, "tijd": nu} for e in ids[i:i + 500]]).raise_for_status()
        else:
            with _leeg_tabel() as c:
                c.executemany("INSERT OR REPLACE INTO bron_leeg VALUES(?,?,?)", [(bron, e, nu) for e in ids])
    except Exception as e:
        print(f"[bewaking] {bron}: {e!r}", flush=True)
