"""Pracovní zásobník projektů (#172): `data/zasobnik.yaml` + doklady z `data/` → `data/zasobnik.json`.

Model (rozhodnutí Ondřeje 21. 11. 2026): námět (aktivita SPRM) → zásobník (konkrétní projekt) →
rozpočet (ORG) → realizace → dokončení. Zásobník NENÍ dokument schválený městem, je to pracovní přehled.

Záznamy výstupu (`typ`):
- `polozka`  – projekt ze `data/zasobnik.yaml`. Doklady = smlouvy a zakázky na studii nebo projektovou
  dokumentaci podle vzorů `vazby.hledat` (naše propojení), které nejsou v žádné kartě investice.
  Z nich kód odvodí nositele (zadavatele) a nejvyšší zadaný stupeň připravenosti (doloženo smlouvou nebo
  zakázkou; říká, že práce byla zadána, ne že je hotová).
- `kandidat` – smlouva nebo zakázka na přípravu od roku 2023, která není v kartě ani v položce zásobníku
  (podklad pro doplnění zásobníku, nic se z něj nevyvozuje).
- `namet`    – aktivita Strategického plánu se stavem „Plánováno“ v evidenci, ke které není karta ani položka.

Nápady občanů (#350): položka může mít `napady: [id]` = ručně potvrzená vazba na zveřejněný nápad z mapy
na trebonaci.cz (`raw/napady/napady.json`, `pipeline/zdroje/napady.py`). Vztah je M:N (víc nápadů k jednomu
projektu, jeden nápad u víc projektů); nápad a projekt se neslučují. Výstup nese jen omezená veřejná pole nápadu.

Odhad nákladů stavby je jen ten, který je ručně opsaný ze zdroje. Cena přípravy (#194) = smluvní ceny dokladů
položky (registr smluv, vítěz v E-ZAK) a zaplaceno podle E-ZAK; kód sčítá zvlášť ceny s DPH a ceny uvedené jen bez
DPH, dodatky zvlášť od původních smluv a zaplaceno zvlášť od smluvních cen. Zakázka a smlouva se stejnou smluvní cenou
(nebo dvě smlouvy se stejnou cenou do 60 dnů) se započtou jednou.
"""
from __future__ import annotations

import html
import json
import re
from datetime import date
from pathlib import Path

import yaml

from pipeline import projekty as modul_projekty
from pipeline.zdroje.prilohy_smluv import odkaz_uryvku

# Stupně připravenosti (pořadí = vyšší je dál). Doklad = zadaná zakázka nebo uzavřená smlouva.
STUPNE = [
    ("zamer", "záměr"),
    ("studie", "studie zadána"),
    ("projekt", "projektová dokumentace zadána"),
    ("projekt_povoleni", "projekt pro povolení stavby zadán"),
    ("projekt_provadeci", "prováděcí projekt zadán"),
]
PORADI = {k: i for i, (k, _) in enumerate(STUPNE)}
NAZEV_STUPNE = dict(STUPNE)

# Příprava stavby: studie, projekt, předprojektová příprava. DPS = dokumentace pro provedení stavby, ale také
# dům s pečovatelskou službou („DPS 1“, „DPS III“) – ten se vylučuje.
RE_PRIPRAVA = re.compile(
    r"projektov\w* dok|projektové dokum|drojektov|\(PD\)|zpracování PD|zhotov\w*\.? ?PD|\bPD\b|studi|"
    r"předprojektov|\bDSP\b|\bDZS\b|\bDUR\b|\bDPS\b(?!\s*(?:[0-9]|I\b|II\b|III\b|IA\b|IC\b))", re.I)
