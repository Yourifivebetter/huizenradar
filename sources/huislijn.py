"""Huislijn.nl: leest de server-side zoekresultaten (Vue-props met JSON per woning).
Respecteert robots.txt van huislijn.nl (alleen lijstpagina's, geen bezichtiging/interesse-urls)
en wacht `delay` seconden tussen verzoeken."""
import html, json, re, time, requests

UA = {"User-Agent": "Mozilla/5.0 (compatible; Huizenradar/1.0; persoonlijk gebruik)"}
BASE = "https://www.huislijn.nl"
OBJ = re.compile(r':object="(\{.*?\})"\s*\n', re.S)

FEATURE_MAP = {  # Huislijn-property -> kenmerk (zelfde labels als demo-bron)
    "Tuin": "tuin", "Balkon": "balkon", "DakterrasAanwezig": "dakterras", "Dakterras": "dakterras",
    "Garage": "garage", "Carport": "carport", "Berging": "berging", "Lift": "lift",
    "Zonnepanelen": "zonnepanelen", "Warmtepomp": "warmtepomp", "Vloerverwarming": "vloerverwarming",
    "Airco": "airco", "Erfpacht": "erfpacht", "Monumentaal": "monumentaal",
}

HIDE = {"Buy", "KK", "InOverleg", "Rent", "Woonwijk", "GasCV"}

def _int(x):
    try: return int(float(x))
    except Exception: return None

def _parse(o, offer):
    p = o.get("properties") or {}
    link = o.get("link") or ""
    parts = [s for s in link.split("/") if s]            # koopwoning/nederland/<provincie>/<id>/<slug>
    prov = parts[2].title() if len(parts) > 3 else None
    ptype = (p.get("HoofdType") or p.get("Woontype") or "woning").split(",")[0].strip()
    on = lambda v: v not in (None, False, "false", "", 0, "0")
    feats = {v for k, v in FEATURE_MAP.items() if on(p.get(k))}
    feats |= {"garage" for k in p if k.startswith("Garage") and on(p[k])}
    feats = sorted(feats)
    if any(k.startswith("Nieuwbouw") and p[k] for k in p): feats.append("nieuwbouw")
    status = (o.get("status") or "")
    if status and status.lower() not in ("beschikbaar", "nieuw"):
        feats.append(status.lower())                     # bv. "onder bod", "verkocht onder voorbehoud"
    img = ((o.get("photo") or {}).get("formats") or {}).get("m")
    street = o.get("street") or ""
    return dict(
        ext_id=str(o["id"]), url=BASE + link, address=f"{street} {o.get('housenumber') or ''}".strip(),
        postcode=o.get("zipcode"), city=o.get("city"), province=prov, offer=offer, ptype=ptype,
        price=(_int(o.get("price")) or None) if (_int(o.get("price")) or 0) >= 1000 else None, living_area=_int(p.get("WoonOpp")), plot_area=_int(p.get("PerceelOpp")),
        rooms=_int(p.get("TotAantalKamers")), bedrooms=_int(p.get("AantalSlaapkamers")),
        bathrooms=_int(p.get("AantalBadkamers")), year_built=_int(p.get("Bouwjaar") or p.get("BouwjaarCV")),
        energy=(p.get("EPAAdvies") or None), features=feats, image=img,
        description=(p.get("AanvaardingOpmerking") or ""),
        details={k: v for k, v in p.items() if v not in (None, False, "", "false", 0) and k not in HIDE})

def fetch(name, cfg):
    """cfg: paths (lijst), pages (max pagina's per pad), delay (sec), offer."""
    seen = set()
    for path in cfg.get("paths", ["/koopwoning/nederland/nieuwste-aanbod"]):
        for page in range(1, cfg.get("pages", 10) + 1):
            for attempt in range(3):
                r = requests.get(BASE + path, params={"page": page}, headers=UA, timeout=(10, 25))
                if r.status_code in (403, 429):          # bot-controle / limiet: meteen stoppen, niet doordrukken
                    raise RuntimeError(f"Huislijn vraagt om rust (HTTP {r.status_code}) bij {path} pagina {page}; later opnieuw")
                if r.status_code == 200: break
                time.sleep(3 * (attempt + 1))
            else:
                raise RuntimeError(f"{path} pagina {page}: HTTP {r.status_code}")
            objs = [json.loads(html.unescape(m)) for m in OBJ.findall(r.text)]
            new = 0
            for o in objs:
                if o.get("id") in seen: continue
                seen.add(o["id"]); new += 1
                l = _parse(o, cfg.get("offer", "koop")); l["source"] = name
                yield l
            if not objs: break          # pas stoppen als de pagina echt leeg is (overlap met eerder pad is ok)
            time.sleep(cfg.get("delay", 1.5))
