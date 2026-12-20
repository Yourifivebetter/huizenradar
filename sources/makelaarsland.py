"""Makelaarsland.nl (NVM-makelaar, landelijk aanbod). Woning-URL's komen uit property-sitemap.xml
(de paginering van de lijst, ?_p=, staat in robots.txt op Disallow), dan één detailpagina per woning.
Geen postcode op de site: ontdubbeling gaat op plaats + adres."""
import html as html_lib, json, re, time, requests
from bs4 import BeautifulSoup

UA = {"User-Agent": "Mozilla/5.0 (compatible; Huizenradar/1.0; persoonlijk gebruik)"}
BASE = "https://www.makelaarsland.nl"
KEYWORDS = {"balkon": "balkon", "dakterras": "dakterras", "lift": "lift", "zonnepanelen": "zonnepanelen",
            "airco": "airco", "vloerverwarming": "vloerverwarming", "warmtepomp": "warmtepomp",
            "carport": "carport", "monument": "monumentaal", "open haard": "open haard"}

def _get(url, tries=3):
    for i in range(tries):
        try:
            r = requests.get(url, headers=UA, timeout=25)
            if r.status_code == 200: return r.text
            if r.status_code == 404: return None
        except requests.RequestException: pass
        time.sleep(3 * (i + 1))
    raise RuntimeError(f"{url}: niet bereikbaar")

def _int(x):
    try: return int(re.sub(r"[^\d]", "", x))
    except Exception: return None

def _naam(html):
    """(adres, plaats) uit <title>: 'Te koop: Wageweg 78 A, Alkmaar - Makelaarsland'."""
    t = re.search(r"<title>\s*(?:Te koop:\s*)?(.*?)\s*(?:[-|–]\s*Makelaarsland)?\s*</title>", html, re.S)
    if t and "," in t.group(1):
        a, c = html_lib.unescape(t.group(1)).rsplit(",", 1)
        return a.strip(), c.strip()
    return None

def _detail(html):
    s = BeautifulSoup(html, "lxml")
    t = s.get_text(" | ", strip=True)
    t = t.split("Ook interessant")[0]
    g = lambda pat: (m.group(1) if (m := re.search(pat, t)) else None)
    d = {}
    d["living_area"] = _int(g(r"Woonoppervlakte \| (\d+)") or "")
    plot = _int(g(r"Perceel(?:oppervlakte)? \| ([\d.]+)\s*m") or "") or _int(g(r"perceeloppervlakte: ([\d.]+)") or "")
    d["plot_area"] = plot or None
    k = re.search(r"Aantal kamers \| (\d+) kamers?(?: \(waarvan (\d+) slaapkamer)?", t)
    if k: d["rooms"] = int(k.group(1)); d["bedrooms"] = int(k.group(2)) if k.group(2) else None
    d["bathrooms"] = _int(g(r"Aantal badkamers \| (\d+)") or "")
    d["year_built"] = _int(g(r"Bouwjaar \| (\d{4})") or "")
    e = g(r"Energielabel \| ([A-G])")
    d["energy"] = e
    pt = g(r"Soort (?:Appartement|woonhuis|woning|bedrijfsruimte)\s*\|\s*([^|]+)")
    d["ptype"] = (pt or "woning").split(",")[0].strip()
    low = t.lower()
    f = {v for k, v in KEYWORDS.items() if k in low}
    if re.search(r"(?<!geen )erfpacht", low) and not re.search(r"geen erfpacht|eigen grond|volle eigendom", low): f.add("erfpacht")
    if re.search(r"\| Tuin \|", t) or "achtertuin" in low or "voortuin" in low: f.add("tuin")
    gar = g(r"Garage \| Soort \| ([^|]+)")
    if gar and "geen" not in gar.lower(): f.add("garage")
    if "berging" in low and not re.search(r"geen berging", low): f.add("berging")
    d["features"] = sorted(f)
    m = re.search(r'"description":\s*"((?:[^"\\]|\\.)*)"', html)
    try: d["description"] = json.loads('"' + m.group(1) + '"') if m else ""
    except Exception: d["description"] = m.group(1) if m else ""
    main = html.split("Ook interessant")[0]                 # niet de foto's van 'ook interessant'-woningen
    ids = list(dict.fromkeys(re.findall(r"https://media\.nvm\.nl/(?:\d+x/)?([0-9a-f]{8}-[0-9a-f-]{27})", main)))
    d["images"] = [f"https://media.nvm.nl/1024x/{i}" for i in ids]
    return d

def fetch(name, cfg):
    sm = _get(f"{BASE}/property-sitemap.xml") or ""
    urls = [u for u in re.findall(r"<loc>(.*?)</loc>", sm) if re.search(r"/huis-kopen/.+/$", u)]
    import db
    for href in urls[: cfg.get("max", 2000)]:
        if db.recent(name, href.rstrip("/").split("/")[-1]): continue      # al binnen, overslaan
        time.sleep(cfg.get("delay", 1.0))
        html = _get(href)
        if not html: continue
        d = _detail(html)
        t = BeautifulSoup(html, "lxml").get_text(" | ", strip=True).split("Ook interessant")[0]
        st = re.search(r"Status \| ([^|]+)", t); st = st.group(1).strip().lower() if st else ""
        if st.startswith(("verkocht", "verhuurd")) and "o.v" not in st: continue   # al weg
        m = re.search(r'"price":\s*"(\d+)"', html)
        nm = _naam(html)
        slug = href.rstrip("/").split("/")[-1]
        og = re.search(r'property="og:image"\s+content="([^"]+)"', html)
        price = int(m.group(1)) if m else None
        l = dict(source=name, ext_id=slug, url=href, postcode=None, province=None, offer="koop",
                 address=nm[0] if nm else slug, city=nm[1] if nm else "",
                 price=price if price and price >= 1000 else None, image=og.group(1) if og else None, **d)
        if st and st not in ("in verkoop", "nieuw"): l["features"] = l["features"] + [st]
        yield l
