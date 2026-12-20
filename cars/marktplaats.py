"""Marktplaats.nl auto's: lijstpagina's per merk (/l/auto-s/<merk>/p/N/, door robots.txt toegestaan), data uit de ingebedde JSON.
Per merk de nieuwste `pages_per_make` pagina's (30 per pagina). Stopt bij HTTP 403/429."""
import json, re, time, requests

UA = {"User-Agent": "Mozilla/5.0 (compatible; Huizenradar/1.0; persoonlijk gebruik)"}
BASE = "https://www.marktplaats.nl"
FUEL = {"Hybride Elektrisch/Benzine": "Elektro/Benzine", "Hybride Elektrisch/Diesel": "Elektro/Diesel", "Elektrisch": "Elektrisch"}
GEAR = {"Automaat": "Automatisch", "Handgeschakeld": "Handgeschakeld", "Half-automaat": "Half/Semi-automaat", "Semi-automaat": "Half/Semi-automaat"}

def _slug(make):
    return re.sub(r"[^a-z0-9]+", "-", make.lower().replace("ë", "e").replace("é", "e").replace("ö", "o")).strip("-")

def _page(make, p):
    path = f"/l/auto-s/{_slug(make)}/" + (f"p/{p}/" if p > 1 else "")
    for i in range(3):
        try: r = requests.get(BASE + path + "?sortBy=SORT_INDEX&sortOrder=DECREASING", headers=UA, timeout=(10, 25))
        except requests.RequestException: time.sleep(3 * (i + 1)); continue
        if r.status_code in (403, 429): raise RuntimeError(f"Marktplaats vraagt om rust (HTTP {r.status_code}); later opnieuw")
        if r.status_code == 404: return None
        if r.status_code != 200: time.sleep(3 * (i + 1)); continue
        m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', r.text, re.S)
        if not m: return None
        try: return json.loads(m.group(1))["props"]["pageProps"]["searchRequestAndResponse"]
        except Exception: return None
    return None

def _int(x):
    try: return int(re.sub(r"[^\d]", "", str(x))) if x not in (None, "") else None
    except Exception: return None

def _img(u):
    u = re.sub(r"\?rule=.*$", "", u or "")
    if u.startswith("//"): u = "https:" + u
    return u + "?rule=ecg_mp_eps$_#.jpg" if u.startswith("https://images.marktplaats.com/") else None

def _parse(l, make, name):
    at = {a.get("key"): a for a in (l.get("attributes") or []) + (l.get("extendedAttributes") or [])}
    val = lambda k: (at.get(k) or {}).get("value")
    if not l.get("vipUrl") or not l.get("itemId"): return None
    cents = (l.get("priceInfo") or {}).get("priceCents") or 0
    price = cents // 100 if cents >= 100000 else None            # onder €1.000 = "bieden", "ruilen" e.d.
    title = (l.get("title") or "").strip()
    model = val("model")
    variant = re.sub(r"^" + re.escape(make) + r"\s*", "", title, flags=re.I)
    if model: variant = re.sub(r"^" + re.escape(model) + r"\s*", "", variant, flags=re.I)
    pics = [x for x in (_img(u) for u in (l.get("imageUrls") or [])) if x]
    for pic in l.get("pictures") or []:
        u = _img(pic.get("url") or pic.get("mediumUrl"))
        if u and u not in pics: pics.append(u)
    details = {}
    if val("body"): details["Carrosserie"] = val("body")
    if val("condition"): details["Staat"] = val("condition")
    if val("exteriorcolor") or val("color"): details["Kleur"] = val("exteriorcolor") or val("color")
    if val("serviceHistory"): details["Onderhoud"] = ", ".join((at["serviceHistory"].get("values") or [val("serviceHistory")]))
    opts = (at.get("options") or {}).get("values") or []
    if opts: details["Opties"] = ", ".join(opts[:25])
    if l.get("description"): details["Omschrijving"] = l["description"]
    seller = l.get("sellerInformation") or {}
    return dict(source=name, ext_id=l["itemId"], url=BASE + l["vipUrl"], make=make, model=model, variant=variant or None, title=title,
                price=price, mileage=_int(val("mileage")), year=_int(val("constructionYear")), month=None,
                fuel=FUEL.get(val("fuel"), val("fuel")), transmission=GEAR.get(val("transmission"), val("transmission")),
                power_kw=None, power_hp=None, engine_cc=None, seller_type="dealer" if seller.get("showWebsiteUrl") else None,
                seller_name=seller.get("sellerName"), city=(l.get("location") or {}).get("cityName"), zip=None, price_label=None,
                images=pics[:12], details=details)

def fetch(name, cfg):
    seen = set()
    makes = list(cfg["makes"]); k = (int(time.time() // 86400) * 12) % len(makes)
    makes = makes[k:] + makes[:k]            # elke nacht ander beginmerk: bij een 403 komen de andere merken de volgende nacht aan bod
    for make in makes:
        for p in range(1, cfg.get("pages_per_make", 20) + 1):
            sr = _page(make, p); time.sleep(cfg.get("delay", 1.5))
            if not sr: break
            items = sr.get("listings") or []
            for l in items:
                if l.get("priorityProduct") == "TOPADVERTENTIE" and False: continue
                r = _parse(l, make, name)
                if r and r["ext_id"] not in seen: seen.add(r["ext_id"]); yield r
            if p >= int(sr.get("maxAllowedPageNumber") or 1) or len(items) < 10: break
