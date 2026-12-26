"""Projektové karty: ručně spravované `data/projekty/*.yaml` + automatické vazby → `data/projekty.json`.

Projekt (soubor YAML) určuje jen identitu akce: název, popis, ORG a názvy rozpočtových položek a vzory
(`vazby.hledat`, regulární výrazy bez ohledu na velikost písmen), podle kterých se k němu najdou
zakázky (E-ZAK), smlouvy (registr) a usnesení. Všechno ostatní dopočítá kód z `data/`:

- rozpočet: položky RO s ORG projektu („doloženo“) nebo s názvem položky z `rozpocet.nazvy` („naše propojení“),
- schválený rozpočet roku: položky `data/rozpocet.json` s názvem z `rozpocet.schvaleny` („naše propojení“,
  rozpočet ORG neuvádí),
- zakázky, smlouvy, usnesení podle vzorů v názvu / předmětu / textu („naše propojení“); usnesení, z něhož
  pochází RO projektu, je „doloženo“,
- role části (projekt, stavba, technický dozor, BOZP, vybavení, dodatek) podle názvu,
- časová osa a fáze (návrh z dokladů, ne úřední stav).

Částky se nesčítají: karta ukazuje každou s druhem a údajem o DPH tak, jak je ve zdroji.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import yaml

ROLE = [  # pořadí = priorita; dodatek je zvlášť (dodatek_cislo) a patří k roli smlouvy, kterou mění
    ("technicky_dozor", r"technick\w* dozor|\bTDS\b"),
    ("bozp", r"koordinátor\w* BOZP|koordinátor\w* bezpečnosti"),
    ("projekt", r"projektov\w* dokumentac|vypracování projekt|projekt\w* interiér|zpracování PD|zhotovení PD|"
                r"\bPD na\b|výkon AD|činnost AD|autorsk\w* dozor|\bDZS\b|DZS/DPS|stupn\w* DPS"),
    ("vybaveni", r"vybavení|dodávka|posilovn|televiz"),
    ("administrace", r"administrac\w* (?:veřejné )?zakázk|zadávacího řízení"),
]
RE_DODATEK = re.compile(r"dodat\w*\s+č\.\s*(\d+)", re.I)


NAZEV_ROLE = {"stavba": "smlouva o dílo", "technicky_dozor": "technický dozor", "bozp": "BOZP",
              "vybaveni": "vybavení", "administrace": "administrace výběrového řízení"}


def druh_projektu(text: str) -> str:
    """Stupeň projektové dokumentace z názvu smlouvy nebo zakázky."""
    t = text or ""
    studie = re.search(r"studi", t, re.I)
    provadeci = re.search(r"provedení stavby|\bDPS\b|prováděc", t)
    povoleni = re.search(r"\bDSP\b|\bDUR\b|stavební\w* povolení|společné\w* povolení|povolení stavby|"
                         r"stavební\w* řízení", t, re.I)
    if studie:
        return "architektonická studie"
    if provadeci and povoleni:
        return "projekt pro stavební řízení a prováděcí"
    if provadeci:
        return "projekt prováděcí"
    if povoleni:
        return "projekt pro stavební řízení"
    return "projektová dokumentace"


def kratky_popis(role_: str, text: str, dodatek: int | None = None) -> str:
    """Krátký popis smlouvy pro historii akce (systémový název je až v detailu)."""
    co = druh_projektu(text) if role_ == "projekt" else NAZEV_ROLE.get(role_, role_)
    return f"dodatek {dodatek} ({co})" if dodatek else co


def kratce_usneseni(u: dict) -> str:
    """Krátký popis usnesení v historii akce: co orgán schválil, bez opakování názvu akce."""
    t = " ".join((u.get("text") or "").split())
    if u.get("vysledek_hlasovani") != "prijato":
        return "návrh nepřijat"
    m = re.search(r"Dodatku č\.\s*(\d+)", t)
    if m:
        return f"schválení dodatku {m[1]}"
    if re.search(r"nejvýhodnější nabídk|výběr\w* (dodavatele|zhotovitele)|pořadí nabídek", t):
        return "výběr dodavatele"
    m = re.search(r"rozpočtového opatření č\.\s*(\d+)", t)
    if m:
        return f"rozpočtové opatření č. {m[1]}"
    return u.get("tema") or ""


def dni_mezi(od: str | None, do: str | None) -> int | None:
    from datetime import date
    try:
        return (date.fromisoformat(do[:10]) - date.fromisoformat(od[:10])).days
    except (TypeError, ValueError):
        return None


def role(text: str) -> str:
    for nazev, vzor in ROLE:
        if re.search(vzor, text or "", re.I):
            return nazev
    return "stavba"


def nacti_projekty(koren: Path) -> list[dict]:
    adresar = koren / "data" / "projekty"
    return [yaml.safe_load(p.read_text(encoding="utf-8")) for p in sorted(adresar.glob("*.yaml"))] \
        if adresar.exists() else []


def _odpovida(text: str, projekt: dict) -> bool:
    v = projekt.get("vazby") or {}
    if not text:
        return False
    text = " ".join(text.split())
    if any(re.search(x, text, re.I) for x in v.get("vyloucit") or []):
        return False
    return any(re.search(x, text, re.I) for x in v.get("hledat") or [])


def _smluvni(castky: list[dict], druh: str = "smluvni") -> list[dict]:
    return [{"hodnota": c["hodnota"], "s_dph": c.get("s_dph"), "druh": c.get("druh", "smluvni"),
             "mena": c.get("mena", "CZK"), "jednotka": c.get("jednotka", "Kč")}
            for c in castky if c.get("druh", "smluvni") == druh]


def sestav_projekt(p: dict, data: dict) -> dict:
    datum_jednani = {j["id"]: j["datum"] for j in data["jednani"]}
    usneseni = {u["id"]: u for u in data["usneseni"]}
    url_dokumentu = {j["dokument"]["dokument_id"]: j["dokument"]["url"] for j in data["jednani"] if j.get("dokument")}

    def odkaz_zapisu(citace: dict | None) -> str | None:
        """Odkaz na zápis (PDF) se stranou, kde je usnesení – „#page=N“ otevře prohlížeč na té straně."""
        url = url_dokumentu.get((citace or {}).get("dokument_id"))
        strany = (citace or {}).get("strany") or []
        return f"{url}#page={strany[0]}" if url and strany else url
    orgy = set((p.get("rozpocet") or {}).get("org") or [])
    nazvy = set((p.get("rozpocet") or {}).get("nazvy") or [])
    udalosti = []

    # rozpočet: položky RO (jen přijatá usnesení)
    polozky: dict[tuple, dict] = {}
    usneseni_ro: dict[str, str] = {}
    for r in data["rozpoctova_opatreni"]:
        if r["vysledek_hlasovani"] != "prijato" or r["strana"] != "vydaje":
            continue
        if r["org"] in orgy:
            jistota = "dolozeno"
        elif r["nazev"] in nazvy:
            jistota = "nase_propojeni"
        else:
            continue
        if usneseni_ro.get(r["usneseni_id"]) != "dolozeno":
            usneseni_ro[r["usneseni_id"]] = jistota
        klic = (r["org"], r["nazev"])
        pol = polozky.setdefault(klic, {"org": r["org"], "nazev": r["nazev"], "polozka": r["polozka"],
                                        "kapitalova": r["polozka"].startswith("6"), "jistota": jistota,
                                        "zmeny": []})
        datum = datum_jednani.get(r["jednani_id"])
        pol["zmeny"].append({"datum": datum, "cislo_ro": r["cislo_ro"], "organ": r["organ"], "zmena": r["zmena"],
                             "rozpocet": r["rozpocet"], "usneseni_id": r["usneseni_id"], "ro_id": r["id"]})
        udalosti.append({"datum": datum, "typ": "rozpocet", "text": f"Rozpočtové opatření č. {r['cislo_ro']}",
                         "kategorie": "rozpočet",
                         "kratce": ("navýšení" if r["zmena"] > 0 else "snížení") + f" (opatření č. {r['cislo_ro']})",
                         "zmena": r["zmena"], "polozka": r["nazev"], "zdroj_id": r["id"], "jistota": jistota,
                         "usneseni_cislo": r.get("usneseni_cislo"), "url": odkaz_zapisu(r.get("citace"))})
    for pol in polozky.values():
        pol["zmeny"].sort(key=lambda z: (z["datum"] or "", z["cislo_ro"]))
        posledni = next((z["rozpocet"] for z in reversed(pol["zmeny"]) if z["rozpocet"]), None)
        pol["schvaleny"] = posledni["schvaleny"] if posledni else None
        pol["po_poslednim_ro"] = posledni["po_ro"] if posledni else None

    # zakázky (E-ZAK)
    zakazky = []
    for z in data["zakazky"]:
        if not _odpovida(z["nazev"], p):
            continue
        r_ = role(z["nazev"])
        casti = []
        for c in z["casti"]:
            vitezove = [{"nazev": v["nazev"], "jmeno_podnikatele": v.get("jmeno_podnikatele"),
                         "ico": None if v.get("fyzicka_osoba") else v.get("ico"), "smluvni": _smluvni(v["castky"]),
                         "nabidkova": _smluvni(v["castky"], "nabidkova"),
                         "zaplaceno": [{"obdobi": k["obdobi"], "hodnota": k["hodnota"], "s_dph": k.get("s_dph")}
                                       for k in v["castky"] if k.get("druh") == "zaplaceno"]}
                        for v in c["vitezove"]]
            casti.append({"nazev": c["nazev"], "stav": c["stav"], "pocet_nabidek": c["pocet_nabidek"],
                          "datum_uverejneni": c["datum_uverejneni"],
                          "datum_uzavreni_smlouvy": c["datum_uzavreni_smlouvy"], "vitezove": vitezove,
                          "datum_zruseni": c.get("datum_zruseni"),
                          "registr_smluv": c.get("registr_smluv", [])})
            if c["datum_uverejneni"] or c.get("lhuta_nabidek"):
                # Délka výběrového řízení (#136): od zveřejnění do podpisu smlouvy. Malé zakázky E-ZAK často
                # zveřejní až po skončení soutěže (uveřejnění po lhůtě pro nabídky) – začátek pak neznáme
                # a uvádí se jen doba od konce lhůty pro nabídky do smlouvy.
                lhuta_konec, smlouva_ = c.get("lhuta_nabidek"), c.get("datum_uzavreni_smlouvy")
                zacatek = c["datum_uverejneni"]
                if zacatek and lhuta_konec and dni_mezi(zacatek, lhuta_konec) < 0:
                    zacatek = None
                lhuta = dni_mezi(zacatek, lhuta_konec) if zacatek else None
                rizeni = dni_mezi(zacatek, smlouva_) if zacatek else None
                po_nabidkach = dni_mezi(lhuta_konec, smlouva_)
                datum_soutez = zacatek or lhuta_konec
                predmet = "stavba" if r_ == "stavba" else kratky_popis(r_, z["nazev"])
                n = c.get("pocet_nabidek")
                nabidky = (f"{n} nabídka" if n == 1 else f"{n} nabídky" if 2 <= n <= 4 else f"{n} nabídek") if n else None
                zruseno = c.get("stav") == "zrušen"
                if zruseno:
                    # zrušené řízení smlouvu mít nemůže (#146): datum zrušení z E-ZAK místo „smlouva zatím není“
                    dz = c.get("datum_zruseni")
                    trvani = dni_mezi(zacatek, dz) if zacatek and dz else None
                    doba = ("řízení zrušeno" + (f" {'. '.join(x.lstrip('0') for x in reversed(dz[:10].split('-')))}" if dz else "")
                            + (f" po {trvani} dnech" if trvani is not None else ""))
                elif rizeni is not None:
                    doba = f"od vyhlášení do smlouvy {rizeni} dní" + (f" (lhůta pro nabídky {lhuta} dní)" if lhuta else "")
                elif lhuta is not None:
                    doba = f"lhůta pro nabídky {lhuta} dní, smlouva zatím není"
                elif po_nabidkach is not None:
                    doba = f"smlouva {po_nabidkach} dní po podání nabídek (vyhlášení zveřejněno až dodatečně)"
                else:
                    doba = None
                udalosti.append({"datum": datum_soutez, "typ": "soutez", "text": f"Soutěž: {z['nazev']}",
                                 "kategorie": "výběrové řízení",
                                 "kratce": ", ".join(x for x in [predmet, doba, nabidky] if x),
                                 "lhuta_dni": lhuta, "rizeni_dni": rizeni, "po_nabidkach_dni": po_nabidkach,
                                 "zruseno": zruseno, "datum_zruseni": c.get("datum_zruseni"),
                                 "pocet_nabidek": n, "url": z["url"],
                                 "role": r_, "zdroj_id": z["id"], "jistota": "nase_propojeni"})
        zakazky.append({"id": z["id"], "nazev": z["nazev"], "role": r_, "stav": z["stav"],
                        "url": z["url"], "casti": casti, "jistota": "nase_propojeni"})

    # smlouvy (registr)
    smlouvy = []
    shodne = [s for s in data["smlouvy"] if _odpovida(s["predmet"], p)]
    # původní smlouvu dotahujeme jen k dodatkům (navázaná dílčí smlouva rámcové smlouvy rámcovou nepřitáhne)
    navazane = {s["navazuje_na"] for s in shodne if s.get("navazuje_na") and RE_DODATEK.search(s["predmet"] or "")}
    shodne_id = {s["id"] for s in shodne}
    # původní smlouvy, na které dodatky odkazují v registru (`navazanyZaznam`) = doložená vazba
    vyloucit = (p.get("vazby") or {}).get("vyloucit") or []
    puvodni = [s for s in data["smlouvy"] if s["id_smlouvy"] in navazane and s["id"] not in shodne_id
               and not any(re.search(x, " ".join((s["predmet"] or "").split()), re.I) for x in vyloucit)]
    vybrane_id = shodne_id | {s["id"] for s in puvodni}
    vybrane_smlouvy = {s["id_smlouvy"] for s in shodne + puvodni if s.get("id_smlouvy")}
    # další dodatky odkazující na vybrané původní smlouvy (i s obecným předmětem) – jinak by řada dodatků byla neúplná
    dalsi = [s for s in data["smlouvy"] if s["id"] not in vybrane_id and s.get("navazuje_na") in vybrane_smlouvy]
    for s, jistota in ([(x, "nase_propojeni") for x in shodne] + [(x, "dolozeno") for x in puvodni]
                       + [(x, "dolozeno") for x in dalsi]):
        r_ = role(s["predmet"])
        m = RE_DODATEK.search(s["predmet"] or "")
        smlouvy.append({"id": s["id"], "id_smlouvy": s["id_smlouvy"], "navazuje_na": s.get("navazuje_na"),
                        "cislo_smlouvy": s.get("cislo_smlouvy"),
                        "predmet": s["predmet"], "role": r_,
                        "dodatek_cislo": int(m[1]) if m else None, "datum_uzavreni": s["datum_uzavreni"],
                        "strany": [{"nazev": x["nazev"], "jmeno_podnikatele": x.get("jmeno_podnikatele"),
                                    "ico": None if x.get("fyzicka_osoba") else x.get("ico")} for x in s["strany"]],
                        "castky": _smluvni(s["castky"]), "cena_neuvedena": s.get("cena_neuvedena"),
                        "url": s["url"], "evidencni_cislo_zakazky": s.get("evidencni_cislo_zakazky"),
                        "jistota": jistota})
        udalosti.append({"datum": s["datum_uzavreni"], "typ": "dodatek" if m else "smlouva",
                         "kategorie": "smlouva", "kratce": kratky_popis(r_, s["predmet"], int(m[1]) if m else None),
                         "text": s["predmet"], "role": r_, "zdroj_id": s["id"], "jistota": jistota, "url": s["url"]})

    # usnesení
    vazane = []
    for u in data["usneseni"]:
        if u["id"] in usneseni_ro:
            jistota = usneseni_ro[u["id"]]
        elif _odpovida(u["text"], p):
            jistota = "nase_propojeni"
        else:
            continue
        vazane.append({"id": u["id"], "cislo": u["cislo"], "datum": datum_jednani.get(u["jednani_id"]),
                       "tema": u["tema"], "tema_ai": u.get("tema_ai"), "shrnuti": u["shrnuti"],
                       "shrnuti_ai": u.get("shrnuti_ai"), "citace": u.get("citace"), "overeni": u.get("overeni"),
                       "vysledek_hlasovani": u["vysledek_hlasovani"], "jistota": jistota})
        if u["id"] not in usneseni_ro:
            udalosti.append({"datum": datum_jednani.get(u["jednani_id"]), "typ": "usneseni", "text": u["tema"],
                             "kategorie": "rada" if u["id"].startswith("rm-") else "zastupitelstvo",
                             "kratce": kratce_usneseni(u),
                             "text_ai": u.get("tema_ai"), "overeni": u.get("overeni"),
                             "usneseni_cislo": u["cislo"], "url": odkaz_zapisu(u.get("citace")),
                             "zdroj_id": u["id"], "jistota": jistota})

    schvaleny_nazvy = set((p.get("rozpocet") or {}).get("schvaleny") or [])
    schvaleny = [{"id": r["id"], "rok": r["rok"], "nazev": r["nazev"], "trida": r["trida"], "castka": r["castka"],
                  "po_zmenach": r.get("po_zmenach"), "zmeny_ro": r.get("zmeny_ro", []), "nova": False,
                  "jistota": "nase_propojeni"}
                 for r in data.get("rozpocet", []) if r["nazev"] in schvaleny_nazvy]
    # položky přidané rozpočtovým opatřením během roku (ve schváleném rozpočtu nejsou), např. dotace KIF
    # u přístavby tělocvičen – podle názvu z přehledu RO (#138)
    from pipeline.rozpocet_zmeny import _klic, klic_polozky, normalizuj_nazev, posledni_stav
    v_rozpoctu = {(r["rok"],) + klic_polozky(r["orj"], r["oddil"], "KV" if r["trida"] == "kapitalove" else "BV", r["nazev"])
                  for r in data.get("rozpocet", [])}
    hledane = {normalizuj_nazev(n) for n in schvaleny_nazvy}
    for k, r in posledni_stav(data.get("rozpocet_zmeny", [])).items():
        if k not in v_rozpoctu and k[-1] in hledane:
            schvaleny.append({"id": r["id"], "rok": r["rok"], "nazev": r["ucel"],
                              "trida": "kapitalove" if r["druh_zkratka"] == "KV" else "bezne",
                              "castka": {"hodnota": 0.0, "mena": "CZK", "jednotka": "Kč", "s_dph": None, "druh": "rozpocet"},
                              "po_zmenach": {"hodnota": float(r["po_zmene"]), "mena": "CZK", "jednotka": "Kč", "s_dph": None,
                                             "druh": "rozpocet_upraveny", "po_ro": r["cislo_ro"], "zdroj_id": r["id"]},
                              "zmeny_ro": [x["cislo_ro"] for x in data.get("rozpocet_zmeny", []) if _klic(x) == k],
                              "nova": True, "jistota": "nase_propojeni"})

    # Dokončení stavby (#136): kolaudace / předání není v žádném strojově čteném zdroji, proto ho zapisuje
    # člověk do YAML s dokladem ({datum, popis, url}). Doplacení = E-ZAK „ukončeno plnění“ u zakázky na stavbu
    # (zadavatel tím uzavírá smlouvu a zveřejňuje skutečně uhrazenou cenu) – jiná událost než dokončení.
    dokonceni = dict(p["dokonceni"]) if p.get("dokonceni") else None
    if dokonceni:
        dokonceni["datum"] = str(dokonceni["datum"])     # YAML bez uvozovek dá datetime.date
        udalosti.append({"datum": str(dokonceni["datum"]), "typ": "dokonceni", "kategorie": "dokončení",
                         "kratce": dokonceni.get("popis") or "stavba dokončena", "text": dokonceni.get("popis") or "",
                         "url": dokonceni.get("url"), "zdroj_id": None, "jistota": "dolozeno"})
    stavby_ = [z for z in zakazky if z["role"] == "stavba"]
    doplaceno = bool(stavby_) and all(c["stav"] == "ukončeno plnění" for z in stavby_ for c in z["casti"])

    casti = casti_akce(zakazky, smlouvy, dodatky_jen_termin(data["usneseni"]), udalosti)
    udalosti.sort(key=lambda e: (e["datum"] or "", e["typ"]))
    rozpocet = sorted(polozky.values(), key=lambda x: (not x["kapitalova"], x["nazev"]))
    faze_ = "dokonceno" if dokonceni else faze(zakazky, smlouvy)
    return {
        "id": p["id"], "nazev": p["nazev"], "popis": p.get("popis"), "oblast": p.get("oblast"),
        "druh": p.get("druh"), "vlastnik_subjekt_id": p.get("vlastnik_subjekt_id"),
        "poznamka": p.get("poznamka"),
        "automaticka": bool(p.get("automaticka")),
        "faze": faze_,
        "stavba_zaplacena": faze_ == "probiha" and stavba_zaplacena(casti),
        "faze_jistota": "dolozeno" if dokonceni else "nase_propojeni",
        "dokonceni": dokonceni,
        "doplaceno": doplaceno,
        "rozpocet": rozpocet,
        "schvaleny_rozpocet": schvaleny,
        "casti": casti,
        "souhrn": souhrn(rozpocet, casti) | {"schvaleny": souhrn_schvaleny(schvaleny)},
        "zakazky": sorted(zakazky, key=lambda z: z["id"]),
        "smlouvy": sorted(smlouvy, key=lambda s: (s["datum_uzavreni"] or "", s["id"])),
        "usneseni": sorted(vazane, key=lambda u: (u["datum"] or "", u["id"])),
        # nejvyšší známé číslo dodatku podle role (starší dodatky nemusí být v datech)
        "posledni_dodatek": {r_: max(s["dodatek_cislo"] for s in smlouvy if s["role"] == r_ and s["dodatek_cislo"])
                             for r_ in sorted({s["role"] for s in smlouvy if s["dodatek_cislo"]})},
        "udalosti": udalosti,
        "posledni_udalost": udalosti[-1] if udalosti else None,
    }


