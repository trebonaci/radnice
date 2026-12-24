"""Vlastní příjmy obcí z výkazů FIN 2-12 M (Monitor státní pokladny) → `raw/prijmy_obci/` (#461).

Jednou ročně (po uzávěrce roku) se stáhnou prosincové výkazy `FinM/RRRR_12_Data_CSUIS_FINM` (adresy jsou v
`raw/vydaje_obci/manifest.json`, pole `vykazy`). V každém ZIPu je tabulka `FINM201_RRRR012.csv`: příjmy mají typ
řádku 2 (tabulka 000100), výdaje 3. U každé obce se sečtou skutečné příjmy (částka „od počátku roku“) zvlášť pro třídy
1 daňové, 2 nedaňové, 3 kapitálové, 4 přijaté transfery, dál příjmy z pronájmu majetku (podseskupení 213)
a převody mezi vlastními fondy (podseskupení 413, ty jsou součástí třídy 4). Transfery se dělí na neinvestiční
(41xx bez 413, `transfery_bezne`) a investiční (42xx, `transfery_kapitalove`); jiná položka třídy 4 je chyba. Součty se dělají v haléřích celými čísly,
v souboru jsou celé koruny (zaokrouhleno od nuly).

Obec = účetní jednotka s druhem `04` v číselníku účetních jednotek (`CIS_UCJED.CSV`; 03 jsou kraje, 05 dobrovolné
svazky obcí, regionální rady a jiné jednotky se vynechají). Ve výkazu samotném druh jednotky není.
Do výtahu jdou obce, jejichž příjmy tříd 1 až 3 za poslední rok jsou aspoň `PRAH_KC`.

Spuštění (ručně jednou ročně, mimo denní běh):
    python -m pipeline.zdroje.prijmy_obci

Kontroly: období souboru = RRRR012, závěrečný řádek `ZZZ` = počet datových řádků, dostatek účetních jednotek,
žádný dvojitý řádek, součet třídy 1 až 4 Třeboně za rok 2025 po odečtení převodů mezi vlastními fondy = hodnota
ze závěrečného účtu (`KONTROLA_TREBON`). Když nesedí, vypíše se rozpad a nic se neuloží.
"""
from __future__ import annotations

import hashlib
import io
import json
import re
import sys
import urllib.error
import urllib.request
import zipfile
from datetime import date
from pathlib import Path

ICO_TREBON = "00247618"
KATALOG = "https://monitor.statnipokladna.gov.cz/api/opendata/monitor"
CISELNIK_URL = "https://monitor.statnipokladna.gov.cz/data/csv/CIS_UCJED.CSV"
ROKY = [2021, 2022, 2023, 2024, 2025]
PRAH_KC = 80_000_000
PRAH_HALERE = PRAH_KC * 100
DRUH_OBEC = "04"
# Třeboň 2025: třídy 1 až 4 bez převodů mezi vlastními fondy (podseskupení 413), závěrečný účet města po konsolidaci
KONTROLA_TREBON = {"rok": 2025, "halere": 53_016_043_980}
MIN_JEDNOTEK = 5000        # v souboru je kolem 7 000 jednotek s příjmy
USER_AGENT = "radnice-trebon/1.0 (otevrena data)"
# jméno sloupce (za dvojtečkou v hlavičce) → klíč
NAZVY_SLOUPCU = {
    "ZC_VYKAZ": "vykaz", "ZC_VTAB": "tabulka", "0FISCPER": "obdobi", "ZC_UCJED": "ucjed", "ZC_ICO": "ico",
    "0CI_TYPE": "typ", "0FUNC_AREA": "paragraf", "ZCMMT_ITM": "polozka", "ZU_ROZKZ": "skutecnost",
}
POVINNE = set(NAZVY_SLOUPCU.values())
TABULKA_PRIJMY = "000100"
TRIDY = {"1": "dane", "2": "nedane", "3": "kapitalove", "4": "transfery"}
POLE = ["dane", "nedane", "kapitalove", "transfery", "pronajem", "prevody_fondy", "transfery_bezne",
        "transfery_kapitalove"]
PREDPONY_NAZVU = ("Statutární město ", "Hlavní město ", "Městys ", "Město ", "Obec ")


class ChybaPrijmu(Exception):
    pass


def ziskej(url: str, timeout: int = 900) -> bytes:
    pozadavek = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(pozadavek, timeout=timeout) as odpoved:
            return odpoved.read()
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ChybaPrijmu(f"{url}: {e}") from e


