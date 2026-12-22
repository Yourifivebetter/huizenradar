"""Extra bronnen: makelaarsketens en autodealergroepen die hun aanbod in een sitemap (of simpele lijst) publiceren.

Gebruik:  python extra.py                      alle bronnen
          python extra.py rotsvast wensink     alleen deze
          EXTRA_MAX=200 python extra.py        maximaal 200 advertentiepagina's per bron per keer (standaard 1500)

Werking: de sitemap is de waarheid. Nieuwe advertenties worden opgehaald, bekende alleen als "nog aanwezig" gemarkeerd
(en na 7 dagen opnieuw gelezen voor prijswijzigingen), verdwenen advertenties worden verwijderd.
Bij HTTP 403/429 stopt die bron meteen."""
import concurrent.futures as cf, gzip, html, json, os, re, sys, threading, time, traceback
import requests
import db, cars, bewaking, markt

UA = {"User-Agent": "Mozilla/5.0 (compatible; Zoekradar/1.0; persoonlijk gebruik)"}
MAX = int(os.environ.get("EXTRA_MAX", "1500"))
DELAY = float(os.environ.get("EXTRA_DELAY", "0.8"))
OPNIEUW = 7 * 86400
VERSIE = {"broekhuis": 2, "poncenter": 2, "century": 2, "era": 2, "vanderlinden": 2}     # ophogen na een parserverbetering: dan worden bekende advertenties opnieuw gelezen
LOCK = threading.Lock()                 # sqlite: één schrijver tegelijk


class Geblokkeerd(Exception):
    pass


# RE/MAX verbreekt na een paar honderd snelle verzoeken de verbinding: daar rustiger en minder per nacht
RUSTIG = {"remax": (2.5, 150)}        # bron: (pauze in seconden, maximaal per ronde)
OP_RIJ = 5                            # zoveel verbindingsfouten achter elkaar: stoppen voor vandaag


def get(s, url):
    r = s.get(url, timeout=(10, 40))
    if r.status_code in (403, 429):
        raise Geblokkeerd(f"HTTP {r.status_code} op {url}")
    return r


def locs(s, url):
    r = get(s, url)
    r.raise_for_status()
    b = gzip.decompress(r.content) if r.content[:2] == b"\x1f\x8b" else r.content
    return [html.unescape(u) for u in re.findall(r"<loc>\s*([^<]+?)\s*</loc>", b.decode("utf8", "replace"))]


# ---------------------------------------------------------------- hulpjes om pagina's te lezen
class Pagina:
    def __init__(self, url, h):
        self.url, self.h = url, h
        t = re.sub(r"<(script|style|svg|nav)\b[^>]*>.*?</\1>", "", h, flags=re.S)
        self.t = [x for x in (" ".join(html.unescape(p).split()) for p in re.split(r"<[^>]+>", t)) if x]

    def na(self, *labels):
        """Tekst die direct na een label staat (bv. 'Woonoppervlakte' -> '92 m')."""
        for lab in labels:
            for i, x in enumerate(self.t[:-1]):
                if x.rstrip(":").strip().lower() == lab.lower():
                    return self.t[i + 1].lstrip(": ").strip()
        return None

    def ld(self, *types):
        for m in re.findall(r"application/ld\+json[^>]*>(.*?)</script>", self.h, re.S):
            try:
                d = json.loads(m.strip())
            except ValueError:
                continue
            for x in (d if isinstance(d, list) else d.get("@graph", [d])):
                if isinstance(x, dict) and x.get("@type") in types:
                    return x
        return {}

    def meta(self, naam):
        m = re.search(r'<meta[^>]+(?:property|name)="%s"[^>]*?content="([^"]*)"' % re.escape(naam), self.h)
        return html.unescape(m.group(1)).strip() if m else None

    def fotos(self, patroon, basis=""):
        uit = []
        for u in re.findall(patroon, self.h):
            u = html.unescape(u)
            u = basis + u if u.startswith("/") else u
            if u not in uit:
                uit.append(u)
        return uit[:12]


def getal(x):
    """'€ 1.250,- /mnd' -> 1250, '92 m' -> 92."""
    m = re.search(r"\d[\d.]*", str(x or ""))
    return int(m.group(0).replace(".", "")) if m else None


