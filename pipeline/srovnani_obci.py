"""Třeboň a podobně velké obce: dva ukazatele do `data/ukazatele.json` z `raw/vydaje_obci/obce.json`.

- `investice-obce`: kapitálové výdaje za pět let na obyvatele, medián a pořadí, rozpad podle let a oblastí,
- `sluzby-obce`: výdaje posledního roku na obyvatele po oblastech. Hlavní srovnání (`hodnota`, `median`) je bez investic
  (Ondřej 24. 12. 2026: u služeb se srovnávají neinvestiční výdaje), vedle něj `celkem` s investicemi a `bez_oprav`.
Medián je prostřední hodnota skupiny včetně Třeboně. Obec bez záznamu v oblasti se do mediánu oblasti nepočítá
(chybějící údaj není nula). Otázka se připojí jen k oblasti, která se od mediánu liší aspoň o třetinu.
"""
from __future__ import annotations

import json
from pathlib import Path
from statistics import median

from pipeline.zdroje.vydaje_obci import ICO, URL_FIN, URL_OBYVATEL

CELKEM = "celkove_bezne"
# název, okruh (barva na webu)
OBLASTI = {"doprava": ("Silnice, chodníky a doprava", "doprava_prostor"), "sport": ("Sport a volný čas", "sport_kultura"),
           "kultura": ("Kultura a památky", "sport_kultura"), "skolstvi": ("Školy a školky", "skoly"),
           "odpady": ("Odpady", "rozvoj_sprava"), "socialni": ("Sociální služby", "bydleni_pece")}
OTAZKY = {
    "investice": "Kolik z toho zaplatily dotace a kolik bude stát provoz nových staveb?",
    "odpady": "Co cenu provozu nejvíc ovlivňuje a kolik z ní pokryjí poplatky a prodej vytříděných surovin?",
    "socialni": "Které služby v Třeboni platí město a které zajišťuje kraj, stát nebo neziskové organizace?",
    "sport": "Co z toho stojí provoz sportovišť a kolik jde sportovním klubům?",
    "kultura": "Kolik z toho jde na opravy památek a kolik na kulturní program?",
    "skolstvi": "Kolik z toho jde na provoz škol a kolik na jednorázové opravy?",
    "doprava": "Kolik ulic se za to opravilo a kolik oprav se odložilo?",
}


def _zdroj(roky: list[int]) -> list[dict]:
    """Konkrétní zdroje vstupů: roční výkazy FIN 2-12 M a datová sada počtu obyvatel."""
    return [{"nazev": f"výkaz FIN 2-12 M za rok {r} (Monitor státní pokladny)", "url": URL_FIN.format(rok=r)} for r in roky] + \
        [{"nazev": "počty obyvatel, sada OBY02A (Český statistický úřad)", "url": URL_OBYVATEL}]


def _sluzba(klic: str, nazev: str, okruh: str | None, obce: list[dict], t: dict) -> dict:
    """Výdaje oblasti v posledním roce ve třech úrovních. Medián každé úrovně se počítá zvlášť, úrovně se neodečítají."""
    def uroven(castka) -> dict:
        return _srovnani(castka(t) / t["obyvatel"], [castka(o) / o["obyvatel"] for o in obce if o["provoz"][klic] is not None])
    bez_investic = uroven(lambda o: o["provoz"][klic])
    vysledek = {"klic": klic, "nazev": nazev, "okruh": okruh, **bez_investic,
                "celkem": uroven(lambda o: o["provoz"][klic] + (o["investice"][klic][-1] or 0)),
                # opravy silnic jsou hlavní část péče o ně, bez nich by srovnání nedávalo smysl
                "bez_oprav": None if klic == "doprava" else uroven(lambda o: o["provoz"][klic] - (o["opravy"][klic] or 0))}
    vyrazna = bez_investic["vyrazna"] or bool(vysledek["bez_oprav"] and vysledek["bez_oprav"]["vyrazna"])
    # opravy umí obrátit výsledek: s nimi je Třeboň nad podobnými obcemi, bez nich pod nimi
    b = vysledek["bez_oprav"]
    obrat = b and (bez_investic["hodnota"] > bez_investic["median"]) and b["hodnota"] < b["median"]
    vysledek["poznamka"] = "Víc než podobné obce dává Třeboň jen díky opravám. Bez nich dává méně." if obrat else None
    return {**vysledek, "vyrazna": vyrazna, "otazka": OTAZKY.get(klic) if vyrazna else None}