def halere(text: str) -> int:
    """Částka „123.45 “ nebo „123.45-“ (záporná, znaménko na konci) na celé haléře."""
    t = text.strip()
    zaporne = t.endswith("-")
    t = t.rstrip("-").strip()
    m = re.fullmatch(r"(\d+)(?:\.(\d{1,2}))?", t)
    if not m:
        raise ChybaPrijmu(f"částka {text!r} není číslo")
    v = int(m.group(1)) * 100 + int((m.group(2) or "0").ljust(2, "0"))
    return -v if zaporne else v


def kc(h: int) -> int:
    """Haléře na celé koruny, polovina od nuly."""
    a = (abs(h) * 2 + 100) // 200
    return -a if h < 0 else a


def sloupce(hlavicka: str) -> dict[str, int]:
    nazvy = [s.rsplit(":", 1)[-1].strip() for s in hlavicka.lstrip("﻿").strip().split(";")]
    index = {NAZVY_SLOUPCU[n]: i for i, n in enumerate(nazvy) if n in NAZVY_SLOUPCU}
    chybi = POVINNE - set(index)
    if chybi:
        raise ChybaPrijmu(f"v hlavičce chybí sloupce: {sorted(chybi)}; je: {nazvy}")
    return index


def url_vykazu(koren: Path) -> dict[int, str]:
    manifest = json.loads((koren / "raw" / "vydaje_obci" / "manifest.json").read_text(encoding="utf-8"))
    vysledek = {}
    for u in manifest.get("vykazy", []):
        m = re.search(r"/(\d{4})_12_Data_CSUIS_FINM\.zip$", u)
        if m:
            vysledek[int(m.group(1))] = u
    return vysledek


def secti_rok(zip_obsah: bytes, rok: int) -> dict[str, dict[str, int]]:
    """IČO → součty v haléřích {dane, nedane, kapitalove, transfery, pronajem, prevody_fondy,
    transfery_bezne, transfery_kapitalove} za všechny jednotky
    s příjmy; které z nich jsou obce, určuje až číselník."""
    try:
        z = zipfile.ZipFile(io.BytesIO(zip_obsah))
    except zipfile.BadZipFile as e:
        raise ChybaPrijmu(f"výkaz {rok}: soubor není ZIP") from e
    nazev = next((n for n in z.namelist() if n.upper().startswith("FINM201_")), None)
    if nazev is None:
        raise ChybaPrijmu(f"výkaz {rok}: ZIP neobsahuje FINM201_* ({z.namelist()})")
    ocekavane = f"{rok}012"
    soucty: dict[str, dict[str, int]] = {}
    videno: set[tuple[str, str, str]] = set()
    pocet = 0
    zaverecny = None
    with io.TextIOWrapper(z.open(nazev), encoding="utf-8-sig", newline="") as f:
        idx = sloupce(f.readline().rstrip("\r\n"))
        for r in f:
            r = r.rstrip("\r\n")
            if not r:
                continue
            p = r.split(";")
            if len(p) <= max(idx.values()):
                raise ChybaPrijmu(f"výkaz {rok}: krátký řádek: {r[:80]!r}")
            if p[idx["vykaz"]] == "ZZZ":       # závěrečný řádek: v posledním sloupci s částkou počet datových řádků
                zaverecny = halere(p[idx["skutecnost"]]) // 100
                continue
            pocet += 1
            if p[idx["obdobi"]] != ocekavane:
                raise ChybaPrijmu(f"výkaz {rok}: období {p[idx['obdobi']]!r} místo {ocekavane!r}")
            if p[idx["tabulka"]] != TABULKA_PRIJMY or p[idx["typ"]] != "2":
                continue
            polozka = p[idx["polozka"]].strip()
            klic = (p[idx["ucjed"]], p[idx["paragraf"]], polozka)
            if klic in videno:
                raise ChybaPrijmu(f"výkaz {rok}: dvojitý řádek příjmů {klic}")
            videno.add(klic)
            if polozka[:1] not in TRIDY:
                raise ChybaPrijmu(f"výkaz {rok}: položka příjmů {polozka!r} mimo třídy 1 až 4")
            h = halere(p[idx["skutecnost"]])
            s = soucty.setdefault(p[idx["ico"]], dict.fromkeys(POLE, 0))
            s[TRIDY[polozka[0]]] += h
            if polozka.startswith("213"):
                s["pronajem"] += h
            elif polozka.startswith("413"):
                s["prevody_fondy"] += h
            elif polozka.startswith("41"):
                s["transfery_bezne"] += h
            elif polozka.startswith("42"):
                s["transfery_kapitalove"] += h
            elif polozka[0] == "4":
                raise ChybaPrijmu(f"výkaz {rok}: položka třídy 4 {polozka!r} mimo podseskupení 41 a 42")
    if zaverecny is None or zaverecny != pocet:
        raise ChybaPrijmu(f"výkaz {rok}: soubor je neúplný (řádků {pocet}, závěrečný řádek {zaverecny})")
    for ico, s in soucty.items():
        if s["transfery"] != s["transfery_bezne"] + s["transfery_kapitalove"] + s["prevody_fondy"]:
            raise ChybaPrijmu(f"výkaz {rok}: IČO {ico}: transfery {s['transfery']} haléřů nejsou součtem "
                              f"běžných, kapitálových a převodů mezi fondy")
    if len(soucty) < MIN_JEDNOTEK:
        raise ChybaPrijmu(f"výkaz {rok}: jen {len(soucty)} jednotek s příjmy (čekáme ≥ {MIN_JEDNOTEK})")
    return soucty


