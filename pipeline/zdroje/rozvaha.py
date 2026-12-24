"""Rozvaha města z Monitoru státní pokladny → `raw/rozvaha/` (#456).

Jednou ročně (po uzávěrce roku) se stáhne prosincová rozvaha všech účetních jednotek
(`Rozvaha/RRRR_12_Data_CSUIS_ROZV`), z ní se uloží jen řádky města (IČO 00247618) a manifest.
ZIP se nekomituje. Odkaz na soubor se čte z katalogu (pole `distribuce`), ne z pevné adresy.

Spuštění (např. v lednu po roce, který má být doplněn):
    python -m pipeline.zdroje.rozvaha            # roky 2021 až loňský
    python -m pipeline.zdroje.rozvaha 2025       # jen jeden rok

Sloupce se hledají podle hlavičky (`NAZVY_SLOUPCU`), ne podle pořadí. Kontroly: období souboru = RRRR012,
stejné záhlaví ve všech částech, řádky města mají jedinou účetní jednotku, nejsou dvojité a rozvaha je
vyrovnaná (AKTIVA netto = PASIVA netto) a soubor obsahuje aspoň `MIN_JEDNOTEK` účetních jednotek.
"""
from __future__ import annotations

import hashlib
import io
import json
import sys
import urllib.error
import urllib.request
import zipfile
from datetime import date
from pathlib import Path

ICO = "00247618"
KATALOG = "https://monitor.statnipokladna.gov.cz/api/opendata/monitor"
SADA = "Rozvaha/{rok}_12_Data_CSUIS_ROZV"
PRVNI_ROK = 2021
MIN_JEDNOTEK = 5000        # úplnost: v souboru je kolem 6 000 účetních jednotek
MIN_RADKU_MESTA = 100      # město má v rozvaze 152 řádků
USER_AGENT = "radnice-trebon/1.0 (otevrena data)"
# jméno sloupce v hlavičce („ZC_ICO:ZC_ICO“ → před dvojtečkou) → klíč řádku
NAZVY_SLOUPCU = {
    "ZC_VYKAZ": "vykaz", "0FISCPER": "obdobi", "ZC_UCJED": "ucjed", "ZC_ICO": "ico",
    "ZC_POLVYK": "polozka", "ZSYN_UCET": "ucet",
    "ZU_AOBTTO": "brutto", "ZU_AOKORR": "korekce", "ZU_AONET": "netto", "ZU_MONET": "minule_netto",
}
POVINNE = set(NAZVY_SLOUPCU.values())


class ChybaRozvahy(Exception):
    pass


def ziskej(url: str, timeout: int = 600) -> bytes:
    pozadavek = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(pozadavek, timeout=timeout) as odpoved:
            return odpoved.read()
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ChybaRozvahy(f"{url}: {e}") from e


def url_souboru(rok: int, ziskej_json=None) -> tuple[str, str]:
    """(URL datové sady v katalogu, URL ZIP) – odkaz z pole `distribuce`, nehádá se."""
    ziskej_json = ziskej_json or (lambda u: json.loads(ziskej(u, 120).decode("utf-8")))
    iri = f"{KATALOG}/{SADA.format(rok=rok)}"
    sada = ziskej_json(iri)
    for d in sada.get("distribuce", []):
        url = d.get("soubor_ke_stažení")
        if url and url.endswith(".zip") and "csv" in (d.get("iri") or "").rsplit("/", 1)[-1]:
            return iri, url
    raise ChybaRozvahy(f"{iri}: v poli distribuce není CSV (ZIP) ke stažení")


def cislo(text: str) -> float:
    """Monitor píše „123.45 “ a záporné číslo se znaménkem na konci („123.45-“)."""
    t = text.strip()
    zaporne = t.endswith("-")
    t = t.rstrip("-").strip()
    if not t:
        raise ChybaRozvahy("prázdná částka")
    try:
        v = float(t)
    except ValueError as e:
        raise ChybaRozvahy(f"částka {text!r} není číslo") from e
    return -v if zaporne else v


def sloupce(hlavicka: str) -> dict[str, int]:
    nazvy = [s.split(":")[0].strip() for s in hlavicka.lstrip("﻿").strip().split(";")]
    index = {NAZVY_SLOUPCU[n]: i for i, n in enumerate(nazvy) if n in NAZVY_SLOUPCU}
    chybi = POVINNE - set(index)
    if chybi:
        raise ChybaRozvahy(f"v hlavičce chybí sloupce: {sorted(chybi)}; je: {nazvy}")
    return index