RE_DPS_DUM = re.compile(r"\bDPS\s*(?:[0-9]|I\b|II\b|III\b|IA\b|IC\b)")
RE_NE_PRIPRAVA = re.compile(r"havarijní|lázeňských procedur|rehabilitační pobyt|kybernetick", re.I)
KANDIDATI_OD = "2023-01-01"
# Mapa podnětů je dnes na /nase-priority/ (/podnety/ na ostrém webu vrací 404). Nový web z této adresy vede přímo na nápad.
NAPAD_URL = "https://trebonaci.cz/nase-priority/#napad-{id}"
OBLASTI = {"doprava", "voda_odpady", "sport", "skolstvi", "socialni", "bydleni", "kultura", "lazne", "zelen", "jine"}


def je_priprava(text: str) -> bool:
    t = " ".join((text or "").split())
    return bool(RE_PRIPRAVA.search(t)) and not RE_NE_PRIPRAVA.search(t)


def stupen(text: str) -> str:
    # „DPS IA“, „DPS 1“ = dům s pečovatelskou službou, ne dokumentace pro provedení stavby
    druh = modul_projekty.druh_projektu(RE_DPS_DUM.sub("dům s pečovatelskou službou", text))
    return {"architektonická studie": "studie", "projekt prováděcí": "projekt_provadeci",
            "projekt pro stavební řízení a prováděcí": "projekt_provadeci",
            "projekt pro stavební řízení": "projekt_povoleni"}.get(druh, "projekt")


# Rozsah zakázky v textu smlouvy (úryvky z `raw/smlouvy/terminy.json`, `pipeline/zdroje/prilohy_smluv.py`):
# „ve stupni pro vydání povolení stavby (DVPS)“, „pro zadání a provedení stavby (DZS/DPS)“ (15. 12. 2026).
RE_TEXT_PROVADECI = re.compile(r"proveden[ií]\s+stavby|prov[aá]d[ěe]c\w*\s+(?:projekt|dokumentac)|\bDPS\b|\bDZS\b", re.I)
RE_TEXT_POVOLENI = re.compile(r"povolen[ií]\s+stavby|stavebn\w*\s+povolen|spole[čc]n\w*\s+povolen|"
                              r"[úu]zemn\w*\s+rozhodnut|\bDVPS\b|\bDSP\b|\bDUR\b", re.I)


def nacti_uryvky_stupne(koren: Path) -> dict[str, list[dict]]:
    """{zdroj_id: [{url, strana, text}]} úryvků o rozsahu projektové dokumentace z příloh smluv."""
    cesta = koren / "raw" / "smlouvy" / "terminy.json"
    if not cesta.exists():
        return {}
    vysledek = {}
    for zid, z in json.loads(cesta.read_text(encoding="utf-8")).items():
        u = [{"url": f["url"] if x["strana"] else odkaz_uryvku(f, None), "strana": x["strana"], "text": x["text"]}
             for f in z.get("soubory") or [] for x in f.get("uryvky_stupne") or []]
        if u:
            vysledek[zid] = u
    return vysledek


def _veta(text: str, m: re.Match) -> str:
    """Doslovná věta (část úryvku mezi tečkami) se shodou – citace pro kartu."""
    od = max(text.rfind(". ", 0, m.start()) + 2, 0) if text.rfind(". ", 0, m.start()) >= 0 else 0
    do = text.find(". ", m.end())
    # odrážky z PDF (soukromé znaky jako U+F02D, „•“, „-“) na začátku věty do citace nepatří; zbytek je dál doslovný
    return re.sub(r"^[\ue000-\uf8ff•\-–\s]+", "", text[od:(do + 1 if do >= 0 else len(text))]).strip()[:400]


RE_NEZADANO = re.compile(r"\bnen[ií]\b|\bnebud\w*|\bnejsou\b|nezahrnuj\w*|neobsahuj\w*|\bmimo\b|"
                         r"nen[ií]\s+sou[čc][áa]st", re.I)