def euro(x):
    return getal(x) if x and "€" in x else None


def label_energie(x):
    m = re.match(r"\s*(A\+{0,5}|[B-G])\b", x or "")
    return m.group(1) if m else None


def heel(v):
    """Een geheel getal of niets: sites leveren soms "" of "92.5" in hun gegevens."""
    if isinstance(v, str):
        m = re.fullmatch(r"\s*(\d+)\.(\d{1,2})\s*", v)      # decimale punt, geen duizendtalpunt
        return int(m.group(1)) if m else getal(v)
    return int(v) if isinstance(v, (int, float)) else None


def plaatsnaam(x):
    """"Hengelo OV" -> "Hengelo": een provincieafkorting erachter vindt de kaart niet."""
    return re.sub(r"\s+\(?(OV|GLD|NH|ZH|NB|LB|UT|FR|GR|DR|FL|ZL)\)?$", "", x.strip()) if isinstance(x, str) else x


def woning(p, **kw):
    fotos = kw.pop("fotos", [])
    basis = dict(url=p.url, postcode=None, city=None, province=None, offer="koop", ptype=None, price=None, living_area=None, plot_area=None,
                 rooms=None, bedrooms=None, bathrooms=None, year_built=None, energy=None, features=[], description=(p.meta("description") or "")[:600],
                 image=fotos[0] if fotos else None, images=fotos, details={})
    basis.update(kw)
    basis["city"] = plaatsnaam(basis["city"])
    for k in ("price", "living_area", "plot_area", "rooms", "bedrooms", "bathrooms", "year_built"):
        basis[k] = heel(basis[k])
    if basis["postcode"]:
        basis["postcode"] = re.sub(r"\s", "", basis["postcode"]).upper()
    if basis["ptype"]:
        basis["ptype"] = basis["ptype"].split(",")[0].strip()
    return basis if basis.get("address") and basis.get("city") else None


def status_kenmerk(p, woorden=("verkocht", "verhuurd", "onder bod", "onder optie", "verkocht onder voorbehoud", "verhuurd onder voorbehoud")):
    for x in p.t[:400]:
        w = x.lower().strip(" .")
        if w in ("beschikbaar", "te koop", "te huur"):
            return []
        if w in woorden:
            return ["onder bod" if w.startswith("onder") else "verkocht"]
    return []


# ---------------------------------------------------------------- huizen
def lijst_ikwilhuren(s):
    uit, n = set(), 1
    for n in range(1, 400):
        h = get(s, f"https://ikwilhuren.nu/aanbod/?page={n}").text
        nieuw = {"https://ikwilhuren.nu" + u for u in re.findall(r'href="(/object/[^"]+)"', h)} - uit
        if not nieuw:
            break
        uit |= nieuw
        time.sleep(DELAY)
    return sorted(uit)


def p_ikwilhuren(p):
    for i, x in enumerate(p.t[:-3]):
        kop = x.rstrip(":").lower() if x.endswith(":") else ""
        m = re.match(r"(\d{4}\s?[A-Z]{2})\s+(.+?)\s*(?:\((.+)\))?$", p.t[i + 2]) if kop.startswith(("te huur", "verhuurd", "onder optie")) else None
        if m:
            return woning(p, address=p.t[i + 1], postcode=m.group(1), city=m.group(2), ptype=m.group(3), offer="huur",
                          price=euro(p.na("Huurprijs")) or euro(p.t[i + 3]), living_area=getal(p.na("Woonoppervlakte")),
                          bedrooms=getal(p.na("Slaapkamers")), energy=label_energie(p.na("Energielabel")),
                          fotos=p.fotos(r'"(/media/[^"]+/1600/[^"]+\.(?:jpe?g|webp))"', "https://ikwilhuren.nu"),
                          features=[] if kop == "te huur" else ["verkocht"])


def lijst_rotsvast(s):
    uit = []
    for sm in locs(s, "https://www.rotsvast.nl/sitemap_index.xml"):
        if "property-sitemap" in sm:
            uit += [u for u in locs(s, sm) if re.search(r"rotsvast\.nl/huren/[^/]+/$", u)]
    return uit


