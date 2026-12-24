"""Třeboň a podobně velké obce: dva ukazatele do `data/ukazatele.json` z `raw/vydaje_obci/obce.json`.

- `investice-obce`: kapitálové výdaje za pět let na obyvatele, medián a pořadí, rozpad podle let a oblastí,
- `sluzby-obce`: provozní (běžné) výdaje posledního roku na obyvatele po oblastech.
Medián je prostřední hodnota skupiny včetně Třeboně. Obec bez záznamu v oblasti se do mediánu oblasti nepočítá
(chybějící údaj není nula). Otázka se připojí jen k oblasti, která se od mediánu liší aspoň o třetinu.
"""
from __future__ import annotations

import json
from pathlib import Path
from statistics import median

from pipeline.zdroje.vydaje_obci import ICO, URL_FIN

CELKEM = "celkove_bezne"
# název, okruh (barva na webu)
OBLASTI = {"doprava": ("Silnice, chodníky a doprava", "doprava_prostor"), "sport": ("Sport a volný čas", "sport_kultura"),
           "kultura": ("Kultura a památky", "sport_kultura"), "skolstvi": ("Školy a školky", "skoly"),
           "odpady": ("Odpady", "rozvoj_sprava"), "socialni": ("Sociální služby", "bydleni_pece")}
OTAZKY = {
    "investice": "Kolik z toho zaplatily dotace a kolik bude stát provoz nových staveb?",
    "odpady": "Co provoz odpadů prodražuje a kolik z něj pokryjí poplatky a prodej vytříděných surovin?",
    "socialni": "Které služby v Třeboni platí město a které zajišťuje kraj, stát nebo neziskové organizace?",
    "sport": "Co z toho stojí provoz sportovišť a kolik jde sportovním klubům?",
    "kultura": "Kolik z toho jsou jednorázové opravy památek a kolik běžný provoz?",
    "skolstvi": "Kolik z toho jde na provoz škol a kolik na jednorázové opravy?",
    "doprava": "Kolik ulic se za to opravilo a kolik oprav se odložilo?",
}


def _zdroj(roky: list[int], obyvatel_k: str) -> list[dict]:
    """Konkrétní zdroje vstupů: roční výkazy FIN 2-12 M a přebraný soubor s počty obyvatel."""
    vykazy = [{"nazev": f"Monitor státní pokladny, výkaz FIN 2-12 M za rok {r} (výdaje obcí)", "url": URL_FIN.format(rok=r)} for r in roky]
    return vykazy + [{"nazev": f"Počty obyvatel obcí k {obyvatel_k}, převzato ze souboru rozpocty-obci/data.json (repozitář trebonaci/web, "
                               "viz raw/vydaje_obci/manifest.json); konkrétní soubor Českého statistického úřadu zatím není doložen",
                      "url": "https://github.com/trebonaci/web/blob/main/rozpocty-obci/data.json"}]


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
                "zdroj": _zdroj(roky, d.get("obyvatel_k") or f"{roky[-1]}-01-01"), "zkontrolovano": None,
                "overeni": "navrh", "jistota": "naše propojení", "jednotka": "Kč na obyvatele", "druh": "skutecnost", "s_dph": None}
    inv = _srovnani(sum(t["investice"][CELKEM]) / t["obyvatel"], [sum(o["investice"][CELKEM]) / o["obyvatel"] for o in obce])
    celkem = sum(t["investice"][CELKEM])
    oblasti = [{"klic": k, "nazev": n, "okruh": ok, "hodnota": sum(v or 0 for v in t["investice"][k])} for k, (n, ok) in OBLASTI.items()]
    oblasti = sorted((o for o in oblasti if o["hodnota"]), key=lambda o: -o["hodnota"])
    zbytek = celkem - sum(o["hodnota"] for o in oblasti)
    oblasti.append({"klic": "ostatni", "nazev": "Všechno ostatní", "okruh": None, "hodnota": zbytek})
    sluzby = []
    for k, (n, ok) in OBLASTI.items():
        if t["provoz"][k] is None:
            continue
        s = _srovnani(t["provoz"][k] / t["obyvatel"], [o["provoz"][k] / o["obyvatel"] for o in obce if o["provoz"][k] is not None])
        sluzby.append({"klic": k, "nazev": n, "okruh": ok, **s, "celkem": t["provoz"][k], "otazka": OTAZKY[k] if s["vyrazna"] else None})
    sluzby.sort(key=lambda s: -s["hodnota"])
    return [
        {"id": "investice-obce", "nazev": f"Investice města {roky[0]} až {roky[-1]}", **spolecne, **inv, "celkem": celkem,
         "obdobi": {"od": f"{roky[0]}-01-01", "do": f"{roky[-1]}-12-31"}, "roky": [{"rok": r, "hodnota": v} for r, v in zip(roky, t["investice"][CELKEM])],
         "oblasti": oblasti, "otazka": OTAZKY["investice"] if inv["vyrazna"] else None,
         "definice": f"Skutečné kapitálové výdaje města za roky {roky[0]} až {roky[-1]}, vydělené počtem obyvatel k 1. 1. {roky[-1]}. DPH: ve výkazech neuvedeno.",
         "vypocet": "pipeline/srovnani_obci.py:sestav",
         "srovnatelnost": "Investice městských společností tu nejsou. Vysoká částka sama neříká, jestli byly peníze vynaložené dobře."},
        {"id": "sluzby-obce", "nazev": f"Provoz služeb v roce {roky[-1]}", **spolecne, "hodnota": sluzby,
         "obdobi": {"od": f"{roky[-1]}-01-01", "do": f"{roky[-1]}-12-31"},
         "definice": f"Skutečné běžné výdaje města v roce {roky[-1]}, vydělené počtem obyvatel k 1. 1. {roky[-1]}. Příjmy, například poplatky za odpad, odečtené nejsou. DPH: ve výkazech neuvedeno.",
         "vypocet": "pipeline/srovnani_obci.py:sestav",
         "srovnatelnost": "Obce si služby zajišťují různě, někde je platí městská firma nebo jiná organizace mimo rozpočet. Vyšší výdaj neznamená lepší službu a nižší neznamená úsporu."},
    ]
