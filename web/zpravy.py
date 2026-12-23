"""Zprávy pro stránku „Co se děje“ (#244): příprava `data/zpravy.json` pro web.

Nic se tu nevymýšlí ani nepočítá z cizích údajů: zprávy se jen slučují a počítají se zprávy za 30 dní.
Pravidla (zadání docs/navrhy/2026-11-23/README.md, doplnění Ondřeje 23. 11. 2026 v #244):
1. výběr dodavatele (E-ZAK) a smlouva (registr smluv) o téže zakázce = jeden řádek se dvěma zdroji;
   „téže“ = stejný den, stejný dodavatel a stejný projekt, nebo stejná částka,
2. seskupení zpráv k jedné akci (pole `skupina`) se po sloučení přepočítá,
3. KPI = počet zpráv za posledních 30 dní podle okruhu, počítáno k datu dat (ne k datu návštěvy).
"""
from __future__ import annotations

import re
from datetime import date, timedelta

DNI_KPI = 30
RE_DODAVATEL = re.compile(r"dodavatelem\s+(.+?)\.?\s*$")
POLE_WEB = ("id", "druh", "datum", "okruh", "titulek", "shrnuti", "castka", "castky", "projekt_id", "zdroje",
            "jistota", "shrnuti_ai", "komentar", "jmeno_podnikatele", "plati_od", "stitek", "skupina", "druhy")


def dodavatel(zprava: dict) -> str | None:
    """Dodavatel ze šablonového shrnutí smlouvy nebo výběru dodavatele (jinak None)."""
    m = RE_DODAVATEL.search(zprava.get("shrnuti") or "")
    return m.group(1).strip().lower() if m else None


def _hodnota(zprava: dict):
    return (zprava.get("castka") or {}).get("hodnota")


def _zdroj_zkratka(zprava: dict) -> str:
    """Krátký název zdroje z prvního odkazu: „Zadávací profil (E-ZAK): …“ → „Zadávací profil (E-ZAK)“."""
    nazev = (zprava.get("zdroje") or [{}])[0].get("nazev") or ""
    return nazev.split(":")[0].strip() or "zdroj"


def _castky_sloucene(vyber: dict, smlouva: dict) -> tuple[dict | None, list[dict] | None]:
    """Jedna částka, když se zdroje shodují; jinak obě s uvedením zdroje (nesčítají se)."""
    a, b = vyber.get("castka"), smlouva.get("castka")
    if not a or not b:
        return a or b, None
    if (a.get("hodnota"), a.get("s_dph"), a.get("druh")) == (b.get("hodnota"), b.get("s_dph"), b.get("druh")):
        return a, None
    return None, [{**a, "zdroj": _zdroj_zkratka(vyber)}, {**b, "zdroj": _zdroj_zkratka(smlouva)}]


def _stejna_zakazka(vyber: dict, smlouva: dict) -> bool:
    if vyber["datum"] != smlouva["datum"] or not dodavatel(vyber) or dodavatel(vyber) != dodavatel(smlouva):
        return False
    if vyber.get("projekt_id") and vyber.get("projekt_id") == smlouva.get("projekt_id"):
        return True
    h = _hodnota(vyber)
    return h is not None and h == _hodnota(smlouva)


def slouc_vyber_a_smlouvu(zpravy: list[dict]) -> list[dict]:
    """Spojí výběr dodavatele a smlouvu o téže zakázce; výsledek nese `druhy` a oba zdroje."""
    smlouvy = [z for z in zpravy if z["druh"] == "smlouva"]
    pouzite: set[str] = set()
    vysledek = []
    for z in zpravy:
        if z["druh"] == "vyberove_rizeni" and dodavatel(z):
            s = next((x for x in smlouvy if x["id"] not in pouzite and _stejna_zakazka(z, x)), None)
            if s:
                pouzite.add(s["id"])
                castka, castky = _castky_sloucene(z, s)
                slite = {**z, "druhy": ["vyberove_rizeni", "smlouva"], "castka": castka, "castky": castky,
                         "zdroje": z["zdroje"] + [x for x in s["zdroje"] if x not in z["zdroje"]],
                         # spojení výběru a smlouvy je naše propojení (datum, dodavatel, částka), i když oba doklady jsou doložené (#257)
                         "jistota": "naše propojení"}
                if castky is None:
                    slite.pop("castky", None)
                if s.get("skupina") and not z.get("skupina"):
                    slite["skupina"] = s["skupina"]
                vysledek.append(slite)
                continue
        vysledek.append(z)
    return [z for z in vysledek if z["id"] not in pouzite]


def prepocitej_skupiny(zpravy: list[dict]) -> list[dict]:
    """Po sloučení přepočítá počet zpráv ve skupině; skupina s jedinou zprávou se zruší."""
    pocty: dict[str, int] = {}
    for z in zpravy:
        if z.get("skupina"):
            pocty[z["skupina"]["id"]] = pocty.get(z["skupina"]["id"], 0) + 1
    vysledek = []
    for z in zpravy:
        s = z.get("skupina")
        if s:
            z = {k: v for k, v in z.items() if k != "skupina"}
            if pocty[s["id"]] > 1:
                z["skupina"] = {**s, "pocet": pocty[s["id"]]}
        vysledek.append(z)
    return vysledek