def _halere(v: float) -> int:
    return round(v * 100)


def souhrn(rozpocet: list[dict], casti: list[dict]) -> dict:
    """Kolik stojí celá akce – dva součty, každý jen v rámci jednoho druhu částky (nikdy mezi sebou):

    - `rozpocet`: stav všech položek akce po posledním RO, investiční i neinvestiční (druh rozpocet_upraveny),
    - `smluvni_bez_dph`: `celkem` = původní smluvní ceny všech částí (`casti_akce`) bez DPH v Kč;
      `po_dodatcich` = součet cen po dodatcích, jen když ji známe u všech částí (jinak null, chybějící v `neuplne`).
    """
    inv = [p for p in rozpocet if p["kapitalova"] and p["po_poslednim_ro"] is not None]
    neinv = [p for p in rozpocet if not p["kapitalova"] and p["po_poslednim_ro"] is not None]
    r = {"investicni": sum(_halere(p["po_poslednim_ro"]) for p in inv),
         "neinvesticni": sum(_halere(p["po_poslednim_ro"]) for p in neinv)}
    if inv + neinv:
        rozpocet_souhrn = {"celkem": (r["investicni"] + r["neinvesticni"]) / 100, "investicni": r["investicni"] / 100,
                           "neinvesticni": r["neinvesticni"] / 100, "druh": "rozpocet_upraveny", "s_dph": None,
                           "polozek": len(inv) + len(neinv),
                           "jistota": "dolozeno" if all(p["jistota"] == "dolozeno" for p in inv + neinv)
                           else "nase_propojeni"}
    else:
        rozpocet_souhrn = {"celkem": None, "investicni": None, "neinvesticni": None, "druh": "rozpocet_upraveny",
                           "s_dph": None, "polozek": 0, "jistota": "nevime"}

    znamo = [c for c in casti if c["puvodni"] and c["puvodni"]["bez_dph"] is not None]
    po = [c for c in casti if c["cena_po_dodatcich"] is not None]
    smluvni = {"celkem": sum(_halere(c["puvodni"]["bez_dph"]) for c in znamo) / 100 if znamo else None,
               "druh": "smluvni", "s_dph": False, "mena": "CZK",
               "po_dodatcich": sum(_halere(c["cena_po_dodatcich"]) for c in po) / 100 if po else None,
               "neuplne": [c["role"] for c in casti if c["cena_po_dodatcich"] is None or c["neuplne_cena_po_dodatcich"]],
               "jistota": "nase_propojeni"}
    # totéž s DPH – rozpočet města počítá s cenou včetně DPH, proto karta ukazuje přednostně tento základ
    znamo_s = [c for c in casti if c["puvodni"] and c["puvodni"].get("s_dph") is not None]
    po_s = [c for c in casti if c.get("cena_po_dodatcich_s_dph") is not None]
    smluvni_s = {"celkem": sum(_halere(c["puvodni"]["s_dph"]) for c in znamo_s) / 100 if znamo_s else None,
                 "druh": "smluvni", "s_dph": True, "mena": "CZK",
                 "po_dodatcich": sum(_halere(c["cena_po_dodatcich_s_dph"]) for c in po_s) / 100 if po_s else None,
                 "neuplne": [c["role"] for c in casti if c.get("cena_po_dodatcich_s_dph") is None
                             or c.get("neuplne_cena_po_dodatcich_s_dph")],
                 "jistota": "nase_propojeni"}
    sk = skladba(casti)
    zname_sk = [x for x in sk if x["castka"] is not None]
    celkem = {"castka": sum(_halere(x["castka"]) for x in zname_sk) / 100 if zname_sk else None,
              "neuplne": [r for x in sk for r in x["nezname"]], "druh": "smluvni", "s_dph": True,
              "jistota": "nase_propojeni"}
    return {"rozpocet": rozpocet_souhrn, "smluvni_bez_dph": smluvni, "smluvni_s_dph": smluvni_s,
            "skladba_s_dph": sk, "celkova_cena_s_dph": celkem}


