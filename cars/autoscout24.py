"""AutoScout24.nl: lijstpagina's per merk (robots.txt staat /lst toe), data uit de ingebedde JSON van de pagina.
Per merk de nieuwste `pages_per_make` pagina's (20 auto's per pagina). Stopt bij HTTP 403/429."""
import json, re, time, requests

UA = {"User-Agent": "Mozilla/5.0 (compatible; Huizenradar/1.0; persoonlijk gebruik)"}
BASE = "https://www.autoscout24.nl"

def _slug(make):
    return re.sub(r"[^a-z0-9]+", "-", make.lower().replace("ë", "e").replace("é", "e").replace("ö", "o")).strip("-")

def _page(make, page):
    url = f"{BASE}/lst/{_slug(make)}?sort=age&desc=1&atype=C&ustate=N%2CU&cy=NL&page={page}"
    for i in range(3):
        try: r = requests.get(url, headers=UA, timeout=(10, 25))
        except requests.RequestException: time.sleep(3 * (i + 1)); continue
        if r.status_code in (403, 429): raise RuntimeError(f"AutoScout24 vraagt om rust (HTTP {r.status_code}); later opnieuw")
        if r.status_code == 404: return None
        if r.status_code != 200: time.sleep(3 * (i + 1)); continue
        m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', r.text, re.S)
        if not m: return None
        try: return json.loads(m.group(1))["props"]["pageProps"]
        except Exception: return None
    return None

def _int(x):
    try: return int(re.sub(r"[^\d]", "", str(x))) if x not in (None, "") else None
    except Exception: return None

def _parse(l, name):
    v, tr, loc, sel = l.get("vehicle") or {}, l.get("tracking") or {}, l.get("location") or {}, l.get("seller") or {}
    price = (l.get("price") or {}).get("priceRaw")
    det = {d.get("ariaLabel"): d.get("data") for d in l.get("vehicleDetails") or []}
    kw = hp = None
    m = re.search(r"(\d+)\s*kW\s*\((\d+)\s*PK\)", det.get("Vermogen kW (PK)") or "")
    if m: kw, hp = int(m.group(1)), int(m.group(2))
    fr = tr.get("firstRegistration") or ""
    mm = re.match(r"(\d{2})-(\d{4})", fr)
    imgs = [re.sub(r"/\d+x\d+\.\w+$", "", u) for u in (l.get("images") or [])[:12]]
    if not l.get("url") or not v.get("make"): return None
    details = {k: val for k, val in {"Actieradius": det.get("actieradius"), "Motorinhoud": v.get("engineDisplacementInCCM"),
               "Garantie/keurmerken": ", ".join(s.get("name") for s in l.get("seals") or [] if s.get("name")) or None}.items() if val}
    return dict(source=name, ext_id=l["id"], url=BASE + l["url"], make=v.get("make"), model=v.get("model"), variant=(v.get("modelVersionInput") or v.get("variant") or "") or None,
                title=l.get("title"), price=int(price) if price and price >= 100 else None, mileage=_int(tr.get("mileage")),
                year=int(mm.group(2)) if mm else None, month=int(mm.group(1)) if mm else None, fuel=v.get("fuel"), transmission=v.get("transmission"),
                power_kw=kw, power_hp=hp, engine_cc=_int(v.get("engineDisplacementInCCM")), seller_type={"Dealer": "dealer", "PrivateSeller": "particulier"}.get(sel.get("type"), sel.get("type")),
                seller_name=(sel.get("companyName") or None), city=(loc.get("city") or "").title() or None, zip=loc.get("zip"),
                price_label=tr.get("priceLabel") if tr.get("priceLabel") not in (None, "unknown") else None, images=imgs, details=details)

def fetch(name, cfg):
    seen = set()
    for make in cfg["makes"]:
        for p in range(1, cfg.get("pages_per_make", 25) + 1):
            pp = _page(make, p); time.sleep(cfg.get("delay", 1.2))
            if not pp: break
            items = pp.get("listings") or []
            for l in items:
                r = _parse(l, name)
                if r and r["ext_id"] not in seen: seen.add(r["ext_id"]); yield r
            if p >= int(pp.get("numberOfPages") or 1) or len(items) < 20: break