def _klauzule(text: str, m: re.Match) -> str:
    """Část věty, v níž může stát výluka shody. Před shodou sahá k středníku, dvojtečce nebo tečce (čárka
    může oddělovat jen položky výčtu, na který se zápor vztahuje: „nezahrnuje DPS, DZS ani dozor“), za shodou
    jen k nejbližší čárce – výluka další služby („…, která nezahrnuje autorský dozor“) stupeň neruší (#326)."""
    od = max(text.rfind(z, 0, m.start()) for z in (";", ". ", ":")) + 1
    konce = [i for i in (text.find(z, m.end()) for z in (",", ";", ". ")) if i >= 0]
    return text[od:min(konce) if konce else len(text)]


def stupen_ze_smlouvy(uryvky: list[dict]) -> tuple[str, dict] | None:
    """Nejvyšší stupeň, který text smlouvy výslovně zadává, s doslovnou citací (strana, URL přílohy).

    Věta, která stupeň vylučuje („není předmětem“, „nebude řešit“), se nepočítá. Zkratky domu s pečovatelskou
    službou („DPS IA“) se maskují znaky stejné délky, aby pozice shody seděly na původní text."""
    for st, vzor in (("projekt_provadeci", RE_TEXT_PROVADECI), ("projekt_povoleni", RE_TEXT_POVOLENI)):
        for u in uryvky:
            t = RE_DPS_DUM.sub(lambda m: "x" * len(m.group(0)), u["text"])
            for m in vzor.finditer(t):
                citace = _veta(u["text"], m)
                if not RE_NEZADANO.search(_klauzule(t, m)):
                    return st, {"text": citace, "url": u["url"], "strana": u["strana"]}
    return None


def _stupen_dokladu(d: dict, uryvky: dict[str, list[dict]]) -> tuple[str, dict | None]:
    st = stupen(d["text"])
    z_textu = stupen_ze_smlouvy(uryvky.get(d["id"]) or [])
    if z_textu and PORADI[z_textu[0]] > PORADI[st]:
        return z_textu
    return st, None


def nacti(koren: Path) -> list[dict]:
    cesta = koren / "data" / "zasobnik.yaml"
    if not cesta.exists():
        return []
    return (yaml.safe_load(cesta.read_text(encoding="utf-8")) or {}).get("polozky") or []


def nacti_napady(koren: Path) -> dict[int, dict] | None:
    """Zveřejněné nápady z `raw/napady/napady.json`; None = soubor zatím není (zdroj ještě nestažen)."""
    cesta = koren / "raw" / "napady" / "napady.json"
    if not cesta.exists():
        return None
    return {int(n["id"]): n for n in json.loads(cesta.read_text(encoding="utf-8"))}


def napady_polozky(p: dict, napady: dict[int, dict] | None) -> list[dict]:
    """Vazba položky na nápady: ručně v YAML (`napady: [id]`), proto naše propojení; pole jen omezená veřejná."""
    vysledek = []
    for i in p.get("napady") or []:
        n = (napady or {}).get(int(i))
        if n:
            vysledek.append({"id": n["id"], "nazev": n["nazev"], "stav": n["stav"], "stav_nazev": n.get("stav_nazev"),
                             "podpora": n.get("podpora", 0), "diskuse": n.get("diskuse", 0),
                             "url": NAPAD_URL.format(id=n["id"]), "jistota": "nase_propojeni"})
    return vysledek


def _cena(castky: list[dict], druh: str = "smluvni") -> dict | None:
    """Cena dokladu z doslovně opsaných částek: s DPH a bez DPH, jak je uvádí zdroj (nulové = neuvedeno)."""
    vybrane = [c for c in castky or [] if c.get("druh") == druh and c.get("hodnota")]
    if not vybrane:
        return None
    s = [c for c in vybrane if c.get("s_dph") is True]
    b = [c for c in vybrane if c.get("s_dph") is False]
    return {"s_dph": round(sum(c["hodnota"] for c in s), 2) if s else None,
            "bez_dph": round(sum(c["hodnota"] for c in b), 2) if b else None,
            "citace": [c["citace"] for c in s + b]}


