"""Zah.nl: koopwoningen van o.a. Pararius en makelaars, per plaats (schema.org JSON-LD ItemList).
Robots.txt van zah.nl verbiedt ?page= (paginering), /zoek/ en /filter/: dit script gebruikt dus alleen
de plaatspagina's uit hun sitemap met een sorteervolgorde (?sort=...), 20 woningen per pagina.
Per run wordt een deel van de plaatsen opgehaald; een cursor in zah_state.json onthoudt waar we waren,
zodat de dekking over meerdere runs groeit. We linken alleen door naar de originele advertentie."""
import json, os, re, time, requests

UA = {"User-Agent": "Mozilla/5.0 (compatible; Huizenradar/1.0; persoonlijk gebruik)"}
BASE = "https://www.zah.nl"
STATE = os.path.join(os.path.dirname(__file__), "..", "zah_state.json")
SORTS = ["datetime_modified", "price_asc", "price_desc"]          # nieuwste eerst + goedkoopste + duurste

def _get(url):
    for i in range(3):
        try:
            r = requests.get(url, headers=UA, timeout=(10, 25))
        except requests.RequestException:
            time.sleep(3 * (i + 1)); continue
        if r.status_code in (403, 429):
            raise RuntimeError(f"Zah.nl vraagt om rust (HTTP {r.status_code}); later opnieuw")
        if r.status_code == 200: return r.text
        if r.status_code == 404: return None
        time.sleep(3 * (i + 1))
    return None

def _cities():
    out = []
    for n in (1, 2):
        t = _get(f"{BASE}/sitemap-{n}.xml") or ""
        out += re.findall(r"<loc>https://www\.zah\.nl/(te-koop-[^/<]+)/</loc>", t)
    return sorted(set(out))

def _items(html):
    for m in re.findall(r'application/ld\+json[^>]*>(.*?)</script>', html, re.S):
        try: d = json.loads(m)
        except Exception: continue
        if d.get("@type") == "ItemList": return d.get("itemListElement") or []
    return []

def _parse(it, name):
    x = it.get("item") or {}
    url = x.get("url") or ""
    if not url.startswith("http"): return None
    off, ad = x.get("offers") or {}, x.get("address") or {}
    price = off.get("price")
    ext = re.sub(r"^https?://(www\.)?", "", url).strip("/")           # unieke, stabiele id
    nm = x.get("name") or ""
    ptype = nm.split(" ")[0].lower() if nm.split(" ")[0] in ("Appartement", "Huis", "Woning", "Bungalow", "Villa", "Penthouse") else "woning"
    host = re.sub(r"^https?://(?:www\.)?([^/.]+).*", r"\1", url)
    return dict(source=name, ext_id=ext, url=url, address=(ad.get("streetAddress") or "").strip(),
                postcode=ad.get("postalCode"), city=ad.get("addressLocality"), province=None, offer="koop",
                ptype={"huis": "woonhuis"}.get(ptype, ptype), price=int(price) if price and price >= 1000 else None,
                living_area=int((x.get("floorSize") or {}).get("value") or 0) or None,
                rooms=x.get("numberOfRooms"), image=x.get("image") if isinstance(x.get("image"), str) else None,
                features=[], description="", details={"Via": f"Zah.nl ({host})"})

def fetch(name, cfg):
    cities = _cities()
    try: cursor = json.load(open(STATE)).get("cursor", 0)
    except Exception:                                     # geen opgeslagen stand (bv. schone cloud-machine): per dag een ander stuk
        cursor = int(time.time() // 86400) * max(cfg.get("max_pages", 250) // 3, 1)
    budget, done, seen = cfg.get("max_pages", 250), 0, set()
    i = cursor % max(len(cities), 1)
    while done < budget and cities:
        slug = cities[i]
        n_found = 20
        for k, sort in enumerate(SORTS):
            html = _get(f"{BASE}/{slug}/?sort={sort}")
            done += 1; time.sleep(cfg.get("delay", 1.5))
            if not html: break
            items = _items(html)
            for it in items:
                l = _parse(it, name)
                if l and l["ext_id"] not in seen and l["address"] and l["city"]:
                    seen.add(l["ext_id"]); yield l
            if len(items) < 20: break                    # kleine plaats: alles al gezien, geen extra sorteringen nodig
        i = (i + 1) % len(cities)
        if i == cursor % len(cities): break               # rondje klaar
    json.dump({"cursor": i}, open(STATE, "w"))
