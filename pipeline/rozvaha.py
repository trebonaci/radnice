"""Majetek, peníze na účtech a dluh města z rozvahy → `data/majetek.json` (#456).

Zdroj: `raw/rozvaha/RRRR.csv` (jen řádky města z prosincové rozvahy Monitoru státní pokladny, stahuje
`pipeline/zdroje/rozvaha.py`). Bez AI, čísla se opisují z výkazu a sčítá je kód.

Za rok jeden záznam. Každá částka nese číslo účtu, rok, stranu rozvahy (aktiva / pasiva), položku výkazu
a sloupec výkazu (`ZU_AONET` = netto, `ZU_AOBTTO` = brutto). Řádek, který výkaz neobsahuje, je `hodnota: null`
(ne nula); nula je jen tam, kde ji výkaz sám uvádí. Součet je `null`, když chybí kterýkoli řádek, ze kterého
se skládá. Částky tohoto výkazu jsou zůstatky k 31. 12., nesčítají se s rozpočtem, smlouvami ani platbami.
"""
from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

from pipeline.zdroje.rozvaha import ICO, rozloz_radky

STAVBY, POZEMKY, NEDOKONCENY = "021", "031", "042"
UCTY_PENIZE = ("231", "236", "241", "244", "245")
UCTY_DLUH = ("281", "283", "289", "322", "326", "362", "451", "452", "453", "456", "457")
SLOUPEC = {"netto": "ZU_AONET (netto)", "brutto": "ZU_AOBTTO (brutto)"}
DRUH = "zustatek_rozvahy"


def strana(polozka: str) -> str:
    """A., B. a AKTIVA patří na stranu aktiv, C., D. a PASIVA na stranu pasiv."""
    prvni = polozka[:1]
    if prvni in "AB":
        return "aktiva"
    if prvni in "CD":
        return "pasiva"
    raise ValueError(f"neznámá položka výkazu {polozka!r}")


def _radek(radky: list[dict], str_: str, ucet: str, polozka: str | None = None) -> dict | None:
    nalezene = [r for r in radky if r["ucet"] == ucet and strana(r["polozka"]) == str_
                and (polozka is None or r["polozka"] == polozka)]
    if len(nalezene) > 1:
        raise ValueError(f"účet {ucet} je na straně {str_} víckrát: {[r['polozka'] for r in nalezene]}")
    return nalezene[0] if nalezene else None


def castka(rok: int, str_: str, ucet: str, radek: dict | None, sloupec: str = "netto",
           polozka_ocekavana: str | None = None) -> dict:
    """Jedna částka s původem; chybějící řádek = `hodnota: None` s poznámkou."""
    z = {"hodnota": None, "mena": "Kč", "s_dph": None, "druh": DRUH, "rok": rok, "k_datu": f"{rok}-12-31",
         "ucet": ucet, "strana": str_, "polozka_vykazu": polozka_ocekavana, "sloupec": SLOUPEC[sloupec]}
    if radek is None:
        z["poznamka"] = "Výkaz tento řádek neobsahuje; hodnotu neznáme (není to nula)."
        return z
    z["hodnota"] = radek[sloupec]
    z["polozka_vykazu"] = radek["polozka"]
    return z


def soucet(casti: list[dict]) -> tuple[float | None, str | None]:
    """Součet částek; když některá chybí, součet je `None` a vrací se důvod."""
    chybi = [c["ucet"] for c in casti if c["hodnota"] is None]
    if chybi:
        return None, f"Součet nelze spočítat, ve výkazu chybí účty: {', '.join(chybi)}."
    return float(sum(Decimal(str(c["hodnota"])) for c in casti)), None


