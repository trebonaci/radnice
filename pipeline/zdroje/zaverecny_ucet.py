"""Závěrečný účet města (PDF, dokument A) → vybrané strany o nájmu lázní v `raw/zaverecny_ucet/` (#470).

Uloží se jen strany s nájmem Slatinných lázní (pevná a pohyblivá složka, movité věci) a s tvorbou
Lázeňského investičního fondu. Strana, na které je jméno soukromé osoby, se neukládá (hlásí se jako
upozornění). PDF se necommituje, v `manifest.json` zůstane URL, sha256 a čísla uložených stran.
Spuštění ručně jednou ročně: `python -m pipeline.zdroje.zaverecny_ucet`.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import sys
from datetime import date
from pathlib import Path

from pipeline.zdroje.zapisy_mesta import ChybaZdroje, extrahuj_pdftotext, ziskej_url

STRANKA = ("https://www.mesto-trebon.cz/cz/mestsky-urad-trebon/organizacni-struktura/"
           "odbor-financni-a-majetkovy/prehled-hospodareni1/zaverecny-ucet-2025.html")
DOKUMENTY = {
    2025: "https://www.mesto-trebon.cz/uploads/_mestsky-urad/financni/prehledy-hospodareni-mesta/2025/"
          "Z%C3%A1v%C4%9Bre%C4%8Dn%C3%BD%20%C3%BA%C4%8Det%20m%C4%9Bsta%20T%C5%99ebon%C4%9B%20"
          "za%20rok%202025%20(A).pdf",
}
# Strana se uloží, když obsahuje některý z těchto řádků.
ZNACKY = (
    re.compile(r"Pronájem - nebytové prostory Slatinné lázně Třeboň\s+[\d ,]+\s+[\d ,]+\s+90 160 823,00"),
    re.compile(r"Nájem Slatinné lázně Třeboň - pohyblivá složka"),
    re.compile(r"Příjmy z pronájmu movitých věcí \(lavičky - Slatinné lázně\)"),
    re.compile(r"Tvorba Lázeňského investičního fondu činila"),
)
MIN_ZNAKU = 500
RE_OSOBA = re.compile(r"\b[Pp]an(?:u|em|a)?\s+[A-ZÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ]|\b[Pp]aní\s+[A-ZÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ]"
                      r"|\b[Pp]aní\b|\bpozůstalost")


def _krestni(koren: Path) -> set[str]:
    cesta = koren / "config" / "krestni_jmena.txt"
    if not cesta.exists():
        return set()
    return {w for r in cesta.read_text(encoding="utf-8").splitlines() if not r.startswith("#") for w in r.split()}


def ma_jmeno_osoby(text: str, krestni: set[str]) -> bool:
    """Hrubá pojistka: oslovení „pan/paní + jméno“ nebo křestní jméno těsně před velkým slovem."""
    if RE_OSOBA.search(text) or re.search(r"Cizí vstupné\s+[A-ZÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ][a-záčďéěíňóřšťúůýž]", text):
        return True
    return any(a in krestni and b[:1].isupper() and b not in krestni
               for a, b in re.findall(r"\b([A-ZÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ]\w+)\s+([A-ZÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ]\w+)\b", text)
               if re.fullmatch(r"\w+", b) and b.endswith(("ová", "ek", "ský", "ská", "ý", "ů", "ák")))


RE_CIZI_VSTUPNE = re.compile(r"(Cizí vstupné)[ \t]+[A-ZÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ][a-záčďéěíňóřšťúůýž]+")


def zacerni(text: str) -> str:
    """U „cizího vstupného“ nahradí příjmení textem „[příjmení vynecháno]“ (strany 37 a 54)."""
    return RE_CIZI_VSTUPNE.sub(r"\1 [příjmení vynecháno]", text)


def vyber_strany(strany: list[str], krestni: set[str]) -> tuple[dict[int, str], list[str]]:
    vybrane, upozorneni = {}, []
    for i, s in enumerate(strany, start=1):
        if not any(z.search(s) for z in ZNACKY):
            continue
        vybrane[i] = zacerni(s)
    for i in [i for i, s in vybrane.items() if ma_jmeno_osoby(s, krestni)]:
        del vybrane[i]
        upozorneni.append(f"strana {i} neuložena: obsahuje jméno osoby")
    return vybrane, upozorneni


def stahni(koren: Path, ziskej=ziskej_url, extrahuj=extrahuj_pdftotext, dnes: date | None = None) -> list[str]:
    dnes = dnes or date.today()
    cil = koren / "raw" / "zaverecny_ucet"
    manifest_cesta = cil / "manifest.json"
    manifest = json.loads(manifest_cesta.read_text(encoding="utf-8")) if manifest_cesta.exists() else {}
    upozorneni, zmena = [], False
    krestni = _krestni(koren)
    for rok, url in DOKUMENTY.items():
        try:
            obsah = ziskej(url)
            sha = hashlib.sha256(obsah).hexdigest()
            if manifest.get(str(rok), {}).get("sha256") == sha:
                continue
            strany = extrahuj(obsah)
            if sum(len(s.strip()) for s in strany) < MIN_ZNAKU:
                raise ChybaZdroje("málo textu (sken nebo prázdný dokument)")
        except (ChybaZdroje, OSError, ValueError) as e:
            upozorneni.append(f"{rok}: {e}")
            continue
        vybrane, chyby = vyber_strany(strany, krestni)
        upozorneni += [f"{rok}: {c}" for c in chyby]
        if not vybrane:
            upozorneni.append(f"{rok}: žádná strana s nájmem lázní")
            continue
        adresar = cil / str(rok)
        try:
            if adresar.exists():
                shutil.rmtree(adresar)
            adresar.mkdir(parents=True)
            for i, text in vybrane.items():
                (adresar / f"strana-{i}.txt").write_text(text, encoding="utf-8")
        except OSError as e:
            upozorneni.append(f"{rok}: zápis selhal ({e})")
            continue
        manifest[str(rok)] = {"url": url, "stranka": STRANKA, "sha256": sha, "stran_v_dokumentu": len(strany),
                              "ulozene_strany": sorted(vybrane), "stazeno": dnes.isoformat()}
        zmena = True
    if zmena:
        cil.mkdir(parents=True, exist_ok=True)
        manifest_cesta.write_text(json.dumps(manifest, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                                  encoding="utf-8")
    return upozorneni


if __name__ == "__main__":
    chyby = stahni(Path(__file__).resolve().parents[2])
    for c in chyby:
        print("UPOZORNĚNÍ:", c)
    sys.exit(1 if chyby else 0)