SKUPINY = [("stavba", "Stavba", ("stavba",)),
           ("priprava", "Projekt a výběrové řízení", ("projekt", "administrace")),
           ("dozor", "Technický dozor a BOZP", ("technicky_dozor", "bozp")),
           ("vybaveni", "Vybavení", ("vybaveni",))]


def skladba(casti: list[dict]) -> list[dict]:
    """Cena akce po skupinách (#136), s DPH po dodatcích (druh smluvni), součet známých hodnot; `nezname` =
    role, jejichž cena chybí nebo je neúplná. `castka` je null, jen když ve skupině není známá žádná cena."""
    vysledek = []
    for klic, nazev, role_ in SKUPINY:
        cc = [c for c in casti if c["role"] in role_]
        if not cc:
            continue
        nezname = [c["role"] for c in cc if c.get("cena_po_dodatcich_s_dph") is None
                   or c.get("neuplne_cena_po_dodatcich_s_dph")]
        zname = [c for c in cc if c.get("cena_po_dodatcich_s_dph") is not None]
        vysledek.append({"skupina": klic, "nazev": nazev, "casti": len(cc),
                         "castka": sum(_halere(c["cena_po_dodatcich_s_dph"]) for c in zname) / 100 if zname else None,
                         "nezname": nezname, "druh": "smluvni", "s_dph": True})
    return vysledek


