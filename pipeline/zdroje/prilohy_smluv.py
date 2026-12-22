"""Termíny ze smluv o dílo (#205): úryvky o termínu dokončení z příloh smluv v registru smluv.

Registr smluv má jen metadata; termín dokončení je v textu smlouvy (PDF přílohy). Pro smlouvy na stavbu,
které patří ke kartám investic (`data/projekty.json`: původní smlouva a dodatky části s rolí `stavba`):
1. stránka záznamu `https://smlouvy.gov.cz/smlouva/<id>` → odkazy na přílohy `/smlouva/soubor/<n>/<název>`,
2. PDF → `pdftotext -layout` po stranách,
3. uloží se **jen úryvky** kolem slov o termínu (dokončení, předání díla, doba plnění) – ne celý text
   (smlouvy obsahují jména a adresy osob, AGENTS.md: velké soubory a osobní údaje do repozitáře nepatří).

Výstup `raw/smlouvy/terminy.json`: {zdroj_id: {url, stazeno, soubory: [{url, sha256, stran, uryvky: [{strana, text}]}]}}.
Smlouva se stahuje jednou (je v souboru → přeskočí se). Nejvýš `MAX_SMLUV` za běh. Naskenované PDF bez textové
vrstvy mají `stran > 0` a žádné úryvky. Datum z úryvku čte až `pipeline/terminy.py` (testovaný kód).

Dodatky (7. 12. 2026, komentář ke každému dodatku): u dodatků z přehledu „Co se děje“ (`data/zpravy.json`) a z karet
investic se navíc ukládají `uryvky_dodatku` – úryvky kolem slov o předmětu změny („tímto dodatkem se mění…“,
„vícepráce“, „změnový list“). Z nich píše krátký komentář `pipeline/komentare_dodatku.py`. Dodatky mají vlastní
strop `MAX_DODATKU` za běh; záznam stažený dřív bez `uryvky_dodatku` se u dodatku stáhne znovu.

Spouští se z `python -m pipeline.zdroje.registr_smluv` (stejný zdroj, krok v `beh.yml` už existuje).
Z prostředí Clauda registr nejde – stahuje běh v Actions.
"""
from __future__ import annotations

import hashlib
import html
import json
import re
import sys
import time
from datetime import date
from pathlib import Path
from urllib.parse import urljoin

from pipeline.zdroje.zapisy_mesta import ChybaZdroje, extrahuj_pdftotext, ziskej_url

KOREN = Path(__file__).resolve().parents[2]
ZAKLAD = "https://smlouvy.gov.cz/smlouva/"
MAX_SMLUV = 25
MAX_DODATKU = 40
MAX_PRILOH = 4
RE_PRILOHA = re.compile(r'href="([^"]*/smlouva/soubor/\d+/[^"]+)"', re.I)
RE_KLIC = re.compile(r"term[ií]n\w*\s+(dokon[čc]en|p[řr]ed[aá]n|pln[ěe]n|proveden)|dokon[čc]it\s+(d[ií]lo|stavbu)|datum\s+dokon[čc]en|dokon[čc]en[ií]\s+(d[ií]la|stavby)|"
                     r"p[řr]edat\s+(d[ií]lo|stavbu)|doba\s+(pln[ěe]n|proveden)|lh[ůu]t\w*\s+(?:pro\s+)?(pln[ěe]n|dokon[čc]en)", re.I)
OKOLI = 600
# verze 3: ořez jmen s tituly (i za jménem a s iniciálou); verze 2: delší úryvek (dodatky: „ruší se věta … a nahrazuje se zněním …“); záznamy starší verze se stáhnou znovu
VERZE_URYVKU = 3
# předmět změny v dodatku: kde dodatek říká, co mění a proč
RE_KLIC_DODATKU = re.compile(
    r"p[řr]edm[ěe]t\w*\s+(?:tohoto\s+)?dodatk|t[ií]mto\s+dodatk|dodatk\w*\s+(?:se\s+)?(?:m[ěe]n[ií]|upravuj|dopl[ňn]uj|ru[šs][ií])|"
    r"smluvn[ií]\s+strany\s+se\s+(?:dohodly|dohodnou)|zm[ěe]nov\w*\s+list|v[ií]cepr[aá]c|m[ée]n[ěe]pr[aá]c|z\s+d[ůu]vodu", re.I)