def p_rotsvast(p):
    titel = p.meta("og:title") or ""
    if "," not in titel:
        return None
    straat, plaats = [x.strip() for x in titel.split(" - Rotsvast")[0].rsplit(",", 1)]
    nr = re.search(r"/huren/.*?-(\d+[a-z]?(?:-\d+)?)-[a-z\-]+-h\d+/$", p.url)
    if nr and not re.search(r"\d", straat):
        straat += " " + nr.group(1)
    code = re.search(r"-(h\d+)/$", p.url)
    return woning(p, address=straat, city=plaats, offer="huur", ptype=p.na("Type"), price=euro(p.na("Kale huur", "Totale huur")),
                  living_area=getal(p.na("Oppervlakte")), rooms=getal(p.na("Aantal kamers")), bedrooms=getal(p.na("Aantal slaapkamers")),
                  fotos=p.fotos(r'"(https://www\.rotsvast\.nl/app/uploads/wpararius/media/%s/[^"]+-\d+x\d+\.jpe?g)"' % (code.group(1).upper() if code else "[^/]+")),
                  features=status_kenmerk(p) if (p.na("Status") or "").lower() != "beschikbaar" else [])


def p_hoekstra(p):
    d = p.ld("RealEstateListing")
    a = (d.get("contentLocation") or {}).get("address") or {}
    if not a:
        return None
    fotos = p.fotos(r'((?:https://hoekstraenvaneck\.nl)?/media/resized/2/[0-9a-f\-]+/1200x1200_[^"\'\s?]+)', "https://hoekstraenvaneck.nl")
    return woning(p, address=a.get("streetAddress"), postcode=a.get("postalCode"), city=a.get("addressLocality"),
                  offer="huur" if "/huur/" in p.url else "koop", price=(d.get("offers") or {}).get("price"), ptype=p.na("Type"),
                  living_area=getal(p.na("Woonoppervlakte")), plot_area=getal(p.na("Perceeloppervlakte")), year_built=getal(p.na("Bouwjaar")),
                  bedrooms=getal(p.na("Aantal slaapkamers")), energy=label_energie(p.na("Energielabel")),
                  fotos=fotos or [u for u in [d.get("image")] if isinstance(u, str)], features=status_kenmerk(p))


def p_remax(p):
    d = p.ld("RealEstateListing")
    a, o = d.get("address") or {}, d.get("itemOffered") or {}
    if not a:
        return None
    prijs = next((x for x in p.t if re.match(r"€\s*\d[\d.]+.*(k\.k\.|v\.o\.n\.|p/?m|per maand)", x, re.I)), None)
    return woning(p, address=a.get("streetAddress"), postcode=a.get("postalCode"), city=a.get("addressLocality"),
                  offer="huur" if "Te huur" in p.t[:200] else "koop", price=euro(prijs), ptype=p.na("Type woning"),
                  living_area=(o.get("floorSize") or {}).get("value"), bedrooms=o.get("numberOfBedrooms"), rooms=getal(p.na("Aantal kamers")),
                  year_built=o.get("yearBuilt"), energy=label_energie(p.na("Energielabel")), description=(d.get("description") or "")[:600],
                  fotos=p.fotos(r'"(https://cloud0\d\.topsite\.nl/properties/[^"]+?\.(?:jpe?g|webp)(?:\?t=\d+)?)"'), features=status_kenmerk(p))


def p_vanderlinden(p):
    i = next((k for k, x in enumerate(p.t) if x.startswith("€")), None)
    m = re.match(r"(.+?) te (koop|huur)\b", next(iter(re.findall(r"<title>(.*?)</title>", p.h, re.S)), ""))
    if i is None or not m:
        return None
    plaats, vol = p.t[i - 1], html.unescape(m.group(1)).strip()
    kop = p.t[max(i - 4, 0):i]
    if any(x.upper().startswith("INGETROKKEN") for x in kop):          # van de markt gehaald
        return None
    adres = re.sub(r"\s+%s$" % re.escape(plaats), "", vol, flags=re.I)
    soort = p.na("Type woning")
    if not soort and re.search(r"\b(garagebox|box|parkeerplaats|stallingsplaats|staanplaats)\b", vol, re.I):
        soort = "Garagebox"
    return woning(p, address=adres, city=plaats, offer=m.group(2), price=euro(p.t[i]), ptype=soort,
                  living_area=getal(p.na("Woon oppervlakte", "Woonoppervlakte", "Oppervlakte")), plot_area=getal(p.na("Perceel")), bedrooms=getal(p.na("Slaapkamers")), rooms=getal(p.na("Aantal kamers")),
                  bathrooms=getal(p.na("Badkamers")), year_built=getal(p.na("Bouwjaar")),
                  energy=next((x for x in kop if re.fullmatch(r"A\+{0,5}|[B-G]", x)), None),
                  fotos=p.fotos(r'"(/media_bb/thumbs/1200x800/\d+\.jpg)"', "https://www.vanderlinden.nl"),
                  features=["verkocht"] if any(re.match(r"(VERKOCHT|VERHUURD)", x) for x in kop) else [])