def souhrn_schvaleny(schvaleny: list[dict]) -> list[dict]:
    """Schválený rozpočet akce po letech (druh rozpocet, jeden rok = jeden součet; s upraveným se nesčítá)."""
    vysledek = []
    for rok in sorted({s["rok"] for s in schvaleny}):
        roku = [s for s in schvaleny if s["rok"] == rok]
        inv = sum(_halere(s["castka"]["hodnota"]) for s in roku if s["trida"] == "kapitalove")
        neinv = sum(_halere(s["castka"]["hodnota"]) for s in roku if s["trida"] == "bezne")
        # po změnách (přehled RO): položka bez změny zůstává na schválené částce
        po = [_halere((s.get("po_zmenach") or {}).get("hodnota", s["castka"]["hodnota"])) for s in roku]
        po_inv = sum(v for s, v in zip(roku, po) if s["trida"] == "kapitalove")
        vysledek.append({"rok": rok, "celkem": (inv + neinv) / 100, "investicni": inv / 100, "neinvesticni": neinv / 100,
                         "druh": "rozpocet", "s_dph": None, "polozek": len(roku), "jistota": "nase_propojeni",
                         "po_zmenach": {"celkem": sum(po) / 100, "investicni": po_inv / 100,
                                        "neinvesticni": (sum(po) - po_inv) / 100, "druh": "rozpocet_upraveny",
                                        "s_dph": None,
                                        "zmeneno": any(s.get("po_zmenach") for s in roku)}})
    return vysledek


def _bez_dph(castky: list[dict]) -> float | None:
    kc = [x for x in castky if x["s_dph"] is False and x.get("mena", "CZK") == "CZK"]
    return kc[0]["hodnota"] if kc else None


def _s_dph(castky: list[dict]) -> float | None:
    kc = [x for x in castky if x["s_dph"] is True and x.get("mena", "CZK") == "CZK"]
    return kc[0]["hodnota"] if kc else None


RE_DODATEK_TERMIN = re.compile(
    r"Dodatku č\.\s*(\d+) ke smlouvě o dílo č\.\s*([\d/]+).{0,400}?jehož předmětem je změna termínu dokončení díla(?![^.]*cen)")


def dodatky_jen_termin(usneseni: list[dict]) -> dict[str, str]:
    """Číslo dodatku v registru (`<číslo SOD>/<N>`) → id usnesení, podle kterého dodatek mění jen termín.

    Doklad ze zdroje: přijaté usnesení „uzavření Dodatku č. N ke smlouvě o dílo č. X …, jehož předmětem
    je změna termínu dokončení díla“ (bez zmínky o ceně). Takový dodatek cenu nemění, i když v registru
    částku nemá.
    """
    vysledek = {}
    for u in usneseni:
        if u.get("vysledek_hlasovani") != "prijato":
            continue
        for m in RE_DODATEK_TERMIN.finditer(" ".join((u.get("text") or "").split())):
            vysledek[f"{m[2]}/{m[1]}"] = u["id"]
    return vysledek


SAZBY_DPH = (1.0, 1.10, 1.12, 1.15, 1.21)
SAZBA_VYCHOZI = 1.21


def sazba_dph(polozky: list[dict]) -> float | None:
    """Sazba DPH (koeficient) z položek téže smlouvy, které mají cenu bez i s DPH: poměr s/bez zaokrouhlený
    na zákonnou sazbu. Neplátce DPH (stejná částka) = 1.0. Bez takové položky None."""
    for x in polozky:
        b, sd = (x or {}).get("bez_dph"), (x or {}).get("s_dph")
        if b and sd and not (x or {}).get("s_dph_dopocteno"):
            pomer = sd / b
            for k in SAZBY_DPH:
                if abs(pomer - k) < 0.005:
                    return k
    return None


