"""ViaBOVAG.nl: BOVAG-erkende autobedrijven. Lijstpagina's via het pad (/auto/pagina-N, door robots.txt toegestaan), kaarten uit de HTML.
Per run een ander deel van de pagina's (op basis van de datum), `pages_per_run` pagina's van 24 auto's. Alleen coverfoto; stopt bij HTTP 403/429."""
import re, time, requests
from bs4 import BeautifulSoup

UA = {"User-Agent": "Mozilla/5.0 (compatible; Huizenradar/1.0; persoonlijk gebruik)"}
BASE = "https://www.viabovag.nl"
FUELS = {"Elektriciteit": "Elektrisch", "Overige": "Overig", "Benzine": "Benzine", "Diesel": "Diesel", "Elektrisch": "Elektrisch", "Plug-in hybride": "Elektro/Benzine", "Hybride": "Elektro/Benzine", "Hybride benzine": "Elektro/Benzine",
         "Hybride diesel": "Elektro/Diesel", "LPG": "LPG", "CNG": "Gecomprimeerd aardgas", "Waterstof": "Waterstof"}

OP = 15          # zoveel pagina's achter elkaar zonder nieuwe auto: stoppen
MAX_PAGINA = 4166   # de site toont niet meer dan 100.000 auto's: vanaf pagina 4167 komt steeds dezelfde pagina terug

def _get(url):
    for i in range(3):
        try: r = requests.get(url, headers=UA, timeout=(10, 30))
        except requests.RequestException: time.sleep(3 * (i + 1)); continue
        if r.status_code in (403, 429): raise RuntimeError(f"ViaBOVAG vraagt om rust (HTTP {r.status_code}); later opnieuw")
        if r.status_code == 200: return r.text
        if r.status_code == 404: return None
        time.sleep(3 * (i + 1))
    return None

def _num(s): return int(re.sub(r"\D", "", s)) if s else None

def _card(c, name):
    a = c.select_one("a[href*='/auto/aanbod/']")
    h2 = c.select_one("h2")
    if not a or not h2: return None
    toks = [t for t in c.get_text("|", strip=True).split("|") if t]
    sp = h2.find("span"); variant = sp.get_text(strip=True) if sp else None
    title = re.sub(r"\s+", " ", h2.get_text(" ", strip=True)).replace(variant or "\0", "").strip()
    make_model = [t for t in toks[:2]]
    make = make_model[0] if make_model else None; model = make_model[1] if len(make_model) > 1 else None
    km = next((_num(t) for t in toks if re.fullmatch(r"[\d.]+ km", t)), None)
    ym = next((re.fullmatch(r"(\d{2})-(\d{4})", t) for t in toks if re.fullmatch(r"\d{2}-\d{4}", t)), None)
    fuel = next((FUELS[t] for t in toks if t in FUELS), None)
    pk = next((re.fullmatch(r"(\d+) pk \((\d+) kW\)", t) for t in toks if re.fullmatch(r"\d+ pk \(\d+ kW\)", t)), None)
    pi = next((i for i, t in enumerate(toks) if re.fullmatch(r"\d{1,3}(?:\.\d{3})*,-", t)), None)
    price = _num(toks[pi][:-2]) if pi is not None else None
    city = None
    if pi is not None:
        j = pi + 1
        while j < len(toks) and re.search(r"BTW|Prijs|^Vergelijk", toks[j]): j += 1
        if j < len(toks) and toks[j] not in ("Vergelijk", "Bekijk details", "Bel aanbieder"): city = toks[j].title()
    img = c.select_one("img")
    srcs = (img.get("srcset") or img.get("srcSet") or "") if img else ""
    cover = None
    if srcs:
        u = re.findall(r"(https://[^\s,]+?)-(\d+)w\.jpg", srcs)
        if u: cover = max(u, key=lambda x: int(x[1]))[0]
    cover = (cover + "-640w.jpg") if cover else None
    href = a["href"]; ext = href.rsplit("-", 1)[-1]
    zakelijk = any("Excl. BTW" in t for t in toks) and any("zakelijk" in t.lower() for t in toks)
    return dict(source=name, ext_id=ext, url=BASE + href, make=make, model=model, variant=variant, title=f"{make} {model}".strip(),
                price=price if price and price >= 100 else None, mileage=km, year=int(ym.group(2)) if ym else None, month=int(ym.group(1)) if ym else None,
                fuel=fuel, transmission=None, power_hp=int(pk.group(1)) if pk else None, power_kw=int(pk.group(2)) if pk else None, engine_cc=None,
                seller_type="dealer", seller_name=None, city=city, zip=None, price_label=None, images=[cover] if cover else [],
                details={"Keurmerk": next((t for t in toks if "BOVAG" in t and len(t) < 50), "BOVAG")} | ({"Let op": "Prijs voor zakelijke kopers (excl. BTW)"} if zakelijk else {}))

def fetch(name, cfg):
    first = _get(BASE + "/auto")
    if not first: return
    last = min(max([int(x) for x in re.findall(r"/auto/pagina-(\d+)", first)] or [1]), MAX_PAGINA)
    n = min(cfg.get("pages_per_run", 300), last)
    start = 1 if n >= last else (int(time.time() // 86400) * n) % max(last, 1) + 1
    if cfg.get("deel"):                     # volledige ronde in stukken: deel i van d
        i, d = cfg["deel"]
        start = (i - 1) * last // d + 1
        n = i * last // d - start + 1
    print(f"[{name}] {last} pagina's in totaal, deze run {n}", flush=True)
    seen, niets_nieuws = set(), 0
    for k in range(n):
        p = (start + k - 1) % last + 1
        html = _get(f"{BASE}/auto" + (f"/pagina-{p}" if p > 1 else "")); time.sleep(cfg.get("delay", 1.2))
        cards = BeautifulSoup(html, "lxml").select("[data-testid=vehicle-card]") if html else []
        voor = len(seen)
        for c in cards:
            r = _card(c, name)
            if r and r["ext_id"] not in seen: seen.add(r["ext_id"]); yield r
        niets_nieuws = 0 if len(seen) > voor else niets_nieuws + 1
        if niets_nieuws >= OP:          # de site geeft lege of steeds dezelfde pagina's: doorgaan heeft geen zin
            raise RuntimeError(f"ViaBOVAG: {OP} pagina's zonder nieuwe auto's (pagina {p}, {len(cards)} kaarten, {len(seen)} gevonden)")