MAX_URYVKU_DODATKU = 4
# Stupeň projektové přípravy (zásobník, 15. 12. 2026): název smlouvy často říká jen „projektová dokumentace“,
# rozsah (DVPS, DPS, povolení stavby…) je až v textu smlouvy. Úryvky čte `pipeline/zasobnik.py`.
RE_KLIC_STUPNE = re.compile(
    r"povolen[ií]\s+stavby|stavebn\w*\s+povolen|spole[čc]n\w*\s+povolen|[úu]zemn\w*\s+rozhodnut|"
    r"proveden[ií]\s+stavby|prov[aá]d[ěe]c\w*\s+(?:projekt|dokumentac)|\b(?:DVPS|DSP|DUR|DPS|DZS)\b", re.I)
MAX_URYVKU_STUPNE = 6
MAX_PRIPRAV = 25
MAX_SEKUND = 25 * 60      # rozpočet času za běh; zbytek příště. Dřív zaseklý zdroj zrušil celý běh i s hotovou prací
# méně znaků (bez mezer) v celém PDF = sken bez textové vrstvy; text pak doplní OCR z Hlídače státu
# (`pipeline/zdroje/hlidac_statu.py`)
MIN_ZNAKU = 100
RE_OSOBNI = re.compile(
    r"kontakt\w*|zastoup\w+|jedn[aá]\w*\s+jm[ée]nem|jm[ée]nem|bytem|bydli\w+|trval\w+\s+pobyt\w*|"
    r"s[ií]dlo\w*|adres\w+|e-?mail\w*|\btel(?:efon\w*)?\b\.?|\bmobil\w*|podpis\w*|za\s+(?:objednatele|zhotovitele|prod[aá]vaj[ií]c[ií]ho)|"
    r"I[ČC]O?\b|DI[ČC]\b|[\w.+-]+@[\w-]+\.\w+|\+?\d{3}\s?\d{3}\s?\d{3}\b|\b\d{3}\s?\d{2}\s+[A-ZČŘŠŽÝÁÍÉ]\w+|"
    r"datum\s+narozen\w*|r\.\s?[čc]\.|nar\.|"
    # titul + jméno: velké písmeno příjmení vyžadujeme i při re.I, jinak by se ořezával běžný text („doc. v příloze“)
    r"\b(?:Ing|Mgr|Bc|MUDr|JUDr|RNDr|PhDr|PaedDr|MVDr|ThDr|doc|prof|arch|Dr)(?:\.\s*|\s+)(?:(?:Ing|Mgr|Bc|arch)(?:\.\s*|\s+))*"
    r"(?-i:(?:[A-ZÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ]\.\s*)*[A-ZÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ][a-záčďéěíňóřšťúůýž]+)|"
    # titul za jménem: řez začíná před jménem („Karel Vzorový, Ph.D.“)
    r"(?-i:(?:[A-ZÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ]\.\s*|[A-ZÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ][a-záčďéěíňóřšťúůýž]+\s+)?[A-ZÁČĎÉĚÍŇÓŘŠŤÚŮÝŽ][a-záčďéěíňóřšťúůýž]+),?\s*(?:Ph\.?\s?D\b\.?|CSc\b\.?|DiS\b\.?|MBA\b)|"
    r"\bPh\.?\s?D\b\.?|\bCSc\b\.?|\bDiS\b\.?|\bMBA\b", re.I)


def smlouvy_ke_stazeni(projekty: list[dict]) -> list[tuple[str, str]]:
    """[(zdroj_id, url záznamu)] smluv na stavbu a jejich dodatků z karet investic."""
    vysledek = {}
    # nejdřív probíhající stavby – u nich čtenáře termín zajímá nejvíc
    poradi = {"probiha": 0, "soutezi_se": 1, "pripravuje_se": 2}
    for k in sorted(projekty, key=lambda k: poradi.get(k.get("faze"), 3)):
        for c in k.get("casti", []):
            if c.get("role") != "stavba":
                continue
            for d in [c.get("puvodni") or {}] + list(c.get("dodatky") or []):
                zid, url = d.get("zdroj_id"), d.get("url")
                if zid and zid.startswith("rs-") and url:
                    vysledek[zid] = url
    return list(vysledek.items())


RE_DODATEK = re.compile(r"dodat\w*", re.I)