def vyber_radky(zip_obsah: bytes, rok: int, ico: str = ICO) -> tuple[str, list[str], int]:
    """Z ZIPu vybere řádky města: (záhlaví, řádky, počet účetních jednotek v souboru)."""
    try:
        z = zipfile.ZipFile(io.BytesIO(zip_obsah))
    except zipfile.BadZipFile as e:
        raise ChybaRozvahy(f"rozvaha {rok}: soubor není ZIP") from e
    casti = sorted(n for n in z.namelist() if n.upper().startswith("ROZV1_") or n.upper().startswith("ROZV2_"))
    if not casti:
        raise ChybaRozvahy(f"rozvaha {rok}: ZIP neobsahuje soubory ROZV*_ ({z.namelist()})")
    obdobi_ocekavane = f"{rok}012"
    hlavicka = None
    radky: list[str] = []
    jednotky: set[str] = set()
    for nazev in casti:
        with io.TextIOWrapper(z.open(nazev), encoding="utf-8-sig", newline="") as f:
            h = f.readline().rstrip("\r\n")
            if hlavicka is None:
                hlavicka = h
                idx = sloupce(h)
            elif h != hlavicka:
                raise ChybaRozvahy(f"rozvaha {rok}: části ZIPu mají různé záhlaví ({nazev})")
            pocet_radku = 0
            zaverecny = None
            for r in f:
                r = r.rstrip("\r\n")
                if not r:
                    continue
                p = r.split(";")
                if len(p) < len(idx):
                    raise ChybaRozvahy(f"rozvaha {rok}: krátký řádek v {nazev}: {r[:80]!r}")
                if p[idx["vykaz"]] == "ZZZ":      # závěrečný řádek: v posledním sloupci počet datových řádků
                    zaverecny = cislo(p[idx["minule_netto"]])
                    continue
                pocet_radku += 1
                if p[idx["obdobi"]] != obdobi_ocekavane:
                    raise ChybaRozvahy(f"rozvaha {rok}: období {p[idx['obdobi']]!r} místo {obdobi_ocekavane!r}")
                jednotky.add(p[idx["ucjed"]])
                if p[idx["ico"]] == ico:
                    radky.append(r)
            if zaverecny is None or int(zaverecny) != pocet_radku:
                raise ChybaRozvahy(f"rozvaha {rok}: {nazev} je neúplný (řádků {pocet_radku}, závěrečný řádek {zaverecny})")
    if len(jednotky) < MIN_JEDNOTEK:
        raise ChybaRozvahy(f"rozvaha {rok}: soubor je neúplný ({len(jednotky)} účetních jednotek, čekáme ≥ {MIN_JEDNOTEK})")
    if len(radky) < MIN_RADKU_MESTA:
        raise ChybaRozvahy(f"rozvaha {rok}: pro IČO {ico} jen {len(radky)} řádků (čekáme ≥ {MIN_RADKU_MESTA})")
    return hlavicka, radky, len(jednotky)


def rozloz_radky(hlavicka: str, radky: list[str]) -> list[dict]:
    """Řádky města jako slovníky; kontroluje jedinou účetní jednotku, duplicity a vyrovnanost."""
    idx = sloupce(hlavicka)
    vysledek = []
    videno = set()
    for r in radky:
        p = r.split(";")
        z = {k: p[i].strip() for k, i in idx.items()}
        klic = (z["polozka"], z["ucet"])
        if klic in videno:
            raise ChybaRozvahy(f"dvojitý řádek rozvahy {klic}")
        videno.add(klic)
        for k in ("brutto", "korekce", "netto", "minule_netto"):
            z[k] = cislo(z[k])
        vysledek.append(z)
    if len({z["ucjed"] for z in vysledek}) != 1:
        raise ChybaRozvahy("řádky IČO patří víc účetním jednotkám")
    podle = {z["polozka"]: z for z in vysledek if z["ucet"] == "-"}
    if "AKTIVA" not in podle or "PASIVA" not in podle:
        raise ChybaRozvahy("chybí řádek AKTIVA nebo PASIVA")
    if abs(podle["AKTIVA"]["netto"] - podle["PASIVA"]["netto"]) > 0.005:
        raise ChybaRozvahy("rozvaha není vyrovnaná: AKTIVA netto ≠ PASIVA netto")
    return vysledek


def stahni(koren: Path, roky=None, ziskej_zip=ziskej, ziskej_json=None, dnes: date | None = None) -> list[str]:
    """Stáhne a uloží řádky města; vrací upozornění (prázdný = v pořádku). Chyba roku nezastaví ostatní."""
    dnes = dnes or date.today()
    roky = list(roky) if roky else list(range(PRVNI_ROK, dnes.year))
    cil = koren / "raw" / "rozvaha"
    manifest_cesta = cil / "manifest.json"
    manifest = json.loads(manifest_cesta.read_text(encoding="utf-8")) if manifest_cesta.exists() else {}
    upozorneni = []
    for rok in roky:
        try:
            iri, url = url_souboru(rok, ziskej_json)
            obsah = ziskej_zip(url)
            hlavicka, radky, pocet = vyber_radky(obsah, rok)
            rozloz_radky(hlavicka, radky)
        except ChybaRozvahy as e:
            upozorneni.append(str(e) if str(e).startswith(f"rozvaha {rok}") else f"rozvaha {rok}: {e}")
            continue
        text = hlavicka + "\n" + "\n".join(radky) + "\n"
        cil.mkdir(parents=True, exist_ok=True)
        soubor = cil / f"{rok}.csv"
        if not soubor.exists() or soubor.read_text(encoding="utf-8") != text:
            soubor.write_text(text, encoding="utf-8")
        zaznam = {"rok": rok, "sada": iri, "url": url, "sha256_zip": hashlib.sha256(obsah).hexdigest(),
                  "bytes_zip": len(obsah), "soubor": f"raw/rozvaha/{rok}.csv", "radku_mesta": len(radky),
                  "ucetnich_jednotek_v_souboru": pocet, "ico": ICO}
        puvodni = manifest.get(str(rok))
        zaznam["stazeno"] = (puvodni or {}).get("stazeno", dnes.isoformat()) \
            if puvodni and {k: v for k, v in puvodni.items() if k != "stazeno"} == zaznam else dnes.isoformat()
        manifest[str(rok)] = zaznam
    if manifest:
        cil.mkdir(parents=True, exist_ok=True)
        manifest_cesta.write_text(json.dumps(dict(sorted(manifest.items())), ensure_ascii=False, indent=2) + "\n",
                                  encoding="utf-8")
    return upozorneni


def main(argv: list[str]) -> int:
    koren = Path(__file__).resolve().parent.parent.parent
    roky = [int(a) for a in argv] or None
    chyby = stahni(koren, roky)
    for c in chyby:
        print("CHYBA:", c, file=sys.stderr)
    return 1 if chyby else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