def _cena_zakazky(z: dict, druh: str) -> dict | None:
    castky = [c for cast in z.get("casti", []) for v in cast.get("vitezove", []) for c in v.get("castky", [])]
    return _cena(castky, druh)


def _doklady(data: dict) -> list[dict]:
    """Smlouvy a zakázky na přípravu stavby, sjednocené do jednoho tvaru."""
    vysledek = []
    for z in data.get("zakazky", []):
        # zakázka dokládá zadání jen s vybraným dodavatelem (zrušená nebo běžící soutěž ne)
        if je_priprava(z["nazev"]) and _zadano(z):
            vysledek.append({"typ": "zakazka", "id": z["id"], "text": " ".join(html.unescape(z["nazev"]).split()),
                             "datum": z.get("datum_zahajeni"), "ico": z.get("subjekt_ico"), "url": z.get("url"),
                             "cena": _cena_zakazky(z, "smluvni"), "zaplaceno": _cena_zakazky(z, "zaplaceno"),
                             "dodatek": False,
                             "data_smluv": sorted({c["datum_uzavreni_smlouvy"] for c in z.get("casti", [])
                                                   if c.get("datum_uzavreni_smlouvy")})})
    for s in data.get("smlouvy", []):
        if je_priprava(s.get("predmet")):
            text = " ".join(html.unescape(s["predmet"]).split())
            vysledek.append({"typ": "smlouva", "id": s["id"], "text": text,
                             "datum": s.get("datum_uzavreni"), "ico": s.get("subjekt_ico"), "url": s.get("url"),
                             "cena": _cena(s.get("castky")), "zaplaceno": None,
                             "dodatek": bool(s.get("navazuje_na") or modul_projekty.RE_DODATEK.search(text))})
    return vysledek


def _hodnoty(cena: dict | None) -> set[tuple[float, bool]]:
    if not cena:
        return set()
    return {(v, k == "s_dph") for k in ("s_dph", "bez_dph") if (v := cena.get(k)) is not None}


def _dny(a: str | None, b: str | None) -> int | None:
    try:
        return abs((date.fromisoformat(a) - date.fromisoformat(b)).days)
    except (TypeError, ValueError):
        return None


def zapocti(doklady: list[dict]) -> list[dict]:
    """Označí, které doklady se počítají do ceny přípravy (`zapocteno`), a proč ne (`nezapocteno`).

    Zakázka a smlouva na stejnou práci mají obvykle stejnou smluvní cenu: smlouva má přednost (je to podepsaná cena),
    zakázka se nezapočte. Dvě smlouvy se stejnou cenou do 60 dnů (smlouva + objednávka) se počítají jednou."""
    smlouvy = [d for d in doklady if d["typ"] == "smlouva" and d.get("cena")]
    vysledek, castecne = [], {}
    for d in doklady:
        d = dict(d)
        d["zapocteno"], d["nezapocteno"] = bool(d.get("cena")), None if d.get("cena") else "cena neuvedena"
        h = _hodnoty(d.get("cena"))
        if d["zapocteno"] and d["typ"] == "zakazka":
            # stejná cena, nebo stejné datum podpisu – E-ZAK po dodatku přepisuje smluvní cenu (#179).
            # Datum podpisu stačí, jen když registr pokrývá všechny části zakázky; cena zakázky je součet
            # všech částí, jinak by se nezapočetly i části, jejichž smlouva v registru není (#179, Codex v #217).
            data = set(d.get("data_smluv") or [])
            kryte = [s for s in smlouvy if not s.get("dodatek") and s.get("datum") in data]
            shoda = next((s for s in smlouvy if not s.get("dodatek") and h & _hodnoty(s["cena"])), None)
            if not shoda and kryte and {s["datum"] for s in kryte} >= data:
                shoda = kryte[0]
            if shoda:
                d["zapocteno"], d["nezapocteno"] = False, f"stejná smlouva jako {shoda['id']} (cena nebo datum podpisu)"
            elif kryte:
                # zakázka zůstává (její cena zahrnuje i tyto části), smlouvy jednotlivých částí se nezapočtou
                castecne.update({s["id"]: d["id"] for s in kryte})
        elif d["zapocteno"]:
            shoda = next((v for v in vysledek if v["typ"] == "smlouva" and v["zapocteno"] and h & _hodnoty(v["cena"])
                          and (_dny(v["datum"], d["datum"]) or 0) <= 60), None)
            if shoda:
                d["zapocteno"], d["nezapocteno"] = False, f"stejná cena jako smlouva {shoda['id']} (do 60 dnů)"
        vysledek.append(d)
    for v in vysledek:
        if v["id"] in castecne and v["zapocteno"]:
            v["zapocteno"], v["nezapocteno"] = False, f"část zakázky {castecne[v['id']]}, cena je v ceně zakázky"
    return vysledek