def doplnit_dph(c: dict) -> None:
    """Kde smlouva nebo dodatek uvádí jen cenu bez DPH, dopočítá cenu s DPH (Ondřej 20. 11. 2026, #115):
    sazbou z jiné položky téže smlouvy (i neplátce = 0 %), jinak základní sazbou 21 %. Dopočtená částka má
    `s_dph_dopocteno: true` a `sazba_dph` (%); ve zdroji ji nehledat."""
    polozky = [c["puvodni"]] + c["dodatky"]
    zjistena = sazba_dph(polozky)
    k = zjistena or SAZBA_VYCHOZI
    for x in polozky:
        if x and x.get("s_dph") is None and x.get("bez_dph") is not None:
            x["s_dph"] = round(_halere(x["bez_dph"]) * k) / 100
            x["s_dph_dopocteno"] = True
            x["sazba_dph"] = round((k - 1) * 100)
            x["sazba_dph_zdroj"] = "jina_polozka_smlouvy" if zjistena else "zakladni_sazba"


def casti_akce(zakazky: list[dict], smlouvy: list[dict], jen_termin: dict[str, str] | None = None,
               udalosti: list[dict] | None = None) -> list[dict]:
    """Části akce (stavba, projekt, dozor, BOZP, vybavení…): původní smlouva + její dodatky.

    - Dodatek patří k původní smlouvě přes `navazuje_na` z registru (doloženo); bez něj tvoří vlastní skupinu.
    - Původní cena: smluvní cena vítěze z E-ZAK, jinak z registru. Zakázka E-ZAK se se skupinou smluv spojí
      přes odkaz do registru (doloženo), jinak jen když je v akci jediná zakázka i jediná skupina dané role.
    - Částka u dodatku v registru je **změna ceny** (ověřeno na dodatku č. 1 smlouvy s koordinátorem BOZP
      přístavby tělocvičen: 138 900 + 7 750 = 146 650 Kč bez DPH, 20. 11. 2026). Dodatek bez částky
      nemá známou změnu ceny – cena po dodatcích pak zůstává neznámá.
    - `cena_po_dodatcich` (bez DPH) a `cena_po_dodatcich_s_dph` = součet známých hodnot; důvody neúplnosti
      v `neuplne_cena_po_dodatcich[_s_dph]` (chybí dodatek, dodatek bez ceny, původní cena neznámá nebo z E-ZAK).
    """
    skupiny: dict[str, dict] = {}
    for sm in smlouvy:
        klic = (sm["navazuje_na"] if sm["dodatek_cislo"] and sm.get("navazuje_na") else sm["id_smlouvy"]) or sm["id"]
        g = skupiny.setdefault(klic, {"puvodni": None, "dodatky": [], "role": sm["role"]})
        if sm["dodatek_cislo"]:
            g["dodatky"].append(sm)
        else:
            g["puvodni"] = sm
            g["role"] = sm["role"]
    # Dodatek bez vazby `navazuje_na` (registr ji u některých subjektů nevyplňuje, např. Slatinné lázně):
    # připojí se k jediné původní smlouvě téže role se stejným IČO dodavatele (naše propojení, #142).
    def _ica(sm):
        return {x.get("ico") for x in (sm or {}).get("strany", []) if x.get("ico")}
    for k in [k for k, g in skupiny.items() if not g["puvodni"] and g["dodatky"]
              and not any(d.get("navazuje_na") for d in g["dodatky"])]:     # výslovná vazba v registru má přednost
        ica = set().union(*(_ica(d) for d in skupiny[k]["dodatky"]))
        cil = [k2 for k2, g2 in skupiny.items() if g2["puvodni"] and g2["role"] == skupiny[k]["role"]
               and _ica(g2["puvodni"]) & ica]
        if ica and len(cil) == 1:
            skupiny[cil[0]]["dodatky"] += skupiny[k]["dodatky"]
            skupiny[cil[0]]["vazba_ico"] = True
            del skupiny[k]

    def dodavatel(strany):
        return {"nazev": ", ".join(x["nazev"] for x in strany),
                "jmeno_podnikatele": ", ".join(x["jmeno_podnikatele"] for x in strany if x["jmeno_podnikatele"]) or None}

    casti = []
    volne = dict(skupiny)
    for z in zakazky:
        for c in z["casti"]:
            for v in c["vitezove"]:
                odkazy = set(c.get("registr_smluv") or [])
                klic = next((k for k, g in volne.items() if g["puvodni"] and g["puvodni"]["url"] in odkazy), None)
                if not klic:   # shoda podle evidenčního čísla zakázky (doloženo)
                    cislo = z["id"].removeprefix("ezak-")
                    shoda = [k for k, g in volne.items()
                             if g["puvodni"] and g["puvodni"].get("evidencni_cislo_zakazky") == cislo]
                    if len(shoda) > 1:   # vícedílná zakázka: víc skupin sdílí evidenční číslo → podle dodavatele vítěze (#98),
                        jmeno = v.get("jmeno_podnikatele") or v["nazev"]   # jinak by se díly přiřadily podle pořadí, ne podle toho, kdo je vyhrál
                        podle_dod = [k for k in shoda if any(
                            jmeno in (x["jmeno_podnikatele"] or x["nazev"]) or (v.get("ico") and x.get("ico") == v.get("ico"))
                            for x in (volne[k]["puvodni"] or (volne[k]["dodatky"] or [{}])[0]).get("strany", []))]
                        if podle_dod:
                            shoda = podle_dod
                    klic = shoda[0] if shoda else None
                jistota = "dolozeno" if klic else None
                if not klic:   # stejná role a stejný dodavatel, jinak jediná zakázka i skupina dané role
                    jmeno = v.get("jmeno_podnikatele") or v["nazev"]
                    stejne = [k for k, g in volne.items() if g["role"] == z["role"]]
                    dodavatel_ = [k for k in stejne if any(
                        jmeno in (x["jmeno_podnikatele"] or x["nazev"]) or (v.get("ico") and x.get("ico") == v.get("ico"))
                        for x in (volne[k]["puvodni"] or (volne[k]["dodatky"] or [{}])[0]).get("strany", []))]
                    if len(dodavatel_) == 1:
                        klic, jistota = dodavatel_[0], "nase_propojeni"
                    elif (len(stejne) == 1 and sum(1 for x in zakazky if x["role"] == z["role"]) == 1
                          and not any((x["jmeno_podnikatele"] or x["nazev"]) not in ("", "fyzická osoba")
                                      for x in (volne[stejne[0]]["puvodni"] or (volne[stejne[0]]["dodatky"] or [{}])[0])
                                      .get("strany", []))
                          and _ceny_blizko(volne[stejne[0]]["puvodni"], v)):
                        # jen když skupina nemá známého jiného dodavatele (např. jen anonymní strany)
                        klic, jistota = stejne[0], "nase_propojeni"
                g = volne.pop(klic) if klic else {"puvodni": None, "dodatky": []}
                # Původní cena (#136): smluvní cena v E-ZAK se po dodatcích přepisuje („Cena po dodatku č. 5“),
                # proto přednost má podepsaná smlouva z registru, pak nabídková cena vítěze z E-ZAK a teprve
                # nakonec smluvní cena z E-ZAK (jen bez dodatků, jinak by se dodatky započetly dvakrát).
                ezak = {"zdroj_id": z["id"], "url": z["url"]}
                kandidati = []
                if g["puvodni"]:
                    kandidati.append((_bez_dph(g["puvodni"]["castky"]), _s_dph(g["puvodni"]["castky"]),
                                      {"zdroj_id": g["puvodni"]["id"], "url": g["puvodni"]["url"]}, "registr"))
                kandidati.append((_bez_dph(v.get("nabidkova", [])), _s_dph(v.get("nabidkova", [])), ezak, "nabidka"))
                kandidati.append((_bez_dph(v["smluvni"]), _s_dph(v["smluvni"]), ezak, "smluvni_ezak"))
                cena = cena_s = zdroj = zdroj_s = druh_zdroje = druh_s = None
                for bez, s_, zdr, druh_ in kandidati:      # každý základ DPH z prvního zdroje, který ho má
                    if cena is None and bez is not None:
                        cena, zdroj, druh_zdroje = bez, zdr, druh_
                    if cena_s is None and s_ is not None:
                        cena_s, zdroj_s, druh_s = s_, zdr, druh_
                # původ se sleduje pro každý základ DPH zvlášť (bez DPH z nabídky, s DPH ze smluvní ceny po dodatcích…)
                po_dodatcich_ezak = [z_ for z_, d_ in (("bez_dph", druh_zdroje), ("s_dph", druh_s))
                                     if d_ == "smluvni_ezak" and g["dodatky"]]
                # E-ZAK smluvní cenu nepřepsal (bez DPH = podepsaná smlouva) → i jeho cena s DPH je původní
                if ("s_dph" in po_dodatcich_ezak and druh_zdroje == "registr" and cena is not None
                        and _bez_dph(v["smluvni"]) is not None and abs(_halere(_bez_dph(v["smluvni"])) - _halere(cena)) <= 100):
                    po_dodatcich_ezak.remove("s_dph")
                druh_zdroje = druh_zdroje or druh_s
                zdroj = zdroj or zdroj_s or ezak
                if zdroj_s == zdroj:
                    zdroj_s = None
                ezak_akt = {"bez_dph": _bez_dph(v["smluvni"]), "s_dph": _s_dph(v["smluvni"])}
                if udalosti is not None and not g["puvodni"] and c.get("datum_uzavreni_smlouvy"):
                    udalosti.append({
                        "datum": c["datum_uzavreni_smlouvy"], "typ": "smlouva", "kategorie": "smlouva",
                        "kratce": kratky_popis(z["role"], z["nazev"]), "text": c.get("nazev") or z["nazev"],
                        "role": z["role"], **ezak, "jistota": "nase_propojeni",
                        "ezak_smlouva": {"dodavatel": v["nazev"], **ezak_akt},
                    })
                nabidka = {"bez_dph": _bez_dph(v.get("nabidkova", [])), "s_dph": _s_dph(v.get("nabidkova", []))}
                casti.append({"role": z["role"], "dodavatel": {"nazev": v["nazev"],
                                                               "jmeno_podnikatele": v.get("jmeno_podnikatele")},
                              "puvodni": {"bez_dph": cena, "s_dph": cena_s, **zdroj, "zdroj_druh": druh_zdroje,
                                          # smluvní cena E-ZAK u smlouvy s dodatky může už dodatky obsahovat
                                          "muze_obsahovat_dodatky": bool(po_dodatcich_ezak),
                                          "zaklady_z_ezak_po_dodatcich": po_dodatcich_ezak,
                                          **({"zdroj_s_dph": zdroj_s} if zdroj_s else {})},
                              "vysoutezena": nabidka if any(x is not None for x in nabidka.values()) else None,
                              "ezak_smluvni": ezak_akt, "ezak_url": z["url"],
                              "ukonceno_plneni": c.get("stav") == "ukončeno plnění",
                              "ezak_zaplaceno": _zaplaceno_celkem(v),
                              "dodatky_smlouvy": g["dodatky"],
                              "vazba_dodatku": "nase_propojeni" if g.get("vazba_ico") else jistota})
    for g in volne.values():
        p_ = g["puvodni"]
        strany = (p_ or (g["dodatky"] or [{}])[0]).get("strany", [])
        casti.append({"role": g["role"], "dodavatel": dodavatel(strany),
                      "puvodni": {"bez_dph": _bez_dph(p_["castky"]), "s_dph": _s_dph(p_["castky"]),
                                  "zdroj_id": p_["id"], "url": p_["url"]}
                      if p_ else None,
                      "dodatky_smlouvy": g["dodatky"],
                      "vazba_dodatku": ("nase_propojeni" if g.get("vazba_ico") else "dolozeno") if p_ else None})
    for c in casti:
        dodatky = sorted(c.pop("dodatky_smlouvy"), key=lambda d: d["dodatek_cislo"])
        c["dodatky"] = []
        for d in dodatky:
            termin = (jen_termin or {}).get(d.get("cislo_smlouvy") or "") if not d["castky"] else None
            # dodatek bez ceny, jehož předmět v registru sám říká „(termín)“ (VO Branná, #154)
            if not d["castky"] and not termin and re.search(r"\(\s*termín\s*\)", d.get("predmet") or "", re.I):
                termin = "predmet_registru"
            c["dodatky"].append({"cislo": d["dodatek_cislo"], "bez_dph": 0.0 if termin else _bez_dph(d["castky"]),
                                 "s_dph": 0.0 if termin else _s_dph(d["castky"]),
                                 "jen_termin": termin is not None, "doklad_usneseni": termin,
                                 "bez_castky": not d["castky"], "datum": d["datum_uzavreni"], "zdroj_id": d["id"],
                                 "url": d["url"]})
        prepocet_celkovych_dodatku(c, "bez_dph")
        doplnit_dph(c)      # dopočet s DPH u změn bez DPH dřív, než se převedou celkové ceny s DPH
        prepocet_celkovych_dodatku(c, "s_dph")
        pu = c["puvodni"]
        if pu and pu.get("s_dph_dopocteno") and "bez_dph" in pu.get("zaklady_z_ezak_po_dodatcich", []):
            pu["zaklady_z_ezak_po_dodatcich"] = pu["zaklady_z_ezak_po_dodatcich"] + ["s_dph"]   # dopočet dědí původ
        cisla = {d["cislo"] for d in c["dodatky"]}
        c["chybi_dodatky"] = sorted(set(range(1, max(cisla) + 1)) - cisla) if cisla else []
        # dodatek bez částky v registru = změna ceny neznámá (kromě dodatku jen o termínu podle usnesení)
        c["obsahuje_dopocet_dph"] = any(x and x.get("s_dph_dopocteno") for x in [c["puvodni"]] + c["dodatky"])
        # Cena po dodatcích = součet ZNÁMÝCH hodnot (#140, rozhodnutí Ondřeje 21. 11. 2026: další dodatky mohou přijít
        # kdykoli, proto vždy sčítat, co je známo). Co v součtu chybí nebo může být navíc, říká `neuplne_*`.
        for klic, pole in (("cena_po_dodatcich", "bez_dph"), ("cena_po_dodatcich_s_dph", "s_dph")):
            zaklad = c["puvodni"][pole] if c["puvodni"] else None
            hodnoty = ([zaklad] if zaklad is not None else []) + [d[pole] for d in c["dodatky"] if d[pole] is not None]
            c[klic] = sum(_halere(h) for h in hodnoty) / 100 if hodnoty else None
            duvody = []
            if zaklad is None:
                duvody.append("původní cena není známa")
            elif pole in c["puvodni"].get("zaklady_z_ezak_po_dodatcich", []):
                duvody.append("původní cena z E-ZAK může už zahrnovat dodatky")
            duvody += [f"chybí dodatek č. {n}" for n in c["chybi_dodatky"]]
            duvody += [f"dodatek č. {d['cislo']} bez ceny" for d in c["dodatky"] if d[pole] is None]
            c["neuplne_" + klic] = duvody
        # kontrola: E-ZAK uvádí smluvní cenu po dodatcích – shoduje se s naším součtem?
        ea = c.get("ezak_smluvni") or {}
        porovnani = [(ea.get(z), c[k]) for z, k in (("bez_dph", "cena_po_dodatcich"), ("s_dph", "cena_po_dodatcich_s_dph"))
                     if ea.get(z) is not None and c[k] is not None and not c["neuplne_" + k]]
        zapl = c.get("ezak_zaplaceno") or {}
        porovnani_z = [(zapl.get(z), c[k]) for z, k in (("bez_dph", "cena_po_dodatcich"), ("s_dph", "cena_po_dodatcich_s_dph"))
                       if zapl.get(z) is not None and c[k] is not None]
        # E-ZAK po ukončení plnění zveřejní skutečně zaplacenou cenu – shoduje se s naším součtem?
        c["souhlas_zaplaceno"] = (None if not c.get("ukonceno_plneni") or not porovnani_z
                                  else any(abs(_halere(a) - _halere(b)) <= 100 for a, b in porovnani_z))
        c["souhlas_ezak"] = (None if not c["dodatky"] or not porovnani
                             else all(abs(_halere(a) - _halere(b)) <= 100 for a, b in porovnani))
        c["dodatky_bez_dph"] = (sum(_halere(d["bez_dph"]) for d in c["dodatky"] if d["bez_dph"] is not None) / 100
                                if any(d["bez_dph"] is not None for d in c["dodatky"]) else None)
    poradi = ["stavba", "projekt", "technicky_dozor", "bozp", "vybaveni", "administrace"]
    return sorted(casti, key=lambda c: poradi.index(c["role"]) if c["role"] in poradi else 99)


