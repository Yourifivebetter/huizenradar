"""Generieke adapter: leest schema.org JSON-LD (RealEstateListing / Residence / Product / Offer)
uit lijstpagina's. Werkt voor sites die dit netjes publiceren (veel makelaars-sites).
Niet getest tegen een live site: controleer per site.
Respecteer robots.txt en de voorwaarden van de site."""
import json, re, time, requests
from bs4 import BeautifulSoup

UA = {"User-Agent": "Huizenradar/1.0 (persoonlijk gebruik)"}

def _walk(node):
    if isinstance(node, list):
        for n in node: yield from _walk(n)
    elif isinstance(node, dict):
        yield node
        for v in node.values(): yield from _walk(v)

def _num(x):
    try: return int(float(re.sub(r"[^\d.]", "", str(x))))
    except Exception: return None

def fetch(name, cfg):
    seen = set()
    for tpl in cfg["urls"]:
        for page in range(1, cfg.get("pages", 1) + 1):
            r = requests.get(tpl.format(page=page), headers=UA, timeout=20)
            if r.status_code != 200: break
            soup = BeautifulSoup(r.text, "lxml")
            found = 0
            for s in soup.find_all("script", type="application/ld+json"):
                try: data = json.loads(s.string or "")
                except Exception: continue
                for n in _walk(data):
                    t = str(n.get("@type", ""))
                    if not re.search(r"RealEstateListing|Residence|House|Apartment|SingleFamilyResidence", t): continue
                    addr = n.get("address") or {}
                    if isinstance(addr, str): addr = {"streetAddress": addr}
                    offers = n.get("offers") or {}
                    if isinstance(offers, list): offers = offers[0] if offers else {}
                    url = n.get("url") or ""
                    if not url or url in seen: continue
                    seen.add(url); found += 1
                    img = n.get("image"); img = img[0] if isinstance(img, list) and img else img
                    yield dict(source=name, ext_id=url, url=url, address=addr.get("streetAddress"),
                               postcode=addr.get("postalCode"), city=addr.get("addressLocality"),
                               province=addr.get("addressRegion"), offer=cfg.get("offer", "koop"),
                               ptype=(n.get("accommodationCategory") or "woning"),
                               price=_num(offers.get("price")), living_area=_num((n.get("floorSize") or {}).get("value")),
                               plot_area=_num((n.get("lotSize") or {}).get("value")),
                               rooms=_num(n.get("numberOfRooms")), bedrooms=_num(n.get("numberOfBedrooms")),
                               bathrooms=_num(n.get("numberOfBathroomsTotal")), year_built=_num(n.get("yearBuilt")),
                               energy=None, features=[], image=img if isinstance(img, str) else None,
                               description=n.get("description"))
            if not found: break
            time.sleep(cfg.get("delay", 2))