def cena_pripravy(doklady: list[dict]) -> dict:
    """Součty cen přípravy položky. Každý doklad přispívá jednou: cenou s DPH, a když ji zdroj neuvádí, cenou bez DPH
    (ta se sčítá zvlášť). Dodatky a zaplaceno (E-ZAK) jsou samostatné součty a nepřičítají se ke smluvním cenám."""
    def secti(polozky, pole="cena"):
        s = [d[pole]["s_dph"] for d in polozky if d.get(pole) and d[pole]["s_dph"] is not None]
        b = [d[pole]["bez_dph"] for d in polozky if d.get(pole) and d[pole]["s_dph"] is None and d[pole]["bez_dph"] is not None]
        return {"s_dph": round(sum(s), 2) if s else None, "bez_dph": round(sum(b), 2) if b else None,
                "pocet": len(s) + len(b)}
    zapoctene = [d for d in doklady if d.get("zapocteno")]
    return {"druh": "smluvni",
            "smlouvy": secti([d for d in zapoctene if not d.get("dodatek")]),
            "dodatky": secti([d for d in zapoctene if d.get("dodatek")]),
            "zaplaceno": secti([d for d in doklady if d.get("zaplaceno")], "zaplaceno") | {"druh": "zaplaceno"},
            "bez_ceny": sum(1 for d in doklady if not d.get("cena")),
            "jistota": "nase_propojeni"}


def _zadano(z: dict) -> bool:
    return z.get("stav") != "zrušen" and any(c.get("vitezove") for c in z.get("casti", []))


def _v_kartach(projekty: list[dict]) -> set[str]:
    return {x["id"] for k in projekty for x in k.get("zakazky", []) + k.get("smlouvy", [])}


def _stavby(polozka: dict, data: dict, v_kartach: set[str]) -> list[dict]:
    """Zakázky na stavbu podle vzorů položky, které nejsou v žádné kartě."""
    return [{"id": z["id"], "nazev": " ".join(z["nazev"].split()), "datum": z.get("datum_zahajeni"),
             "stav": z.get("stav"), "url": z.get("url")} for z in data.get("zakazky", [])
            if z["id"] not in v_kartach and not je_priprava(z["nazev"])
            and modul_projekty.role(z["nazev"]) == "stavba" and modul_projekty._odpovida(z["nazev"], polozka)]