def kpi_30_dni(zpravy: list[dict], okruhy: list[str], dnes: date) -> dict:
    """Počet zpráv za posledních 30 dní (včetně dne `dnes`) celkem a podle okruhu."""
    od = (dnes - timedelta(days=DNI_KPI - 1)).isoformat()
    do = dnes.isoformat()
    vybrane = [z for z in zpravy if od <= z["datum"] <= do]
    return {"dni": DNI_KPI, "od": od, "do": do, "celkem": len(vybrane),
            "okruhy": {o: sum(1 for z in vybrane if z["okruh"] == o) for o in okruhy}}


def zpravy_pro_web(zpravy: list[dict], okruhy: list[str], dnes: date) -> dict:
    """Zprávy seřazené od nejnovějších (sloučené, seskupené) a KPI pro stránku."""
    sloucene = prepocitej_skupiny(slouc_vyber_a_smlouvu(zpravy))
    sloucene.sort(key=lambda z: (z["datum"], z["id"]), reverse=True)
    return {"zpravy": [{k: z[k] for k in POLE_WEB if k in z} for z in sloucene],
            "kpi": kpi_30_dni(sloucene, okruhy, dnes)}


# ---------- jeden seznam „Rozhodnutí“ (#433, návrh docs/NAVRH-ZJEDNODUSENI.md) ----------
# Každé usnesení je v seznamu právě jednou. Věta „co to mění pro lidi“ (data/zmeny.json) je uvnitř
# položky usnesení; zprávy druhu `zmena` a `usneseni` se samostatně nevypisují. Rozpočtové opatření
# schválené usnesením je táž položka (druh `rozpoctove_opatreni`, částka z pipeline). Smlouvy,
# výběrová řízení a dodatky zůstávají jako samostatné položky (jiný dokument než usnesení).
DRUHY_Z_USNESENI = ("usneseni", "zmena", "rozpoctove_opatreni")


def _poradi_usneseni(u: dict) -> int:
    m = re.search(r"-u(\d+)$", u.get("id") or "")
    return int(m.group(1)) if m else 0


def rozhodnuti_pro_web(usneseni_web: list[dict], zpravy_web: list[dict], zmeny: list[dict]) -> list[dict]:
    """Položky seznamu Rozhodnutí od nejnovější: usnesení (`typ` "u") a ostatní zprávy (`typ` "z").

    `usneseni_web` je výstup `web.build.usneseni_pro_web`, `zpravy_web` seznam `zpravy` ze `zpravy_pro_web`.
    Nic se nepočítá, jen se párují existující údaje přes `usneseni_id` a id zprávy `zprava-<usneseni_id>`."""
    from pipeline.proceduralni import PROCEDURALNI   # stejný výběr procedurálních usnesení jako pipeline

    pro_lidi = {z["usneseni_id"]: z for z in zmeny if z.get("usneseni_id")}
    usn_zmeny = {z["id"]: z["usneseni_id"] for z in zmeny if z.get("usneseni_id")}
    zprava_usn = {}                              # usneseni_id → zpráva odvozená z usnesení (projekt, částka RO)
    for z in zpravy_web:
        if z["druh"] in DRUHY_Z_USNESENI and z["id"].startswith("zprava-"):
            klic = z["id"][len("zprava-"):]
            zprava_usn.setdefault(usn_zmeny.get(klic, klic), z)
    polozky = []
    for u in sorted(usneseni_web, key=lambda u: (u.get("datum") or "", u.get("organ") or "", _poradi_usneseni(u)),
                    reverse=True):
        zp = zprava_usn.get(u["id"]) or {}
        zm = pro_lidi.get(u["id"])
        ro = zp.get("druh") == "rozpoctove_opatreni"
        polozky.append({
            "typ": "u", "druh": "rozpoctove_opatreni" if ro else "usneseni",
            "id": u["id"], "datum": u.get("datum"), "organ": u.get("organ"), "cislo": u.get("cislo"),
            "jednani_cislo": u.get("jednani_cislo"), "titulek": u.get("tema") or u.get("cislo"),
            "titulek_ai": bool(u.get("tema_ai")),
            # rozpočtové opatření: shrnutí po položkách skládá kód pipeline (bez AI), jinak věta pro občany
            "shrnuti": zp.get("shrnuti") if ro else u.get("shrnuti"),
            "shrnuti_ai": bool(zp.get("shrnuti_ai")) if ro else bool(u.get("shrnuti_ai")),
            "castka": zp.get("castka") if ro else None,
            "okruh": u.get("okruh") or zp.get("okruh"), "okruhy": u.get("okruhy") or [],
            "kategorie": u.get("kategorie") or ["ostatni"], "vysledek": u.get("vysledek"),
            "url": u.get("url"), "strana": u.get("strana"), "zapis": u.get("zapis"),
            "projekt_id": zp.get("projekt_id"), "jistota": zp.get("jistota") or "doloženo",
            "proc": bool(PROCEDURALNI.search(u.get("tema") or "")),
            "pro_lidi": {"text": zm["text"], "plati_od": zm.get("plati_od"), "ai": bool(zm.get("pro_obcany_ai")),
                         "misto_id": zm.get("misto_id"), "url": zm.get("url")} if zm else None,
        })
    ostatni = [{"typ": "z", **z} for z in zpravy_web if z["druh"] not in DRUHY_Z_USNESENI]
    # stabilní řazení jen podle data: uvnitř dne usnesení podle jednání a čísla, zprávy podle id
    return sorted(polozky + ostatni, key=lambda x: x.get("datum") or "", reverse=True)