def _zaplaceno_celkem(vitez: dict) -> dict:
    """Součet skutečně uhrazených částek za všechny roky z E-ZAK (druh zaplaceno), každý základ zvlášť."""
    z = vitez.get("zaplaceno") or []
    vysl = {}
    for pole, s_dph in (("bez_dph", False), ("s_dph", True)):
        h = [x["hodnota"] for x in z if x.get("s_dph") is s_dph]
        vysl[pole] = sum(_halere(x) for x in h) / 100 if h else None
    return vysl


def _ceny_blizko(puvodni: dict | None, vitez: dict) -> bool:
    """Spojení zakázky se smlouvou jen podle role: ceny bez DPH se nesmí lišit o víc než pětinu (jinak jde
    nejspíš o jinou smlouvu, např. objednávka PD interiérů 190 000 Kč vs. zakázka na PD 1 982 000 Kč)."""
    a = _bez_dph((puvodni or {}).get("castky") or [])
    b = _bez_dph(vitez.get("nabidkova") or []) or _bez_dph(vitez.get("smluvni") or [])   # nabídka = původní cena
    return a is None or b is None or abs(a - b) <= 0.2 * max(abs(a), abs(b))


def prepocet_celkovych_dodatku(c: dict, pole: str) -> None:
    """Některé subjekty (Slatinné lázně, Balneo LDA) uvádějí u dodatku v registru novou CELKOVOU cenu díla,
    ne změnu (dodatek č. 1: 64 480 654,46 Kč při původní ceně 64 330 560 Kč). Částka dodatku mezi 80 a 150 %
    ceny před dodatkem se proto bere jako cena po dodatku (změna takové velikosti by zákon o zadávání
    veřejných zakázek nedovolil) a změnou je rozdíl proti ceně před dodatkem (`castka_je_celkova`,
    `celkova_bez_dph`/`celkova_s_dph`). Volá se pro každý základ DPH zvlášť: nejdřív bez DPH, pak (po
    dopočtu DPH u změn) s DPH; dodatek, který je celkový bez DPH, je celkový i s DPH (#142)."""
    if not c["puvodni"] or c["puvodni"].get(pole) is None:
        return
    prubezne = _halere(c["puvodni"][pole])
    for d in c["dodatky"]:
        if d[pole] is None:
            continue
        h = _halere(d[pole])
        celkova = (d.get("castka_je_celkova") if pole == "s_dph" and "celkova_bez_dph" in d
                   else prubezne > 0 and 0.8 * prubezne <= h <= 1.5 * prubezne)
        if celkova and not d.get("s_dph_dopocteno"):
            d["castka_je_celkova"] = True
            d["celkova_" + pole] = d[pole]
            d[pole] = (h - prubezne) / 100
            prubezne = h
        else:
            prubezne += _halere(d[pole])


