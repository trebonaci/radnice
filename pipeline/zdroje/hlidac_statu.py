"""Hlídač státu: text naskenovaných příloh smluv (OCR) jako náhrada za chybějící textovou vrstvu PDF.

Registr smluv dává přílohy jen jako PDF; asi polovina příloh smluv na stavbu a projekty je sken bez textu
(`pdftotext` vrátí prázdné strany), takže z nich `prilohy_smluv` nezíská termín dokončení, předmět dodatku
ani stupeň projektové dokumentace. Hlídač státu přílohy registru smluv převádí na text (OCR) a vrací ho
v API: `GET https://api.hlidacstatu.cz/api/v2/smlouvy/<idVerze>` → `Prilohy[].PlainTextContent`
(id záznamu Hlídače = id verze z registru smluv, tj. číslo v `https://smlouvy.gov.cz/smlouva/<id>`).

Postup (`python -m pipeline.zdroje.hlidac_statu`, krok v `beh.yml` po přílohách smluv):
1. v `raw/smlouvy/terminy.json` najde soubory bez textu (`bez_textu: true`, u starších záznamů PDF se
   stranami a bez jediného úryvku) a ještě nezkoušené (`ocr` chybí),
2. stáhne detail smlouvy z Hlídače, přílohu spáruje podle čísla souboru v odkazu registru (`/soubor/<n>/`),
   náhradně podle SHA-256 nebo názvu souboru,
3. z textu vybere **jen úryvky** stejnými pravidly jako `prilohy_smluv` (bez osobních údajů) a uloží je
   k souboru spolu se značkou `ocr` (zdroj, odkaz na Hlídače, datum, stav).

Strana: když je text OCR rozdělený na strany znakem \\f nebo má PDF jen jednu stranu, úryvek má číslo strany
(odkaz `#page=N`). Jinak (16. 12. 2026 u všech vícestránkových skenů) má `strana: null` a stav `ok_bez_stran`;
citace pak odkazuje na detail smlouvy u Hlídače státu (rozhodnutí Ondřeje 16. 12. 2026, `odkaz_uryvku`).

Token: proměnná prostředí `HLIDAC_STATU_TOKEN` (GitHub Secret). Nikdy se nevypisuje ani neukládá.
Bez tokenu krok nic nedělá a skončí úspěšně.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path
from typing import Callable
from urllib.parse import unquote

from pipeline.zdroje.prilohy_smluv import (MAX_URYVKU_DODATKU, MAX_URYVKU_STUPNE, MIN_ZNAKU, RE_KLIC_DODATKU,
                                           RE_KLIC_STUPNE, uryvky)
from pipeline.zdroje.zapisy_mesta import ChybaZdroje

KOREN = Path(__file__).resolve().parents[2]
API = "https://api.hlidacstatu.cz/api/v2/smlouvy/"
WEB = "https://www.hlidacstatu.cz/Detail/"
USER_AGENT = "trebonaci-radnice/0.1 (+https://github.com/trebonaci/radnice; obcansky prehled)"
MAX_SMLUV = 30            # detailů smluv za běh
PAUZA = 1.0               # s mezi dotazy (šetrnost k API)
RE_ID = re.compile(r"smlouvy\.gov\.cz/smlouva/(\d+)")
RE_SOUBOR = re.compile(r"/soubor/(\d+)(?:/|$)")
ANONYMIZOVANO = "anonymizovano serverem"


def ziskej_detail(id_verze: str, token: str | None = None) -> dict | None:
    """Detail smlouvy z API Hlídače státu; None = Hlídač smlouvu nezná (404)."""
    token = token if token is not None else os.environ.get("HLIDAC_STATU_TOKEN", "")
    pozadavek = urllib.request.Request(API + id_verze, headers={
        "Authorization": "Token " + token, "User-Agent": USER_AGENT, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(pozadavek, timeout=120) as odpoved:
            return json.loads(odpoved.read())
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        if e.code in (401, 403):
            # bez textu odpovědi a hlaviček: nesmí se dostat do logu nic z požadavku
            raise ChybaZdroje(f"Hlídač státu odmítl přístup (HTTP {e.code}) – zkontrolovat secret HLIDAC_STATU_TOKEN")
        raise ChybaZdroje(f"Hlídač státu {id_verze}: HTTP {e.code}") from None
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
        raise ChybaZdroje(f"Hlídač státu {id_verze}: {type(e).__name__}") from None


def _pole(d: dict, nazev: str):
    """Hodnota pole bez ohledu na velikost písmen (API vrací PascalCase i camelCase)."""
    if not isinstance(d, dict):
        return None
    nazev = nazev.lower()
    return next((v for k, v in d.items() if k.lower() == nazev), None)


def _cislo_souboru(url: str) -> str | None:
    m = RE_SOUBOR.search(url or "")
    return m.group(1) if m else None


def _nazev_souboru(url: str) -> str:
    return unquote((url or "").rstrip("/").rsplit("/", 1)[-1]).strip().lower()


def najdi_prilohu(detail: dict, soubor: dict) -> dict | None:
    """Příloha z detailu Hlídače, která odpovídá souboru z registru (číslo souboru → SHA-256 → název)."""
    prilohy = [p for p in _pole(detail, "Prilohy") or [] if isinstance(p, dict)]
    cislo = _cislo_souboru(soubor.get("url"))
    if cislo:
        for p in prilohy:
            if _cislo_souboru(_pole(p, "odkaz")) == cislo:
                return p
    sha = (soubor.get("sha256") or "").lower()
    if sha:
        for p in prilohy:
            h = _pole(p, "hash")
            hodnota = (_pole(h, "Value") if isinstance(h, dict) else h) or ""
            if str(hodnota).lower() == sha:
                return p
    nazev = _nazev_souboru(soubor.get("url"))
    for p in prilohy:
        if nazev and (_pole(p, "nazevSouboru") or "").strip().lower() == nazev:
            return p
    return None


def strany_textu(text: str, stran_pdf: int) -> list[str] | None:
    """Text po stranách, nebo None, když stranu nejde určit jistě."""
    casti = text.split("\f")
    if casti and not casti[-1].strip():
        casti.pop()
    if len(casti) > 1:
        return casti
    if stran_pdf == 1 and casti:
        return casti
    return None


def je_kandidat(soubor: dict) -> bool:
    if (soubor.get("ocr") or {}).get("stav") == "bez_stran":
        return True                        # zpracováno před 16. 12. 2026, kdy se text bez stran neukládal
    if "ocr" in soubor or soubor.get("preskoceno") or not soubor.get("stran"):
        return False
    if "bez_textu" in soubor:
        return bool(soubor["bez_textu"])
    # záznam stažený před zavedením značky bez_textu: PDF bez jediného úryvku může být sken
    return not any(soubor.get(k) for k in ("uryvky", "uryvky_dodatku", "uryvky_stupne"))


def dopln(koren: Path = KOREN, nacti: Callable[[str], dict | None] = ziskej_detail, dnes: date | None = None,
          max_smluv: int = MAX_SMLUV, pauza: float = PAUZA) -> tuple[dict, list[str]]:
    """Doplní úryvky z OCR Hlídače státu do `raw/smlouvy/terminy.json`. Vrací (počty podle stavu, chyby)."""
    cil = koren / "raw" / "smlouvy" / "terminy.json"
    if not cil.exists():
        return {}, []
    ulozeno = json.loads(cil.read_text(encoding="utf-8"))
    dnes_s = (dnes or date.today()).isoformat()
    pocty: dict[str, int] = {}
    chyby: list[str] = []
    dotazu = 0
    for zid, zaznam in sorted(ulozeno.items()):
        soubory = [s for s in zaznam.get("soubory") or [] if je_kandidat(s)]
        m = RE_ID.search(zaznam.get("url") or "")
        if not soubory or not m:
            continue
        if dotazu >= max_smluv:
            break
        if dotazu and pauza:
            time.sleep(pauza)
        dotazu += 1
        try:
            detail = nacti(m.group(1))
        except ChybaZdroje as e:
            chyby.append(f"{zid}: {e}")
            if "odmítl přístup" in str(e):
                break                      # neplatný token: další dotazy nemají smysl
            continue
        for s in soubory:
            stav = _dopln_soubor(s, zaznam, detail)
            s["ocr"] = {"zdroj": "Hlídač státu", "url": WEB + m.group(1), "stazeno": dnes_s, "stav": stav}
            pocty[stav] = pocty.get(stav, 0) + 1
    if pocty:
        cil.write_text(json.dumps(dict(sorted(ulozeno.items())), ensure_ascii=False, indent=1) + "\n",
                       encoding="utf-8")
    return pocty, chyby


def _dopln_soubor(s: dict, zaznam: dict, detail: dict | None) -> str:
    if detail is None:
        return "nenalezeno"
    p = najdi_prilohu(detail, s)
    if p is None:
        return "priloha_nenalezena"
    text = _pole(p, "PlainTextContent") or ""
    if ANONYMIZOVANO in text or len("".join(text.split())) < MIN_ZNAKU:
        return "bez_textu"
    strany = strany_textu(text, s.get("stran") or 0)
    bez_stran = strany is None

    def vyber(klic=None):
        u = uryvky([text] if bez_stran else strany, *([klic] if klic else []))
        return [x | {"strana": None} for x in u] if bez_stran else u
    s["uryvky"] = vyber()
    if zaznam.get("uryvky_dodatku"):
        s["uryvky_dodatku"] = vyber(RE_KLIC_DODATKU)[:MAX_URYVKU_DODATKU]
    if zaznam.get("uryvky_stupne"):
        s["uryvky_stupne"] = vyber(RE_KLIC_STUPNE)[:MAX_URYVKU_STUPNE]
    return "ok_bez_stran" if bez_stran else "ok"


def main() -> int:
    if not os.environ.get("HLIDAC_STATU_TOKEN"):
        print("Hlídač státu: token HLIDAC_STATU_TOKEN není nastaven, krok se přeskakuje")
        return 0
    pocty, chyby = dopln()
    print("Hlídač státu (OCR příloh): " + (", ".join(f"{k} {v}" for k, v in sorted(pocty.items())) or "nic nového"))
    for c in chyby:
        print("CHYBA", c, file=sys.stderr)
    return 1 if chyby else 0


if __name__ == "__main__":
    sys.exit(main())