def p_era(p):
    i = next((k for k, x in enumerate(p.t) if x.startswith("€") and k > 2), None)
    if i is None:
        return None
    adres, plaats = p.t[i - 2], p.t[i - 1]
    fotos = p.fotos(r'(/blobs/era/w1200h800/[^"\'\s),]+?-foto-\d+\.jpg)', "https://www.era.nl")
    return woning(p, address=adres, city=plaats, offer="huur" if re.search(r"p\.?m|per maand", p.t[i], re.I) else "koop", price=euro(p.t[i]),
                  ptype=p.na("Soort"), living_area=getal(p.na("Woonoppervlakte")), plot_area=getal(p.na("Perceel")), rooms=getal(p.na("Kamers")),
                  bedrooms=getal(p.na("Slaapkamers")), energy=label_energie(p.na("Energielabel")), fotos=fotos, features=status_kenmerk(p))


def lijst_123wonen(s):
    x = get(s, "https://www.123wonen.nl/services/google/xml.sitemap").text
    grens = time.strftime("%Y-%m-%d", time.gmtime(time.time() - 120 * 86400))      # oude regels zijn vrijwel allemaal verhuurd
    return [html.unescape(u) for u, d in re.findall(r"<loc>\s*([^<]+?)\s*</loc>\s*<lastmod>(\d{4}-\d\d-\d\d)", x)
            if re.search(r"/(huur|koop)/[^/]+/[^/]+/", u) and d >= grens]


def p_123wonen(p):
    m = re.search(r"/(huur|koop)/([^/]+)/", p.url)
    titel = " ".join(x for x in p.t if re.fullmatch(r"[^,|]+, [^,|]+", x) and len(x) < 90).split(", ")
    k = next((i for i, x in enumerate(p.t) if re.fullmatch(r"[^,]+, [^,]+", x) and m and x.split(", ")[1].lower().replace(" ", "-") == m.group(2).replace("+", "-")), None)
    if k is None:
        return None
    straat, plaats = p.t[k].rsplit(", ", 1)
    return woning(p, address=straat, city=plaats, offer=m.group(1), price=euro(next((x for x in p.t[k:k + 40] if x.startswith("€")), None)),
                  ptype=p.na("Type"), living_area=getal(p.na("Woonoppervlakte")), rooms=getal(p.na("Kamers")), bedrooms=getal(p.na("Slaapkamers")),
                  energy=label_energie(p.na("Energielabel")), year_built=getal(p.na("Bouwjaar")),
                  fotos=p.fotos(r'"(https://www\.static\.123wonen\.nl/files/object_data/cache/s1024768/[^"]+\.jpg)"'), features=status_kenmerk(p))


def uit_sitemap(url, patroon, niet=None):
    return lambda s: [u for u in locs(s, url) if re.search(patroon, u) and not (niet and re.search(niet, u))]


HUIZEN = {
    "ikwilhuren": (lijst_ikwilhuren, p_ikwilhuren),
    "rotsvast": (lijst_rotsvast, p_rotsvast),
    "hoekstra": (uit_sitemap("https://hoekstraenvaneck.nl/sitemap/properties.xml", r"/woningaanbod/(koop|huur)/"), p_hoekstra),
    "remax": (uit_sitemap("https://www.remax.nl/properties-sitemap.xml", r"/aanbod/.+"), p_remax),
    "vanderlinden": (uit_sitemap("https://www.vanderlinden.nl/sitemap.xml", r"nl/(koopwoning|huurwoning)/[^/]+/\d+/", r"/en/"), p_vanderlinden),
    "era": (uit_sitemap("https://www.era.nl/sitemap.xml", r"/huizenaanbod/[^/]+/[^/]+/.+"), p_era),
    "123wonen": (lijst_123wonen, p_123wonen),
}