def nacti_ciselnik(obsah: bytes) -> dict[str, dict]:
    """IČO → {"druhy": množina druhů jednotky, "nazev": nejnovější dlouhý název}; jen jednotky s druhem do dat."""
    r = io.TextIOWrapper(io.BytesIO(obsah), encoding="utf-8-sig", newline="")
    hlavicka = r.readline().rstrip("\r\n").split(";")
    nazvy = [h.strip('"').split(" ", 1)[0] for h in hlavicka]

    def sl(jmeno):
        if jmeno not in nazvy:
            raise ChybaPrijmu(f"v číselníku účetních jednotek chybí sloupec {jmeno}")
        return nazvy.index(jmeno)
    i_ico, i_druh, i_do, i_nazev = sl("/BIC/ZC_ICO"), sl("/BIC/ZC_DUIF"), sl("DATETO"), sl("TXTXL")
    vysledek: dict[str, dict] = {}
    for radek in r:
        radek = radek.rstrip("\r\n")
        if not radek:
            continue
        p = [c.strip('"') for c in radek.split(";")]
        if len(p) <= max(i_ico, i_druh, i_do, i_nazev):
            continue
        z = vysledek.setdefault(p[i_ico], {"druhy": set(), "do": "", "nazev": ""})
        z["druhy"].add(p[i_druh])
        if p[i_do] >= z["do"] and p[i_nazev]:
            z["do"], z["nazev"] = p[i_do], p[i_nazev]
    if not any(DRUH_OBEC in z["druhy"] for z in vysledek.values()):
        raise ChybaPrijmu("číselník účetních jednotek neobsahuje žádnou obec (druh 04)")
    return vysledek


def kratky_nazev(nazev: str) -> str:
    for predpona in PREDPONY_NAZVU:
        if nazev.startswith(predpona):
            return nazev[len(predpona):].strip()
    return nazev.strip()


def zkontroluj_trebon(soucty_roku: dict[int, dict[str, dict[str, int]]]) -> None:
    rok, ocekavane = KONTROLA_TREBON["rok"], KONTROLA_TREBON["halere"]
    s = soucty_roku.get(rok, {}).get(ICO_TREBON)
    if s is None:
        raise ChybaPrijmu(f"kontrola Třeboně: ve výkazu {rok} chybí IČO {ICO_TREBON}")
    celkem = s["dane"] + s["nedane"] + s["kapitalove"] + s["transfery"] - s["prevody_fondy"]
    if celkem != ocekavane:
        rozpad = "; ".join(f"{k} {s[k] / 100:,.2f}" for k in POLE)
        raise ChybaPrijmu(f"kontrola Třeboně {rok}: třídy 1 až 4 bez převodů mezi fondy {celkem / 100:,.2f} Kč, "
                          f"čekáme {ocekavane / 100:,.2f} Kč; rozpad: {rozpad}")


def sestav_vytah(soucty_roku: dict[int, dict[str, dict[str, int]]], ciselnik: dict[str, dict],
                 roky: list[int]) -> list[dict]:
    posledni = roky[-1]
    obce = []
    for ico, s in soucty_roku[posledni].items():
        info = ciselnik.get(ico)
        if not info or DRUH_OBEC not in info["druhy"]:
            continue
        if s["dane"] + s["nedane"] + s["kapitalove"] < PRAH_HALERE:
            continue
        radek = {"ico": ico, "nazev": kratky_nazev(info["nazev"]), "roky": roky}
        for pole in POLE:
            radek[pole] = [kc(soucty_roku[r][ico][pole]) if ico in soucty_roku[r] else None for r in roky]
        obce.append(radek)
    return sorted(obce, key=lambda o: o["ico"])