def dodatky_ke_stazeni(projekty: list[dict], zpravy: list[dict]) -> list[tuple[str, str]]:
    """[(zdroj_id, url záznamu)] dodatků z přehledu „Co se děje“ (nejnovější první) a z karet investic."""
    vysledek = {}
    for z in sorted(zpravy, key=lambda z: z.get("datum") or "", reverse=True):
        if z.get("druh") != "dodatek" or not str(z.get("id", "")).startswith("zprava-rs-"):
            continue
        url = next((x["url"] for x in z.get("zdroje") or [] if "smlouvy.gov.cz/smlouva/" in (x.get("url") or "")), None)
        if url:
            vysledek[z["id"].removeprefix("zprava-")] = url
    for k in projekty:
        for c in k.get("casti", []):
            for d in c.get("dodatky") or []:
                zid, url = d.get("zdroj_id"), d.get("url")
                if zid and zid.startswith("rs-") and url:
                    vysledek.setdefault(zid, url)
    return list(vysledek.items())


def pripravy_ke_stazeni(zasobnik: list[dict]) -> list[tuple[str, str]]:
    """[(zdroj_id, url záznamu)] původních smluv na projektovou přípravu z položek zásobníku (bez dodatků)."""
    vysledek = {}
    for z in zasobnik:
        for d in z.get("doklady") or [] if z.get("typ") == "polozka" else []:
            zid, url = d.get("id") or "", d.get("url")
            if d.get("typ") == "smlouva" and zid.startswith("rs-") and url and not d.get("dodatek") \
                    and not RE_DODATEK.search(d.get("text") or ""):
                vysledek.setdefault(zid, url)
    return list(vysledek.items())


def odkaz_uryvku(soubor: dict, strana: int | None) -> str:
    """Odkaz na citovaný úryvek: strana PDF, u textu ze skenu bez stran (OCR Hlídače státu) detail smlouvy u Hlídače."""
    if strana:
        return f"{soubor['url']}#page={strana}"
    return (soubor.get("ocr") or {}).get("url") or soubor["url"]


def bez_textu(strany: list[str]) -> bool:
    """PDF bez textové vrstvy (sken): stránky jsou, ale skoro žádný text."""
    return bool(strany) and sum(len("".join(x.split())) for x in strany) < MIN_ZNAKU


def odkazy_priloh(stranka: str, zaklad: str = ZAKLAD) -> list[str]:
    videno = []
    for h in RE_PRILOHA.findall(stranka):
        u = urljoin(zaklad, html.unescape(h))
        if u not in videno:
            videno.append(u)
    return videno


def _bez_osobnich(t: str, m: re.Match) -> tuple[int, int]:
    """Meze úryvku kolem shody; okolí s osobními údaji (kontakt, podpis, adresa, e-mail, telefon) se odřízne.

    Je-li značka osobních údajů v okolí před klíčem, úryvek začíná až klíčem; je-li za ním, končí před ní.
    """
    od, do = max(0, m.start() - 80), min(len(t), m.end() + OKOLI)
    # značka může začínat před oknem (titul před jménem na hraně), proto hledáme s přesahem
    pred = [x for x in RE_OSOBNI.finditer(t, max(0, od - 60), m.start()) if x.end() > od]
    if pred:
        od = m.start()
    # značka může začínat těsně před koncem okna (jméno s titulem za ním), proto hledáme s přesahem
    po = RE_OSOBNI.search(t, m.end(), min(len(t), do + 60))
    if po and po.start() < do:
        do = po.start()
    return od, max(do, m.end())


def uryvky(strany: list[str], klic: re.Pattern = RE_KLIC) -> list[dict]:
    """Úryvky textu kolem zmínek o termínu (mezery sjednocené, ±OKOLI znaků, překryvy sloučené).

    Okolí s osobními údaji se do úryvku nedostane (AGENTS.md: jména fyzických osob se neukládají)."""
    vysledek = []
    for i, s in enumerate(strany, 1):
        t = " ".join(s.split())
        useky = []
        for m in klic.finditer(t):
            od, do = _bez_osobnich(t, m)
            if useky and od <= useky[-1][1]:
                useky[-1][1] = max(useky[-1][1], do)
            else:
                useky.append([od, do])
        vysledek += [{"strana": i, "text": t[od:do]} for od, do in useky]
    return vysledek