def sestav_polozku(p: dict, doklady: list[dict], data: dict, v_kartach: set[str], subjekty: dict,
                   uryvky: dict[str, list[dict]] | None = None) -> dict:
    uryvky = uryvky or {}
    moje = sorted((d for d in doklady if d["id"] not in v_kartach and modul_projekty._odpovida(d["text"], p)),
                  key=lambda d: (d["datum"] or "", d["id"]))
    pripravenost = {"stupen": "zamer", "nazev": NAZEV_STUPNE["zamer"], "doklad": None,
                    "jistota": "dolozeno" if p.get("zdroj") else "nevime"}
    for d in moje:
        st, citace = _stupen_dokladu(d, uryvky)
        if PORADI[st] >= PORADI[pripravenost["stupen"]]:
            pripravenost = {"stupen": st, "nazev": NAZEV_STUPNE[st], "doklad": d, "jistota": "dolozeno"}
            if citace:   # stupeň z textu smlouvy, ne z názvu
                pripravenost["citace"] = citace
    nositele = list(dict.fromkeys(d["ico"] for d in moje if d["ico"]))
    return {
        "typ": "polozka", "id": p["id"], "nazev": p["nazev"], "popis": p.get("popis"), "oblast": p.get("oblast"),
        "nositele": [{"ico": i, "nazev": subjekty.get(i, i)} for i in nositele],
        "nositel_jistota": "nase_propojeni" if nositele else "nevime",
        "pripravenost": pripravenost,
        "doklady": (dokl := [d | {"stupen": _stupen_dokladu(d, uryvky)[0], "jistota": "nase_propojeni"}
                             for d in zapocti(moje)]),
        "cena_pripravy": cena_pripravy(dokl),
        "prvni_doklad": moje[0]["datum"] if moje else None,
        "odhad": _odhad(p.get("odhad")),
        "zdroj": p.get("zdroj"),
        "stavby": (stavby := _stavby(p, data, v_kartach)),
        "faze": _faze(moje, stavby),
    }


def _faze(doklady: list[dict], stavby: list[dict]) -> str:
    """`realizovano` = po poslední přípravě (bez dodatků) byla zadána stavba a je ukončené plnění (E-ZAK);
    `stavba` = po přípravě běží zakázka na stavbu → čas založit kartu; jinak `zasobnik`."""
    priprava = [d["datum"] or "" for d in doklady if not modul_projekty.RE_DODATEK.search(d["text"])]
    posledni = max(priprava) if priprava else ""
    po = [z for z in stavby if (z["datum"] or "") >= posledni]
    if any(z["stav"] == "ukončeno plnění" for z in po):
        return "realizovano"
    return "stavba" if po else "zasobnik"


def _odhad(o: dict | None) -> dict | None:
    if not o:
        return None
    return {"hodnota": float(o["hodnota"]), "mena": "CZK", "jednotka": "Kč", "s_dph": o.get("s_dph"),
            "druh": "odhad", "url": o.get("url"), "citace": o.get("citace"), "jistota": "dolozeno"}


def zkontroluj(polozky: list[dict], aktivity: dict, napady: dict[int, dict] | None = None) -> list[str]:
    chyby, ids = [], set()
    for p in polozky:
        pid = p.get("id")
        for pole in ("id", "nazev", "oblast"):
            if not p.get(pole):
                chyby.append(f"zásobník {pid!r}: chybí pole {pole}")
        if pid in ids:
            chyby.append(f"zásobník {pid}: duplicitní id")
        ids.add(pid)
        if p.get("oblast") and p["oblast"] not in OBLASTI:
            chyby.append(f"zásobník {pid}: neznámá oblast {p['oblast']!r}")
        hledat = (p.get("vazby") or {}).get("hledat") or []
        if not hledat and not (p.get("zdroj") or {}).get("url"):
            chyby.append(f"zásobník {pid}: položka bez vazeb musí mít zdroj s url (jen reálné nápady)")
        for vzor in hledat + ((p.get("vazby") or {}).get("vyloucit") or []):
            try:
                re.compile(vzor)
            except re.error as e:
                chyby.append(f"zásobník {pid}: chybný vzor {vzor!r}: {e}")
        o = p.get("odhad")
        if o and (o.get("hodnota") is None or not o.get("url") or "s_dph" not in o):
            chyby.append(f"zásobník {pid}: odhad potřebuje hodnotu, s_dph a url zdroje")
        for i in p.get("sprm") or []:
            if aktivity and int(i) not in aktivity:
                chyby.append(f"zásobník {pid}: aktivita SPRM {i} v evidenci není")
        chyby += chyby_napadu(f"zásobník {pid}", p.get("napady"), napady)
    return chyby