def faze(zakazky: list[dict], smlouvy: list[dict]) -> str:
    """Návrh fáze z dokladů (ne úřední stav): podle hlavní zakázky na stavbu."""
    stavby = [z for z in zakazky if z["role"] == "stavba"]
    def _hotovo(z: dict) -> bool:  # u vícečástečné zakázky musí být ukončeny všechny části
        stavy = [c["stav"] for c in z["casti"]] if z["stav"] is None and z["casti"] else [z["stav"]]
        return all(st == "ukončeno plnění" for st in stavy)

    if any(_hotovo(z) for z in stavby):
        return "dokonceno"
    if any(v for z in stavby for c in z["casti"] for v in c["vitezove"]) or \
            any(s["role"] == "stavba" for s in smlouvy):
        return "probiha"
    if stavby:
        return "soutezi_se"
    return "pripravuje_se"


def stavba_zaplacena(casti: list[dict]) -> bool:
    """Město podle E-ZAK zaplatilo celou cenu stavby po dodatcích (tolerance 1 %). O probíhající stavbě pak doklady nesvědčí,
    o dokončení ale také ne: to platí až se zápisem ukončení plnění (#476)."""
    stavby = [c for c in casti if c["role"] == "stavba"]
    def _cela(c: dict) -> bool:
        zaplaceno = c.get("ezak_zaplaceno") or {}
        return any((zaplaceno.get(zaklad) or 0) >= 0.99 * c[cena] for zaklad, cena in
                   (("s_dph", "cena_po_dodatcich_s_dph"), ("bez_dph", "cena_po_dodatcich"))
                   if c.get(cena) and not c.get("neuplne_" + cena))
    return bool(stavby) and all(_cela(c) for c in stavby)


def nacti_sprm(koren: Path) -> tuple[dict, list[dict]]:
    """Aktivity SPRM (raw/sprm/projekty.json) podle id a pravidla přiřazení (config/sprm_pravidla.yaml)."""
    cesta = koren / "raw" / "sprm" / "projekty.json"
    aktivity = {int(a["id"]): a for a in json.loads(cesta.read_text(encoding="utf-8"))} if cesta.exists() else {}
    pr_cesta = koren / "config" / "sprm_pravidla.yaml"
    pravidla = yaml.safe_load(pr_cesta.read_text(encoding="utf-8")) or [] if pr_cesta.exists() else []
    return aktivity, pravidla


def prirad_sprm(karta: dict, yaml_projekt: dict, aktivity: dict, pravidla: list[dict]) -> list[dict]:
    """Opatření SPRM karty (#168): `sprm: [id]` v YAML karty (potvrzeno), jinak pravidla podle názvu a popisu
    (návrh, dokud ho Ondřej nepotvrdí). Prázdný seznam = karta nepatří k žádnému opatření (nebo nevíme)."""
    if not aktivity:
        return []
    if yaml_projekt.get("sprm") is not None:
        ids, potvrzeno, text = [int(x) for x in yaml_projekt.get("sprm") or []], True, ""
    else:
        text = " ".join(filter(None, [karta["nazev"], karta.get("popis")]))
        shody = [pr for pr in pravidla if re.search(pr["vzor"], text, re.I)]
        ids = list(dict.fromkeys(int(pr["sprm_id"]) for pr in shody))
        potvrzeno = None
    vysledek = []
    for i in ids:
        a = aktivity.get(i)
        if not a:
            continue
        shody_i = [pr for pr in pravidla if int(pr["sprm_id"]) == i and re.search(pr["vzor"], text, re.I)]
        pot = potvrzeno if potvrzeno is not None else all(pr.get("potvrzeno") for pr in shody_i)
        ai = potvrzeno is None  # návrh z pravidel Clauda; `sprm: [id]` v YAML je ruční (Ondřej)
        citace = re.search(shody_i[0]["vzor"], text, re.I).group(0) if ai and shody_i else None
        # citace = doslovný úsek názvu/popisu karty, na který pravidlo sedlo; ověřuje ho kód
        overeni = ("overeno_kodem" if citace and citace.lower() in text.lower() else "navrh") if ai else "schvaleno"
        vysledek.append({"id": i, "sprm_ai": ai, "citace": citace, "overeni": overeni, "aktivita": a["aktivita"], "opatreni": a.get("opatreni"),
                         "osa": a.get("osa_nazev"), "stav_v_evidenci": a.get("stav"),
                         "potvrzeno": bool(pot), "jistota": "nase_propojeni",
                         "zdroj": "https://trebonaci.cz/wp-json/trebonaci/v1/projekty"})
    return vysledek