def stahni(koren: Path = KOREN, ziskej=ziskej_url, extrahuj=extrahuj_pdftotext, dnes: date | None = None,
           max_smluv: int = MAX_SMLUV, max_dodatku: int = MAX_DODATKU,
           max_priprav: int = MAX_PRIPRAV, max_sekund: float = MAX_SEKUND) -> tuple[int, list[str]]:
    konec = time.monotonic() + max_sekund
    projekty_cesta = koren / "data" / "projekty.json"
    if not projekty_cesta.exists():
        return 0, []
    projekty = json.loads(projekty_cesta.read_text(encoding="utf-8"))
    zpravy_cesta = koren / "data" / "zpravy.json"
    zpravy = json.loads(zpravy_cesta.read_text(encoding="utf-8")) if zpravy_cesta.exists() else []
    cil = koren / "raw" / "smlouvy" / "terminy.json"
    ulozeno = json.loads(cil.read_text(encoding="utf-8")) if cil.exists() else {}
    dodatky = dict(dodatky_ke_stazeni(projekty, zpravy))
    zasobnik_cesta = koren / "data" / "zasobnik.json"
    pripravy = dict(pripravy_ke_stazeni(json.loads(zasobnik_cesta.read_text(encoding="utf-8")))
                    if zasobnik_cesta.exists() else [])
    chyby, nove, nove_dod, nove_prip = [], 0, 0, 0
    fronta = (list(dict(smlouvy_ke_stazeni(projekty)).items()) + [x for x in dodatky.items()]
              + [x for x in pripravy.items()])
    videno = set()
    for zid, url in fronta:
        if zid in videno:
            continue
        if time.monotonic() > konec:
            print("Čas vyčerpán, zbylé přílohy příště", file=sys.stderr)
            break
        videno.add(zid)
        je_dod = zid in dodatky
        je_prip = zid in pripravy
        z = ulozeno.get(zid)
        aktualni = (z is not None and z.get("verze", 1) >= VERZE_URYVKU and (not je_dod or "uryvky_dodatku" in z)
                    and (not je_prip or "uryvky_stupne" in z))
        if aktualni:
            continue
        stavba = (z is None or z.get("verze", 1) < VERZE_URYVKU) and not je_prip
        if (stavba and zid not in dodatky and nove >= max_smluv) or (je_dod and nove_dod >= max_dodatku) \
                or (je_prip and nove_prip >= max_priprav):
            continue
        try:
            stranka = ziskej(url).decode("utf-8", "replace")
            soubory = []
            for u in odkazy_priloh(stranka)[:MAX_PRILOH]:
                if not u.lower().split("?")[0].endswith(".pdf"):
                    soubory.append({"url": u, "preskoceno": "není PDF"})
                    continue
                obsah = ziskej(u)
                strany = extrahuj(obsah)
                soubor = {"url": u, "sha256": hashlib.sha256(obsah).hexdigest(), "stran": len(strany),
                          "uryvky": uryvky(strany), "bez_textu": bez_textu(strany)}
                if je_dod:
                    soubor["uryvky_dodatku"] = uryvky(strany, RE_KLIC_DODATKU)[:MAX_URYVKU_DODATKU]
                if je_prip:
                    soubor["uryvky_stupne"] = uryvky(strany, RE_KLIC_STUPNE)[:MAX_URYVKU_STUPNE]
                soubory.append(soubor)
        except ChybaZdroje as e:
            chyby.append(f"{zid}: {e}")
            continue
        zaznam = {"url": url, "stazeno": (dnes or date.today()).isoformat(), "verze": VERZE_URYVKU, "soubory": soubory}
        if je_dod:
            zaznam["uryvky_dodatku"] = True        # značka: úryvky předmětu dodatku jsou stažené
            nove_dod += 1
        elif je_prip:
            zaznam["uryvky_stupne"] = True         # značka: úryvky o stupni projektu jsou stažené
            nove_prip += 1
        else:
            nove += 1
        ulozeno[zid] = zaznam
    if nove or nove_dod or nove_prip:
        cil.parent.mkdir(parents=True, exist_ok=True)
        cil.write_text(json.dumps(dict(sorted(ulozeno.items())), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return nove + nove_dod + nove_prip, chyby


def main() -> int:
    nove, chyby = stahni()
    print(f"Termíny ze smluv: {nove} nových smluv")
    for c in chyby:
        print("CHYBA", c, file=sys.stderr)
    # nenulově při JAKÉKOLI chybě stahování, i při částečném úspěchu (shodně s ezak/registr_smluv):
    # sledování zdrojů (oznameni zdroje) tak nezamění částečný výpad za „ok" a nezavře falešně incident.
    return 1 if chyby else 0


if __name__ == "__main__":
    sys.exit(main())