def chybejici(vytah: list[dict], koren: Path, soucty_posledni: dict[str, dict[str, int]],
              ciselnik: dict[str, dict]) -> list[dict]:
    """Obce z `raw/vydaje_obci/obce.json`, které ve výtahu nejsou, s důvodem."""
    cesta = koren / "raw" / "vydaje_obci" / "obce.json"
    if not cesta.exists():
        return []
    mame = {o["ico"] for o in vytah}
    vysledek = []
    for o in json.loads(cesta.read_text(encoding="utf-8")).get("obce", []):
        if o["ico"] in mame:
            continue
        s = soucty_posledni.get(o["ico"])
        if s is None:
            duvod = "ve výkazu posledního roku nemá žádné příjmy"
        elif DRUH_OBEC not in ciselnik.get(o["ico"], {"druhy": set()})["druhy"]:
            duvod = "číselník ji nevede jako obec"
        else:
            souhrn = s["dane"] + s["nedane"] + s["kapitalove"]
            duvod = f"příjmy tříd 1 až 3 {kc(souhrn):,} Kč jsou pod hranicí {PRAH_KC:,} Kč".replace(",", " ")
        vysledek.append({"ico": o["ico"], "nazev": o["nazev"], "duvod": duvod})
    return vysledek


def stahni(koren: Path, roky=None, ziskej_zip=ziskej, ziskej_ciselnik=ziskej, dnes: date | None = None,
           kontrola=True) -> list[str]:
    """Stáhne a uloží výtah; vrací upozornění (prázdný = v pořádku). Při chybě se nic neuloží."""
    dnes = dnes or date.today()
    roky = sorted(roky or ROKY)
    adresy = url_vykazu(koren)
    cil = koren / "raw" / "prijmy_obci"
    try:
        chybi = [r for r in roky if r not in adresy]
        if chybi:
            raise ChybaPrijmu(f"v raw/vydaje_obci/manifest.json nejsou adresy výkazů pro roky {chybi}")
        soucty_roku, zaznamy = {}, {}
        for rok in roky:
            obsah = ziskej_zip(adresy[rok])
            soucty_roku[rok] = secti_rok(obsah, rok)
            zaznamy[str(rok)] = {"url": adresy[rok], "sha256_zip": hashlib.sha256(obsah).hexdigest(),
                                 "bytes_zip": len(obsah), "jednotek_s_prijmy": len(soucty_roku[rok])}
        if kontrola:
            zkontroluj_trebon(soucty_roku)
        obsah_ciselniku = ziskej_ciselnik(CISELNIK_URL)
        ciselnik = nacti_ciselnik(obsah_ciselniku)
    except ChybaPrijmu as e:
        return [str(e)]
    vytah = sestav_vytah(soucty_roku, ciselnik, roky)
    if not vytah:
        return ["výtah je prázdný, nic se neukládá"]
    chybi_obce = chybejici(vytah, koren, soucty_roku[roky[-1]], ciselnik)
    cil.mkdir(parents=True, exist_ok=True)
    data = {"roky": roky, "prah_kc": PRAH_KC, "jednotka": "Kč (celé, zaokrouhleno z haléřů)",
            "pole": {"dane": "třída 1", "nedane": "třída 2", "kapitalove": "třída 3", "transfery": "třída 4",
                     "pronajem": "podseskupení 213 (ve třídě 2)", "prevody_fondy": "podseskupení 413 (ve třídě 4)",
                     "transfery_bezne": "neinvestiční přijaté transfery: položky 41xx bez podseskupení 413",
                     "transfery_kapitalove": "investiční přijaté transfery: položky 42xx"},
            "obci": len(vytah), "obce": vytah}
    radky = ",\n".join("  " + json.dumps(o, ensure_ascii=False, separators=(",", ":")) for o in vytah)
    hlavicka = json.dumps({k: v for k, v in data.items() if k != "obce"}, ensure_ascii=False, indent=1)[:-2]
    (cil / "obce.json").write_text(f'{hlavicka},\n "obce": [\n{radky}\n ]\n}}\n', encoding="utf-8")
    manifest_cesta = cil / "manifest.json"
    puvodni = json.loads(manifest_cesta.read_text(encoding="utf-8")) if manifest_cesta.exists() else {}
    manifest = {"vykazy": zaznamy,
                "ciselnik": {"url": CISELNIK_URL, "sha256": hashlib.sha256(obsah_ciselniku).hexdigest(),
                             "bytes": len(obsah_ciselniku)},
                "chybi_z_vydaju_obci": chybi_obce}
    manifest["stazeno"] = puvodni.get("stazeno", dnes.isoformat()) \
        if {k: v for k, v in puvodni.items() if k != "stazeno"} == manifest else dnes.isoformat()
    manifest_cesta.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return []


def main(argv: list[str]) -> int:
    koren = Path(__file__).resolve().parent.parent.parent
    chyby = stahni(koren, [int(a) for a in argv] or None)
    for c in chyby:
        print("CHYBA:", c, file=sys.stderr)
    return 1 if chyby else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