def chyby_napadu(kdo: str, ids: list | None, napady: dict[int, dict] | None) -> list[str]:
    """Kontrola ruční vazby `napady: [id]` (zásobník i karty investic, #350)."""
    chyby = []
    for i in ids or []:
        if not str(i).isdigit():
            chyby.append(f"{kdo}: id nápadu {i!r} není číslo")
        elif napady is None:
            chyby.append(f"{kdo}: nápady zatím nejsou stažené (raw/napady/napady.json)")
        elif int(i) not in napady:
            chyby.append(f"{kdo}: nápad {i} mezi zveřejněnými nápady není")
    return chyby


def nacti_subjekty(koren: Path) -> dict:
    cesta = koren / "config" / "subjekty.yaml"
    if not cesta.exists():
        return {}
    return {str(s["ico"]): s["nazev"] for s in yaml.safe_load(cesta.read_text(encoding="utf-8")) or []}


def firmy_ico(koren: Path) -> set[str]:
    """IČO městských obchodních společností (typ `sro`). Jejich zakázky a smlouvy bez silnějšího
    věcného okruhu patří do okruhu Městské společnosti, ne do Rozvoje a správy (#131 pozn., Ondřej 25. 11.)."""
    cesta = koren / "config" / "subjekty.yaml"
    if not cesta.exists():
        return set()
    return {str(s["ico"]) for s in yaml.safe_load(cesta.read_text(encoding="utf-8")) or [] if s.get("typ") == "sro"}


def sestav(koren: Path, data: dict, projekty: list[dict]) -> tuple[list[dict], list[str]]:
    aktivity, pravidla = modul_projekty.nacti_sprm(koren)
    rucni = nacti(koren)
    napady = nacti_napady(koren)
    chyby = zkontroluj(rucni, aktivity, napady)
    if chyby:
        return [], chyby
    subjekty = nacti_subjekty(koren)
    uryvky = nacti_uryvky_stupne(koren)
    doklady = _doklady(data)
    v_kartach = _v_kartach(projekty)
    vysledek = []
    for p in rucni:
        z = sestav_polozku(p, doklady, data, v_kartach, subjekty, uryvky)
        z["sprm"] = modul_projekty.prirad_sprm(z, p, aktivity, pravidla)
        z["napady"] = napady_polozky(p, napady)
        vysledek.append(z)
    pouzite = v_kartach | {d["id"] for z in vysledek for d in z["doklady"]}
    for d in sorted(doklady, key=lambda d: (d["datum"] or "", d["id"]), reverse=True):
        if d["id"] in pouzite or (d["datum"] or "") < KANDIDATI_OD:
            continue
        vysledek.append({"typ": "kandidat", "id": f"kandidat-{d['id']}", "nazev": d["text"],
                         "nositele": [{"ico": d["ico"], "nazev": subjekty.get(d["ico"], d["ico"])}] if d["ico"] else [],
                         "doklad": d, "stupen": stupen(d["text"]), "jistota": "nase_propojeni"})
    v_pouziti = {s["id"] for k in projekty for s in k.get("sprm", [])} | \
                {s["id"] for z in vysledek if z["typ"] == "polozka" for s in z["sprm"]}
    for i, a in sorted(aktivity.items()):
        if a.get("stav") == "Plánováno" and i not in v_pouziti:
            vysledek.append({"typ": "namet", "id": f"sprm-{i}", "nazev": " ".join(a["aktivita"].split()),
                             "osa": a.get("osa_nazev"), "opatreni": a.get("opatreni"),
                             "stav_v_evidenci": a.get("stav"), "komentar": a.get("komentar") or None,
                             "faze": "namet", "jistota": "dolozeno",
                             "zdroj": "https://trebonaci.cz/wp-json/trebonaci/v1/projekty"})
    return vysledek, chyby