# ---------------------------------------------------------------- auto's
BRANDSTOF = (("plug", "Elektro/Benzine"), ("hybride diesel", "Elektro/Diesel"), ("hybride", "Elektro/Benzine"), ("elektr", "Elektrisch"),
             ("electric", "Elektrisch"), ("diesel", "Diesel"), ("benzine", "Benzine"), ("petrol", "Benzine"), ("lpg", "LPG"), ("aardgas", "Gecomprimeerd aardgas"))


def brandstof(x):
    x = (x or "").lower()
    return next((v for k, v in BRANDSTOF if k in x), None)


def bak(x):
    x = (x or "").lower()
    return "Automatisch" if "auto" in x else "Handgeschakeld" if "hand" in x or "manu" in x else None


def auto(p, **kw):
    fotos = kw.pop("fotos", [])
    basis = dict(url=p.url, make=None, model=None, variant=None, title=None, price=None, mileage=None, year=None, month=None, fuel=None,
                 transmission=None, power_kw=None, power_hp=None, engine_cc=None, seller_type="dealer", seller_name=None, city=None, zip=None,
                 price_label=None, images=fotos[:12], details={})
    basis.update(kw)
    basis["city"] = plaatsnaam(basis["city"])
    for k in ("price", "mileage", "year", "month", "power_kw", "power_hp", "engine_cc"):
        basis[k] = heel(basis[k])
    if basis["power_hp"] and not basis["power_kw"]:
        basis["power_kw"] = round(basis["power_hp"] * 0.7355)
    if basis["zip"]:
        basis["zip"] = re.sub(r"\s", "", basis["zip"]).upper()
    if not (basis["make"] and basis["price"]):
        return None
    basis["title"] = basis["title"] or " ".join(x for x in (basis["make"], basis["model"], basis["variant"]) if x)
    return basis


def merk(d):
    b = d.get("brand")
    m = (b.get("name") if isinstance(b, dict) else b) or d.get("manufacturer")
    return re.sub(r"\s+Bedrijfswagens$", "", m) if m else None


VESTIGING = {}                        # url van de vestigingspagina -> (postcode, plaats)


def vestiging(h):
    m = re.search(r'href="(https://www\.[a-z]+\.nl/vestigingen/[a-z0-9\-]+)"', h)
    if not m:
        return None, None
    u = m.group(1)
    if u not in VESTIGING:
        time.sleep(DELAY)
        s = requests.Session()
        s.headers.update(UA)
        t = get(s, u).text
        pc, pl = re.search(r'"postalCode"\s*:\s*"([^"]+)"', t), re.search(r'"addressLocality"\s*:\s*"([^"]+)"', t)
        VESTIGING[u] = (pc.group(1) if pc else None, pl.group(1) if pl else None)
    return VESTIGING[u]


def p_dvauto(p):                      # Wensink, Century, Pon Center (zelfde websiteplatform)
    d = p.ld("Car")
    if not d:
        return None
    o = d.get("offers") or {}
    door = o.get("offeredBy") or {}
    a, motor = door.get("address") or {}, d.get("vehicleEngine") or {}
    motor = motor[0] if isinstance(motor, list) and motor else motor or {}
    model = d.get("model") if isinstance(d.get("model"), str) else None
    variant = (d.get("description") or "").split(" | ")[0]
    variant = re.sub(r"^%s\s+(Bedrijfswagens\s+)?%s\s*" % (re.escape(merk(d) or ""), re.escape(model or "")), "", variant, flags=re.I)
    fotos = d.get("image") if isinstance(d.get("image"), list) else [d.get("image")] if d.get("image") else []
    nr = re.search(r"-(\d{6,})(?:-\d+)?$", p.url)
    meer = p.fotos(r'(https://media-eigenwebsite[a-z]*\.export\.dv\.nl/\d+/%s-\d+\.jpg)' % nr.group(1)) if nr else []
    naam, pc, stad = door.get("name"), a.get("postalCode"), a.get("addressLocality")
    if not stad:                          # Pon Center: adres staat op de vestigingspagina
        pc, stad = vestiging(p.h)
        m = re.search(r'/vestigingen/(pon-center-[a-z0-9\-]+)"', p.h)
        naam = naam or (" ".join(w.capitalize() for w in m.group(1).split("-")) if m else None)
    return auto(p, make=merk(d), model=model, variant=variant or None, price=o.get("price"), mileage=p.na("Kilometerstand"),
                year=d.get("productionDate") or p.na("Bouwjaar"), fuel=brandstof(p.na("Brandstof") or motor.get("fuelType")),
                transmission=bak(d.get("vehicleTransmission") or p.na("Transmissie")), power_hp=getal((motor.get("enginePower") or {}).get("value") or p.na("Vermogen (pk)")),
                seller_name=naam or "Pon Center", city=stad, zip=pc, fotos=meer or fotos)