def sestav_rok(rok: int, radky: list[dict], zdroj: dict) -> dict:
    """Záznam roku z řádků města (výstup `rozloz_radky`)."""
    aktiva = next((r for r in radky if r["polozka"] == "AKTIVA" and r["ucet"] == "-"), None)
    poznamky = []

    def ucet(str_: str, cislo_uctu: str, sloupec: str = "netto") -> dict:
        return castka(rok, str_, cislo_uctu, _radek(radky, str_, cislo_uctu), sloupec)

    def skupina(ucty: tuple[str, ...]) -> dict:
        casti = [ucet("aktiva" if ucty is UCTY_PENIZE else "pasiva", u) for u in ucty]
        hodnota, duvod = soucet(casti)
        if duvod:
            poznamky.append(duvod)
        return {"soucet": {"hodnota": hodnota, "mena": "Kč", "s_dph": None, "druh": DRUH, "rok": rok,
                           "k_datu": f"{rok}-12-31", "ucty": list(ucty), "sloupec": SLOUPEC["netto"],
                           "vypocet": "součet částek v poli `ucty` (počítá kód)"},
                "ucty": casti}

    stavby = {"netto": ucet("aktiva", STAVBY), "brutto": ucet("aktiva", STAVBY, "brutto")}
    return {
        "id": f"majetek-{rok}",
        "rok": rok,
        "k_datu": f"{rok}-12-31",
        "ico": ICO,
        "aktiva_celkem": castka(rok, "aktiva", "-", aktiva, polozka_ocekavana="AKTIVA"),
        "stavby": stavby,
        "pozemky": {"netto": ucet("aktiva", POZEMKY)},
        "nedokonceny_majetek": {"netto": ucet("aktiva", NEDOKONCENY)},
        "penize_na_uctech": skupina(UCTY_PENIZE),
        "dluh": skupina(UCTY_DLUH),
        "poznamky": poznamky,
        "zdroj": zdroj,
        "jistota": "dolozeno",
        "overeni": "dolozeno",
    }


def nacti_radky(text: str) -> list[dict]:
    """Řádky města z `raw/rozvaha/RRRR.csv` (záhlaví + řádky) jako slovníky."""
    hlavicka, _, zbytek = text.partition("\n")
    return rozloz_radky(hlavicka, [r for r in zbytek.splitlines() if r.strip()])


def nacti(koren: Path) -> tuple[list[dict], list[str]]:
    """(záznamy po letech, chyby); bez staženého zdroje je výstup prázdný."""
    cesta = koren / "raw" / "rozvaha" / "manifest.json"
    if not cesta.exists():
        return [], []
    manifest = json.loads(cesta.read_text(encoding="utf-8"))
    vysledek, chyby = [], []
    for klic in sorted(manifest):
        m = manifest[klic]
        rok = int(m["rok"])
        try:
            radky = nacti_radky((koren / m["soubor"]).read_text(encoding="utf-8"))
            if len(radky) != m["radku_mesta"]:
                raise ValueError(f"řádků {len(radky)}, manifest {m['radku_mesta']}")
            zdroj = {"nazev": f"Monitor státní pokladny, Rozvaha, období 12/{rok}", "url": m["url"],
                     "sada": m["sada"], "sha256_zip": m["sha256_zip"], "stazeno": m["stazeno"],
                     "soubor": m["soubor"]}
            vysledek.append(sestav_rok(rok, radky, zdroj))
        except Exception as e:  # ChybaRozvahy, ValueError i OSError: jeden rok nesmí shodit ostatní
            chyby.append(f"majetek {rok}: {e}")
    return vysledek, chyby


def _castky(z: dict):
    yield z["aktiva_celkem"]
    for k in ("stavby", "pozemky", "nedokonceny_majetek"):
        yield from z[k].values()
    for k in ("penize_na_uctech", "dluh"):
        yield from z[k]["ucty"]


def zkontroluj(majetek: list[dict]) -> list[str]:
    """Součty = součet částek, každá částka má původ, hodnota `None` jen s poznámkou."""
    chyby = []
    roky = [z["rok"] for z in majetek]
    if len(set(roky)) != len(roky):
        chyby.append("majetek: rok je víckrát")
    for z in majetek:
        for c in _castky(z):
            for pole in ("ucet", "rok", "strana", "sloupec"):
                if c.get(pole) in (None, ""):
                    chyby.append(f"majetek {z['rok']}: částce účtu {c.get('ucet')} chybí {pole}")
            if c["rok"] != z["rok"]:
                chyby.append(f"majetek {z['rok']}: částka účtu {c['ucet']} je z roku {c['rok']}")
            if c["hodnota"] is None and not c.get("poznamka"):
                chyby.append(f"majetek {z['rok']}: chybějící hodnota účtu {c['ucet']} bez poznámky")
        for k in ("penize_na_uctech", "dluh"):
            skup = z[k]
            ocekavano, _ = soucet(skup["ucty"])
            if ocekavano != skup["soucet"]["hodnota"]:
                chyby.append(f"majetek {z['rok']}: součet {k} {skup['soucet']['hodnota']} ≠ {ocekavano}")
    return chyby