def sestav(koren: Path, data: dict) -> tuple[list[dict], list[str]]:
    chyby, vysledek, ids = [], [], set()
    aktivity, pravidla = nacti_sprm(koren)
    for pr in pravidla:
        try:
            re.compile(pr["vzor"])
        except re.error as e:
            chyby.append(f"sprm_pravidla: chybný vzor {pr.get('vzor')!r}: {e}")
        if aktivity and int(pr["sprm_id"]) not in aktivity:
            chyby.append(f"sprm_pravidla: aktivita {pr['sprm_id']} v evidenci SPRM není")
    yaml_podle_id = {}
    from pipeline import zasobnik as modul_zasobnik   # až tady: zasobnik importuje projekty
    napady = modul_zasobnik.nacti_napady(koren)
    for p in nacti_projekty(koren):
        for pole in ("id", "nazev", "vazby"):
            if not p.get(pole):
                chyby.append(f"projekt {p.get('id')!r}: chybí pole {pole}")
        if p.get("id") in ids:
            chyby.append(f"projekt {p['id']}: duplicitní id")
        ids.add(p.get("id"))
        if chyby:
            continue
        for vzor in (p["vazby"].get("hledat") or []) + (p["vazby"].get("vyloucit") or []):
            try:
                re.compile(vzor)
            except re.error as e:
                chyby.append(f"projekt {p['id']}: chybný vzor {vzor!r}: {e}")
        from pipeline.rozpocet_zmeny import normalizuj_nazev
        roky = {r["rok"] for r in data.get("rozpocet", [])}
        nazvy_roku = ({normalizuj_nazev(r["nazev"]) for r in data.get("rozpocet", [])}
                      | {normalizuj_nazev(r["ucel"]) for r in data.get("rozpocet_zmeny", [])})
        for nazev in (p.get("rozpocet") or {}).get("schvaleny") or []:
            if roky and normalizuj_nazev(nazev) not in nazvy_roku:
                chyby.append(f"projekt {p['id']}: položka schváleného rozpočtu {nazev!r} v rozpočtu není")
        for i in p.get("sprm") or []:
            if aktivity and int(i) not in aktivity:
                chyby.append(f"projekt {p['id']}: aktivita SPRM {i} v evidenci není")
        chyby_n = modul_zasobnik.chyby_napadu(f"projekt {p['id']}", p.get("napady"), napady)
        chyby += chyby_n
        yaml_podle_id[p["id"]] = p
        vysledek.append(sestav_projekt(p, data))
        if p.get("napady") and not chyby_n:   # chybná vazba se jen nahlásí (úklid #326), nespadne na int()   # nápady občanů, ze kterých investice vzešla (#350) – ruční vazba
            vysledek[-1]["napady"] = modul_zasobnik.napady_polozky(p, napady)
    if not chyby:
        auto = automaticke_projekty(data, vysledek)
        yaml_podle_id.update({p["id"]: p for p in auto})
        vysledek += [sestav_projekt(p, data) for p in auto]
        chyby += napady_automatickych(koren, vysledek, napady)
    for k in vysledek:
        k["sprm"] = prirad_sprm(k, yaml_podle_id.get(k["id"], {}), aktivity, pravidla)
    return vysledek, chyby


AUTO_OD = "2025-01-01"
AUTO_MIN_S_DPH = 1_000_000.0
AUTO_ZADAVATELE = ("00247618",)       # město; investice městských společností jen ručně (YAML)
OBLAST_PODLE_NAZVU = [("voda_odpady", r"vodovod|kanaliz|rybník|hráz|odbahn|kašn"),
                      ("doprava", r"\bMK\b|komunikac|chodník|ulic|parkoviš|osvětlen|most|propust"),
                      ("sport", r"hřišt|sportov|tělocvič|pohybu"),
                      ("skolstvi", r"\bZŠ\b|\bMŠ\b|škol"),
                      ("socialni", r"\bDPS\b|senior|sociál"),
                      ("bydleni", r"byt|bytov"),
                      ("kultura", r"radnic|fasád|kolonád|divadl|památ")]


def _vzor_nazvu(nazev: str) -> str:
    """Vzor pro vyhledání smluv a usnesení k zakázce: celý název bez uvozovek, pomlčky a mezery volně."""
    jadro = re.sub(r"[„“\"']", "", " ".join(nazev.split())).strip()
    jadro = re.sub(r"\s*v Třeboni$", "", jadro)
    casti = [re.escape(x) for x in re.split(r"\s*[–-]\s*", jadro)]
    return r"\s*[–-]\s*".join(x.replace(r"\ ", r"\s+") for x in casti)


def napady_automatickych(koren: Path, karty: list[dict], napady: dict[int, dict] | None) -> list[str]:
    """Doplní `napady` automatickým kartám podle config/napady_investic.yaml (nemají vlastní YAML). Vrací chyby."""
    from pipeline import zasobnik as modul_zasobnik
    cesta = koren / "config" / "napady_investic.yaml"
    vazby = (yaml.safe_load(cesta.read_text(encoding="utf-8")) or {}) if cesta.exists() else {}
    podle_id = {k["id"]: k for k in karty if k.get("automaticka")}
    chyby = []
    for pid, ids in vazby.items():
        if pid not in podle_id:
            continue   # výpadek zdroje nesmí shodit běh; zaniklou kartu ohlásí test_vazby_automatickych_karet_plati
        chyby_n = modul_zasobnik.chyby_napadu(f"napady_investic {pid}", ids, napady)
        chyby += chyby_n
        if not chyby_n:
            podle_id[pid]["napady"] = modul_zasobnik.napady_polozky({"napady": ids}, napady)
    return chyby


def automaticke_projekty(data: dict, rucni: list[dict]) -> list[dict]:
    """Karty pro stavební zakázky města od roku 2025 se smluvní cenou aspoň 1 mil. Kč s DPH, které nejsou
    v žádné ručně vedené kartě (#157). Identita = zakázka v E-ZAK; smlouvy, dodatky, dozor a usnesení se
    připojí podle celého názvu zakázky (naše propojení). Rozpočet se nepřiřazuje."""
    pokryte = {z["id"] for p in rucni for z in p["zakazky"]}
    vysledek = []
    for z in data["zakazky"]:
        if (z["subjekt_ico"] not in AUTO_ZADAVATELE or z.get("druh") != "stavebni" or z["id"] in pokryte
                or (z.get("datum_zahajeni") or "") < AUTO_OD or z.get("stav") == "zrušen"):
            continue
        ceny = [k["hodnota"] for c in z["casti"] for v in c["vitezove"] for k in v["castky"]
                if k.get("druh") == "smluvni" and k.get("s_dph") is True]
        if not ceny or max(ceny) < AUTO_MIN_S_DPH:
            continue
        nazev = " ".join(re.sub(r"[„“\"]", "", z["nazev"]).split())
        oblast = next((o for o, vz in OBLAST_PODLE_NAZVU if re.search(vz, nazev, re.I)), "jine")
        vysledek.append({"id": "auto-" + z["id"].removeprefix("ezak-").lower(), "nazev": nazev, "popis": "",
                         "oblast": oblast, "druh": "investicni", "vlastnik_subjekt_id": z["subjekt_ico"],
                         "automaticka": True, "rozpocet": {"org": [], "nazvy": [], "schvaleny": []},
                         # rámcová smlouva (např. na administraci více zakázek) není součástí akce
                         "vazby": {"hledat": [_vzor_nazvu(z["nazev"])], "vyloucit": [r"[Rr]ámcov"]}})
    return vysledek