MERKEN = ("Alfa Romeo", "Land Rover", "Aston Martin", "Lynk & Co", "DS Automobiles", "Rolls-Royce")


def p_century(p):
    if "Kopen" not in p.t:
        return None
    i = p.t.index("Kopen")
    naam, variant = p.t[i - 2], p.t[i - 1].strip(" |")
    m = next((x for x in MERKEN if naam.lower().startswith(x.lower())), naam.split(" ")[0])
    nr = re.search(r"-(\d{6,})(?:-\d+)?$", p.url)
    zaak = next((x for x in reversed(p.t) if re.fullmatch(r"Century [A-Z][\w\- ]{2,25}", x) and x != "Century Autogroep"
                 and "Abonnement" not in x), "Century Autogroep")         # "Privé Abonnement" is een menulink, geen vestiging
    return auto(p, make=m, model=naam[len(m):].strip() or None, variant=variant or None, price=euro(p.t[i + 1]), mileage=p.na("Kilometerstand"),
                year=p.na("Bouwjaar"), fuel=brandstof(p.na("Brandstof")), transmission=bak(p.na("Transmissie")), power_hp=getal(p.na("Vermogen (pk)")),
                seller_name=zaak, city=re.sub(r"^Century (Occasion ?Centrum )?", "", zaak) if zaak != "Century Autogroep" else None,
                fotos=p.fotos(r'"(https://[^"]+/%s-\d+\.jpg)"' % nr.group(1)) if nr else [])


def p_vanmossel(p):
    d = p.ld("Car")
    if not d:
        return None
    om = p.meta("description") or ""       # "Merk Model - jun 2024 - 29.832 km - Plug-in hybride - Automaat - 328 pk (241 kW). Bekijk bij ..."
    delen = [x.strip() for x in om.split(". Bekijk")[0].split(" - ")]
    km = re.search(r"([\d.]+) km", om)
    pk = re.search(r"(\d+) pk", om)
    zaak = re.search(r"Bekijk bij (.+?)(?:\.|$)", om)
    prijs = None
    if "Kopen" in p.t:                     # eerste bedrag na 'Kopen'; bij korting is het tweede bedrag de actuele prijs
        stuk = p.t[p.t.index("Kopen"):][:8]
        bedragen = [euro(x) for x in stuk[:stuk.index("Maak een proefrit") if "Maak een proefrit" in stuk else 4] if re.match(r"€\s*\d", x)]
        prijs = bedragen[-1] if bedragen else None
    pc = next((m for m in (re.match(r"(\d{4}\s?[A-Z]{2})\s+(.+)$", x) for x in p.t) if m), None)
    model = d.get("model") if isinstance(d.get("model"), str) else None
    naam = (d.get("name") or "").split(" | ")[0]
    variant = re.sub(r"^%s\s+%s\s*" % (re.escape(merk(d) or ""), re.escape(model or "")), "", naam, flags=re.I)
    reg = str(d.get("dateVehicleFirstRegistered") or "")
    fotos = d.get("image") if isinstance(d.get("image"), list) else []
    return auto(p, make=merk(d), model=model, variant=variant or None, price=prijs, mileage=km.group(1) if km else None,
                year=reg[:4] or d.get("vehicleModelDate"), month=int(reg[5:7]) if len(reg) >= 7 else None,
                fuel=brandstof(next((x for x in delen[1:] if brandstof(x)), None) or d.get("fuelType")),
                transmission=next((bak(x) for x in delen[1:] if bak(x)), None), power_hp=int(pk.group(1)) if pk else None,
                seller_name=zaak.group(1) if zaak else "Van Mossel", city=pc.group(2) if pc else None, zip=pc.group(1) if pc else None, fotos=fotos)


