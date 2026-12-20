"""Demo-bron: genereert realistische nepwoningen. Bronnen delen ~40% van de adressen,
zodat je de ontdubbeling ziet werken. Vervang door echte adapters."""
import random

CITIES = [("Amsterdam","Noord-Holland","10"),("Rotterdam","Zuid-Holland","30"),("Utrecht","Utrecht","35"),
 ("Den Haag","Zuid-Holland","25"),("Eindhoven","Noord-Brabant","56"),("Groningen","Groningen","97"),
 ("Tilburg","Noord-Brabant","50"),("Almere","Flevoland","13"),("Nijmegen","Gelderland","65"),
 ("Zwolle","Overijssel","80"),("Maastricht","Limburg","62"),("Leeuwarden","Friesland","89"),
 ("Middelburg","Zeeland","43"),("Assen","Drenthe","94"),("Haarlem","Noord-Holland","20")]
STREETS = ["Kerkstraat","Dorpsstraat","Molenweg","Beatrixlaan","Julianastraat","Prins Hendrikkade","Lindelaan",
 "Eikenlaan","Stationsweg","Burgemeester Reigerstraat","Vondellaan","Wilhelminastraat","Schoolstraat","Veldweg"]
TYPES = ["appartement","tussenwoning","hoekwoning","twee-onder-een-kapwoning","vrijstaande woning","penthouse","woonboerderij","bungalow"]
FEATS = ["tuin","balkon","dakterras","garage","carport","oprit","zonnepanelen","warmtepomp","vloerverwarming",
 "lift","berging","monumentaal","nieuwbouw","erfpacht","airco","open haard"]

def listing_for(addr_rng, price_rng, source):
    city, prov, pc = addr_rng.choice(CITIES)
    street = addr_rng.choice(STREETS); nr = addr_rng.randint(1, 180)
    postcode = f"{pc}{addr_rng.randint(10,99)} {''.join(addr_rng.choices('ABCDEFGHJKLMNPRSTVWXZ', k=2))}"
    ptype = addr_rng.choice(TYPES)
    offer = "huur" if addr_rng.random() < .25 else "koop"
    area = addr_rng.randint(38, 260) if ptype != "appartement" else addr_rng.randint(35, 150)
    plot = 0 if ptype in ("appartement","penthouse") else area + addr_rng.randint(30, 900)
    ppm2 = price_rng.randint(2400, 7500) if offer == "koop" else price_rng.randint(18, 38)
    price = int(area * ppm2 * (1 + (sum(map(ord, city)) % 20) / 100) // 1000 * 1000) if offer == "koop" else int(area * ppm2 // 5 * 5)
    rooms = max(1, area // 28 + price_rng.randint(-1, 1))
    return dict(
        source=source, ext_id=f"{street}-{nr}-{postcode}".replace(" ", "_"), url=f"https://example.invalid/{source}/{nr}",
        address=f"{street} {nr}", postcode=postcode, city=city, province=prov, offer=offer, ptype=ptype,
        price=price, living_area=area, plot_area=plot, rooms=rooms, bedrooms=max(1, rooms - 1),
        bathrooms=1 + (area > 120), year_built=addr_rng.choice([1905,1931,1955,1972,1988,1999,2008,2016,2022]),
        energy=addr_rng.choice(list("AAABBCCDEFG")), features=addr_rng.sample(FEATS, addr_rng.randint(1, 6)),
        image=None, description=f"Mooie {ptype} in {city}.")

def fetch(name, cfg):
    seed = cfg.get("seed", 1)
    out = {}
    # gedeelde woningen: zelfde adres-RNG voor alle bronnen, andere prijs-RNG per bron
    shared = random.Random(999)
    mine = random.Random(seed)
    for i in range(220):
        a = random.Random(shared.random())
        if i % 5 < 2:      # 40% gedeeld
            l = listing_for(a, random.Random(seed * 100 + i), name)
        else:              # uniek per bron
            l = listing_for(random.Random(mine.random()), mine, name)
        out[l["ext_id"]] = l
    return list(out.values())