def nacti(koren: Path) -> dict | None:
    cesta = Path(koren) / "raw" / "vydaje_obci" / "obce.json"
    return json.loads(cesta.read_text(encoding="utf-8")) if cesta.exists() else None


def _vyrazna(hodnota: float, stred: float) -> bool:
    return stred > 0 and (hodnota >= stred * 4 / 3 or hodnota <= stred * 2 / 3)


def _srovnani(trebon: float, vsechny: list[float]) -> dict:
    stred = median(vsechny)
    return {"hodnota": round(trebon), "median": round(stred), "poradi": 1 + sum(v > trebon for v in vsechny), "obci": len(vsechny),
            "vyrazna": _vyrazna(trebon, stred)}


def sestav(d: dict | None) -> list[dict]:
    if not d:
        return []
    obce, roky = d["obce"], d["roky"]
    t = next(o for o in obce if o["ico"] == ICO)
    spolecne = {"skupina": {"od": d["od_obyvatel"], "do": d["do_obyvatel"], "obci": len(obce)}, "obyvatel": t["obyvatel"],
                "zdroj": _zdroj(roky), "zkontrolovano": None,
                "overeni": "navrh", "jistota": "naše propojení", "jednotka": "Kč na obyvatele", "druh": "skutecnost", "s_dph": None}
    inv = _srovnani(sum(t["investice"][CELKEM]) / t["obyvatel"], [sum(o["investice"][CELKEM]) / o["obyvatel"] for o in obce])
    celkem = sum(t["investice"][CELKEM])
    oblasti = [{"klic": k, "nazev": n, "okruh": ok, "hodnota": sum(v or 0 for v in t["investice"][k])} for k, (n, ok) in OBLASTI.items()]
    oblasti = sorted((o for o in oblasti if o["hodnota"]), key=lambda o: -o["hodnota"])
    zbytek = celkem - sum(o["hodnota"] for o in oblasti)
    oblasti.append({"klic": "ostatni", "nazev": "Všechno ostatní", "okruh": None, "hodnota": zbytek})
    sluzby = [_sluzba(k, n, ok, obce, t) for k, (n, ok) in {CELKEM: ("Celé město", None), **OBLASTI}.items() if t["provoz"][k] is not None]
    # celé město první, silnice poslední (u nich rozhodují investice), služby mezi nimi podle výše neinvestičních výdajů
    sluzby.sort(key=lambda s: ({CELKEM: 0, "doprava": 2}.get(s["klic"], 1), -s["hodnota"]))
    return [
        {"id": "investice-obce", "nazev": f"Investice města {roky[0]} až {roky[-1]}", **spolecne, **inv, "celkem": celkem,
         "obdobi": {"od": f"{roky[0]}-01-01", "do": f"{roky[-1]}-12-31"}, "roky": [{"rok": r, "hodnota": v} for r, v in zip(roky, t["investice"][CELKEM])],
         "oblasti": oblasti, "otazka": OTAZKY["investice"] if inv["vyrazna"] else None,
         "definice": f"Skutečné kapitálové výdaje města za roky {roky[0]} až {roky[-1]}, vydělené počtem obyvatel k 1. 1. {roky[-1]}. DPH: ve výkazech neuvedeno.",
         "vypocet": "pipeline/srovnani_obci.py:sestav",
         "srovnatelnost": "Investice městských společností tu nejsou. Vysoká částka sama neříká, jestli byly peníze vynaložené dobře."},
        {"id": "sluzby-obce", "nazev": f"Výdaje na služby v roce {roky[-1]}", **spolecne, "hodnota": sluzby,
         "obdobi": {"od": f"{roky[-1]}-01-01", "do": f"{roky[-1]}-12-31"},
         "definice": f"Skutečné výdaje města v roce {roky[-1]}, vydělené počtem obyvatel k 1. 1. {roky[-1]}. Bez investic znamená běžné výdaje, opravy jsou položka 5171 Opravy a udržování. Prostřední hodnota podobných obcí se počítá pro každý řádek zvlášť, proto se řádky nedají odečítat. Příjmy, například poplatky za odpad, odečtené nejsou. DPH: ve výkazech neuvedeno.",
         "zdroj": _zdroj(roky[-1:]), "vypocet": "pipeline/srovnani_obci.py:sestav",
         "srovnatelnost": "Obce si služby zajišťují různě, někde je platí městská firma nebo jiná organizace mimo rozpočet. Vyšší výdaj neznamená lepší službu a nižší neznamená úsporu."},
    ]