def p_broekhuis(p):
    d = p.ld("Car")
    if not d:
        return None
    motor = d.get("vehicleEngine") or {}
    img = d.get("image")
    zaak, plek = None, None
    if "Dit voertuig staat bij:" in p.t:          # naam, straat, "3712 DE Zeist"
        i = p.t.index("Dit voertuig staat bij:")
        zaak = p.t[i + 1]
        plek = next((m for m in (re.match(r"(\d{4}\s?[A-Z]{2})\s+(.+)$", x) for x in p.t[i + 2:i + 6]) if m), None)
    else:
        m = re.search(r'"affiliation":"((?:[^"\\]|\\.)+)"', p.h)
        zaak = json.loads(f'"{m.group(1)}"').strip() if m else None
    fotos = p.fotos(r'"((?:https://storage\.googleapis\.com)?/prd-productservice-media/products/\d+/images/[0-9a-f]+/full\.webp)"', "https://storage.googleapis.com")
    return auto(p, make=merk(d), model=p.na("Model"), variant=p.na("Uitvoering"), price=(d.get("offers") or {}).get("price"),
                mileage=p.na("Kilometerstand"), year=d.get("productionDate"), fuel=brandstof(motor.get("fuelType")),
                transmission=bak(d.get("vehicleTransmission")), power_hp=getal((motor.get("enginePower") or {}).get("value")),
                seller_name=zaak or "Broekhuis", zip=plek.group(1) if plek else None,
                city=plek.group(2) if plek else (zaak.split()[-1] if zaak and len(zaak.split()) > 1 else None), fotos=fotos or (img if isinstance(img, list) else [img] if img else []))


def lijst_dv(basis):
    def f(s):
        uit = []
        for sm in locs(s, basis + "/sitemap.xml"):
            if "/vehicle" in sm:
                uit += [u for u in locs(s, sm) if "/p/" in u]
        return uit
    return f


def lijst_vanmossel(s):
    return [u for u in locs(s, "https://www.vanmossel.nl/__sitemap__/nl-NL.xml") if re.search(r"vanmossel\.nl/voorraad/\d+-", u)]


def lijst_broekhuis(s):
    uit = []
    for sm in locs(s, "https://broekhuis.nl/product/sitemap.xml"):
        uit += [u for u in locs(s, sm) if "/aanbod/auto/" in u]
    return uit


AUTOS = {
    "vanmossel": (lijst_vanmossel, p_vanmossel),
    "broekhuis": (lijst_broekhuis, p_broekhuis),
    "wensink": (lijst_dv("https://www.wensink.nl"), p_dvauto),
    "poncenter": (lijst_dv("https://www.poncenter.nl"), p_dvauto),
    "century": (lijst_dv("https://www.century.nl"), p_century),
}


# ---------------------------------------------------------------- uitvoeren
def ext_id(url):
    return re.sub(r"^https?://[^/]+/", "", url).strip("/")


def draai(naam):
    autos = naam in AUTOS
    tabel = "cars" if autos else "listings"
    lijst, lees = (AUTOS if autos else HUIZEN)[naam]
    s = requests.Session()
    s.headers.update(UA)
    urls = {ext_id(u): u for u in lijst(s)}
    nu = time.time()
    with LOCK, db.conn() as c:
        oud = {}
        for r in c.execute(f"SELECT ext_id, details FROM {tabel} WHERE source=?", (naam,)):
            d = json.loads(r["details"] or "{}")
            oud[r["ext_id"]] = d.get("opgehaald", 0) if d.get("v", 1) >= VERSIE.get(naam, 1) else 0
        if not urls or len(urls) < len(oud) / 2:
            bewaking.meting(naam, len(urls), fout=f"lijst onverwacht klein ({len(urls)})")
            return f"{naam}: lijst onverwacht klein ({len(urls)} tegen {len(oud)} bekend), niets gewijzigd"
        weg = [e for e in oud if e not in urls] if bewaking.meting(naam, len(urls)) else []
        c.executemany(f"DELETE FROM {tabel} WHERE source=? AND ext_id=?", [(naam, e) for e in weg])
        c.executemany(f"UPDATE {tabel} SET last_seen=? WHERE source=? AND ext_id=?", [(nu, naam, e) for e in oud if e in urls])
    overslaan = bewaking.leeg_bekend(naam)
    nieuw = [e for e in urls if e not in oud and e not in overslaan]
    stale = sorted((e for e in oud if e in urls and nu - oud[e] > OPNIEUW), key=oud.get)
    pauze, hoogstens = RUSTIG.get(naam, (DELAY, MAX))
    todo = (nieuw + stale)[:min(hoogstens, MAX)]
    print(f"[{naam}] {len(urls)} in lijst, {len(nieuw)} nieuw, {len(weg)} verdwenen, {len(todo)} ophalen", flush=True)

    batch, goed, leeg, fout = [], 0, 0, 0
    zonder = []                      # gelezen, maar geen advertentie meer (verkocht/verhuurd)
    op_rij = 0

    def schrijf():
        if batch:
            with LOCK:
                (cars.upsert if autos else db.upsert)(batch)
            batch.clear()

    try:
        for n, e in enumerate(todo, 1):
            time.sleep(pauze)
            try:
                r = get(s, urls[e])
                op_rij = 0
                rij = lees(Pagina(urls[e], r.content.decode("utf8", "replace"))) if r.status_code == 200 else None
            except Geblokkeerd:
                raise
            except Exception as ex:          # één kapotte pagina stopt de bron niet
                fout += 1
                if fout <= 3:
                    print(f"[{naam}] {urls[e]}: {ex!r}", flush=True)
                if isinstance(ex, (requests.ConnectionError, requests.Timeout)):
                    op_rij += 1
                    if op_rij >= OP_RIJ and goed:        # de site wil even niet meer; morgen verder
                        print(f"[{naam}] gestopt na {n} van {len(todo)}: de site verbreekt de verbinding", flush=True)
                        break
                if fout > 50 and goed < fout:
                    raise RuntimeError("te veel fouten")
                continue
            if rij:
                rij.update(source=naam, ext_id=e)
                rij["details"] = {**rij.get("details", {}), "opgehaald": int(time.time()), "v": VERSIE.get(naam, 1)}
                batch.append(rij)
                goed += 1
            else:
                leeg += 1
                if r.status_code in (200, 404, 410):
                    zonder.append(e)
            if len(batch) >= 50:
                schrijf()
            if n % 200 == 0:
                print(f"[{naam}] {n}/{len(todo)}", flush=True)
    finally:
        schrijf()
    if len(todo) >= 20 and not goed:
        bewaking.meting(naam, len(urls), fout="geen enkele advertentie kon gelezen worden")
    if goed:                         # leest de hele bron niets, dan is de opbouw van de site veranderd: niets onthouden
        bewaking.leeg_onthoud(naam, zonder)
    return f"{naam}: {goed} opgehaald, {leeg} overgeslagen, {fout} fouten, {len(weg)} verwijderd, {len(urls)} in aanbod"


def run(namen):
    db.init()
    cars.init()

    def veilig(n):
        try:
            return draai(n)
        except Exception as e:
            traceback.print_exc()
            bewaking.meting(n, 0, fout=e)
            return f"{n}: FOUT {e}"

    with cf.ThreadPoolExecutor(6) as ex:          # elke bron is een andere website, dus parallel mag
        for uit in ex.map(veilig, namen):
            print(uit, flush=True)
    with LOCK:
        db.fix_up()
        cars.markeer_dubbel()
        markt.autos()
        markt.huizen()


if __name__ == "__main__":
    onbekend = [n for n in sys.argv[1:] if n not in HUIZEN and n not in AUTOS]
    if onbekend:
        sys.exit(f"Onbekende bron: {', '.join(onbekend)}. Keuze: {', '.join([*HUIZEN, *AUTOS])}")
    run(sys.argv[1:] or [*HUIZEN, *AUTOS])
