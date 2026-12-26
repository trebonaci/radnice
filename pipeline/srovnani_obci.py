"""Třeboň a podobné obce: ukazatele do `data/ukazatele.json` z `raw/vydaje_obci` a `raw/prijmy_obci`.

Podobné obce mají dvě podoby (Ondřej 24. 12. 2026): podobný počet obyvatel (5 000 až 9 999), nebo podobné vlastní příjmy bez
dotací (do 25 % od Třeboně). Druhá skupina jsou většinou větší města, přepočet na obyvatele tam zkresluje. Hlavní srovnání je
proto podíl na vlastních příjmech (Kč ze 100 Kč), částka na obyvatele je vedle.

- `investice-obce`: kapitálové výdaje za pět let na obyvatele, medián a pořadí, rozpad podle let a oblastí,
- `sluzby-obce`: výdaje posledního roku na obyvatele po oblastech. Všude jedno hlavní číslo: provoz bez oprav a investic, u silnic
  s opravami (Ondřej 26. 12. 2026). Opravy a investice Třeboně jsou v `slozky` a s jinými obcemi se nesrovnávají.
- `prijmy-obce`: vlastní příjmy a příjmy z pronájmu na obyvatele proti podobně velkým obcím,
- `sluzby-prijmy`: výdaje oblastí ze 100 Kč vlastních příjmů proti obcím s podobnými příjmy.
- `sluzby-bezne-prijmy`, `sluzby-celkove-prijmy`: totéž co `sluzby-obce`, ale ze 100 Kč běžných, nebo celkových příjmů
  (Ondřej 24. 12. 2026: přepínač na obyvatele / běžné příjmy / celkové příjmy). Hlavní skupina jsou ve všech třech stejně velké
  obce, přepínač mění jen základ; od běžných příjmů Třeboně se odečítá nájem lázní; `podobne_prijmy` je medián obcí s podobnými vlastními příjmy.
Medián je prostřední hodnota skupiny včetně Třeboně. Obec bez záznamu v oblasti se do mediánu oblasti nepočítá
(chybějící údaj není nula). Otázka se připojí jen k oblasti, která se od mediánu liší aspoň o třetinu.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from statistics import median

import yaml

from pipeline.zdroje.vydaje_obci import ICO, URL_FIN, URL_OBYVATEL

CELKEM = "celkove_bezne"
PASMO_PRIJMU = 0.25      # obec s podobnými příjmy: do 25 % od vlastních příjmů Třeboně
# název, okruh (barva na webu)
OBLASTI = {"doprava": ("Silnice, chodníky a doprava", "doprava_prostor"), "sport": ("Sport a volný čas", "sport_kultura"),
           "kultura": ("Kultura a památky", "sport_kultura"), "skolstvi": ("Školy a školky", "skoly"),
           "odpady": ("Odpady", "rozvoj_sprava"), "socialni": ("Sociální služby", "bydleni_pece")}
OTAZKY = {
    "investice": "Kolik z toho zaplatily dotace a kolik bude stát provoz nových staveb?",
    "odpady": "Co cenu provozu nejvíc ovlivňuje a kolik z ní pokryjí poplatky a prodej vytříděných surovin?",
    "socialni": "Které služby v Třeboni platí město a které zajišťuje kraj, stát nebo neziskové organizace?",
    "sport": "Co z toho stojí provoz sportovišť a kolik jde sportovním klubům?",
    "kultura": "Kolik z toho jde na kulturní program a kolik na provoz budov?",
    "skolstvi": "Kolik z toho jde na energie a provoz budov a kolik na vybavení?",
    "doprava": "Kolik ulic potřebuje opravu a kolik jich město ročně zvládne?",
}


def _zdroj(roky: list[int]) -> list[dict]:
    """Konkrétní zdroje vstupů: roční výkazy FIN 2-12 M a datová sada počtu obyvatel."""
    return [{"nazev": f"výkaz FIN 2-12 M za rok {r} (Monitor státní pokladny)", "url": URL_FIN.format(rok=r)} for r in roky] + \
        [{"nazev": "počty obyvatel, sada OBY02A (Český statistický úřad)", "url": URL_OBYVATEL}]


def _provoz(o: dict, klic: str) -> int | None:
    """Hlavní částka služby: běžné výdaje bez oprav. U silnic s opravami, protože ty jsou podstatou péče o ně."""
    bezne = o["provoz"][klic]
    return bezne if bezne is None or klic == "doprava" else bezne - (o["opravy"][klic] or 0)


def _sluzba(klic: str, nazev: str, okruh: str | None, obce: list[dict], t: dict, zaklad, mist: int = 0) -> dict:
    """Provoz oblasti v posledním roce proti obcím; `slozky` jsou opravy a investice Třeboně navíc, s nikým se nesrovnávají.
    `zaklad(obec)` = čím se částka dělí (obyvatelé, nebo setina příjmů)."""
    maji = [o for o in obce if o["provoz"][klic] is not None]
    provoz = _srovnani(_provoz(t, klic) / zaklad(t), [_provoz(o, klic) / zaklad(o) for o in maji], mist)
    slozka = lambda castka: round((castka or 0) / zaklad(t), mist or None)
    vysledek = {"klic": klic, "nazev": nazev, "okruh": okruh, **provoz,
                "slozky": {"opravy": None if klic == "doprava" else slozka(t["opravy"][klic]), "investice": slozka(t["investice"][klic][-1])}}
    # jednorázové opravy umí výsledek obrátit; čtenář to má vědět, i když hlavní číslo je bez nich
    smer = lambda castka: (lambda moje, stred: (moje > stred) - (moje < stred))(castka(t) / zaklad(t), median(castka(o) / zaklad(o) for o in maji))
    bez, s_opravami = smer(lambda o: _provoz(o, klic)), smer(lambda o: o["provoz"][klic])
    return {**vysledek, "poznamka": f"S opravami dává Třeboň {'víc' if s_opravami > 0 else 'míň'} než stejně velké obce." if bez * s_opravami < 0 else None,
            "otazka": OTAZKY.get(klic) if provoz["vyrazna"] else None}


def nacti(koren: Path) -> dict | None:
    cesta = Path(koren) / "raw" / "vydaje_obci" / "obce.json"
    return json.loads(cesta.read_text(encoding="utf-8")) if cesta.exists() else None


def _vyrazna(hodnota: float, stred: float) -> bool:
    return stred > 0 and (hodnota >= stred * 4 / 3 or hodnota <= stred * 2 / 3)


def _srovnani(trebon: float, vsechny: list[float], mist: int = 0) -> dict:
    stred = median(vsechny)
    return {"hodnota": round(trebon, mist or None), "median": round(stred, mist or None), "poradi": 1 + sum(v > trebon for v in vsechny), "obci": len(vsechny),
            "vyrazna": _vyrazna(trebon, stred)}


def _vlastni(p: dict, rok: int = -1) -> int:
    """Příjmy bez dotací a převodů: daňové, nedaňové a kapitálové (třídy 1 až 3)."""
    return p["dane"][rok] + p["nedane"][rok] + p["kapitalove"][rok]


def _bezne(p: dict, rok: int = -1) -> int:
    """Běžné příjmy: daňové, nedaňové a neinvestiční dotace, bez převodů mezi vlastními fondy."""
    return p["dane"][rok] + p["nedane"][rok] + p["transfery_bezne"][rok]


def _celkove(p: dict, rok: int = -1) -> int:
    """Celkové příjmy: všechny třídy bez převodů mezi vlastními fondy."""
    return _bezne(p, rok) + p["kapitalove"][rok] + p["transfery_kapitalove"][rok]


def nacti_prijmy(koren: Path) -> dict | None:
    cesta = Path(koren) / "raw" / "prijmy_obci" / "obce.json"
    return json.loads(cesta.read_text(encoding="utf-8")) if cesta.exists() else None


def najem_lazni(koren: Path) -> dict | None:
    """Nájem za prostory Slatinných lázní ve schváleném rozpočtu města: částka, strana a doslovný řádek."""
    slozka = Path(koren) / "raw" / "rozpocet"
    if not (slozka / "manifest.json").exists():
        return None
    manifest = json.loads((slozka / "manifest.json").read_text(encoding="utf-8"))
    klic = max((k for k in manifest if k.endswith("/rozpocet")), default=None)
    for cesta in sorted((slozka / klic).glob("strana-*.txt")) if klic else []:
        for radek in cesta.read_text(encoding="utf-8").splitlines():
            if m := re.search(r"Pronájem - nebytové prostory Slatinné lázně Třeboň\s.*?(\d{1,3}(?: \d{3})*),\d\d\s*$", re.sub(r"\s{2,}", "  ", radek)):
                strana = int(cesta.stem.split("-")[1])
                return {"rok": int(klic.split("/")[0]), "hodnota": int(m.group(1).replace(" ", "")), "druh": "rozpocet",
                        "url": f"{manifest[klic]['url']}#page={strana}", "strana": strana, "citace": radek.strip()}
    return None


ZAKLADY = {
    "bezne": ("Běžné příjmy", "běžných", _bezne, "daně, nedaňové příjmy (třeba nájmy) a neinvestiční dotace"),
    "celkove": ("Celkové příjmy", "celkových", _celkove, "běžné příjmy, prodej majetku a investiční dotace"),
}


def _k_prijmum(d: dict, p: dict, velke: list[dict], podobne: list[dict], t: dict, spolecne: dict, obdobi: dict,
               skutecny: dict | None) -> list[dict]:
    """Výdaje oblastí ze 100 Kč běžných a celkových příjmů proti stejně velkým obcím.

    Od běžných příjmů Třeboně se odečítá skutečný nájem lázní (Ondřej 24. 12. 2026: stejný základ jako jiné obce).
    Celkové příjmy zůstávají úplné. `prijmy.castka` je skutečný příjem,
    `prijmy.zaklad` po odečtu. Podíl investic za pět let je jen u celkových příjmů, nájem lázní známe jen za jeden rok."""
    rok, vysledek = d["roky"][-1], []
    if skutecny and skutecny["rok"] != rok:
        raise ValueError(f"nájem lázní je za rok {skutecny['rok']}, příjmy za {rok}")
    for klic, (nazev, druhy, prijem, slozeni) in ZAKLADY.items():
        odecteno = skutecny["hodnota"] if skutecny and klic == "bezne" else 0
        zaklad = lambda o, prijem=prijem, odecteno=odecteno: (prijem(p[o["ico"]]) - (odecteno if o["ico"] == ICO else 0)) / 100
        inv = lambda o, prijem=prijem: 100 * sum(o["investice"][CELKEM]) / sum(prijem(p[o["ico"]], r) for r in range(len(d["roky"])))
        sluzby = [{**_sluzba(k, n, ok, velke, t, zaklad, 1), "podobne_prijmy": _median_provozu(k, podobne, zaklad, 1)}
                  for k, (n, ok) in {CELKEM: ("Celé město", None), **OBLASTI}.items() if t["provoz"][k] is not None]
        vysledek.append({
            "id": f"sluzby-{klic}-prijmy", "nazev": f"Výdaje na služby ze 100 Kč {druhy} příjmů v roce {rok}", **spolecne,
            "zdroj": _zdroj(d["roky"][-1:]), "obdobi": obdobi, "jednotka": f"Kč ze 100 Kč {druhy} příjmů",
            "hodnota": _poradi_sluzeb(sluzby), "prijmy": {"nazev": nazev, "castka": prijem(p[ICO]), "zaklad": prijem(p[ICO]) - odecteno, "slozeni": slozeni},
            "odecteno": {**skutecny, "s_najmem": round(_provoz(t, CELKEM) * 100 / prijem(p[ICO]), 1)} if odecteno else None,
            "investice": _srovnani(inv(t), [inv(o) for o in velke]) if not odecteno else None, "vypocet": "pipeline/srovnani_obci.py:_k_prijmum",
            "definice": f"Skutečné výdaje v roce {rok} ze 100 Kč {druhy} příjmů. {nazev}: {slozeni}; převody mezi vlastními účty odečtené.{' U Třeboně je odečtený i nájem Slatinných lázní.' if odecteno else ''} Provoz jsou běžné výdaje bez oprav, u silnic s opravami. Prostřední hodnota se počítá pro každou službu zvlášť. DPH: ve výkazech neuvedeno.",
            "srovnatelnost": "Nižší podíl neznamená nižší částku. Třeboň má vyšší příjmy, stejná částka z nich proto tvoří menší díl."})
    return vysledek


def _median_provozu(klic: str, obce: list[dict], zaklad, mist: int = 0) -> dict:
    hodnoty = [_provoz(o, klic) / zaklad(o) for o in obce if o["provoz"][klic] is not None]
    return {"median": round(median(hodnoty), mist or None), "obci": len(hodnoty)}


def najem_lazni_skutecnost(koren: Path) -> dict | None:
    """Nájem lázní skutečně přijatý za rok, pevná i pohyblivá složka (`config/najem_lazni.yaml`, závěrečný účet)."""
    cesta = Path(koren) / "config" / "najem_lazni.yaml"
    if not cesta.exists():
        return None
    data = yaml.safe_load(cesta.read_text(encoding="utf-8"))
    pevna, pohybliva = data["polozky"]["zakladni"], data["polozky"]["pohybliva"]
    return {"rok": data["rok"], "hodnota": pevna["skutecnost_kc"] + pohybliva["skutecnost_kc"], "pevna": pevna["skutecnost_kc"],
            "pohybliva": pohybliva["skutecnost_kc"], "druh": "skutecnost", "s_dph": None,
            "url": f"{data['zdroj_url']}#page={pevna['strana']}", "strany": [pevna["strana"], pohybliva["strana"]],
            "citace": [pevna["citace"], pohybliva["citace"]]}


def _podobne_prijmy(d: dict, prijmy: dict) -> list[dict]:
    """Obce, jejichž vlastní příjmy bez dotací se od Třeboně liší nejvýš o `PASMO_PRIJMU`."""
    p = {o["ico"]: o for o in prijmy["obce"]}
    moje = _vlastni(p[ICO])
    return [o for o in d["obce"] if o["ico"] in p and abs(_vlastni(p[o["ico"]]) - moje) <= PASMO_PRIJMU * moje]


def _podle_prijmu(d: dict, prijmy: dict, najem: dict | None, spolecne: dict, skutecny: dict | None) -> list[dict]:
    p = {o["ico"]: o for o in prijmy["obce"]}
    rok, t = d["roky"][-1], next(o for o in d["obce"] if o["ico"] == ICO)
    if prijmy["roky"] != d["roky"]:
        raise ValueError("příjmy a výdaje obcí jsou za jiné roky")
    velke = [o for o in d["obce"] if d["od_obyvatel"] <= o["obyvatel"] <= d["do_obyvatel"]]
    chybi = [o["nazev"] for o in velke if o["ico"] not in p]
    if chybi:
        raise ValueError(f"obce bez údaje o příjmech: {chybi}")
    vlastni, moje = lambda o: _vlastni(p[o["ico"]]), _vlastni(p[ICO])
    podobne = _podobne_prijmy(d, prijmy)
    zdroj = _zdroj(d["roky"][-1:])
    na_ob = lambda pole: _srovnani(p[ICO][pole][-1] / t["obyvatel"], [p[o["ico"]][pole][-1] / o["obyvatel"] for o in velke])
    obdobi = {"od": f"{rok}-01-01", "do": f"{rok}-12-31"}
    sluzby = []
    for k, (n, ok) in {CELKEM: ("Celé město", None), **OBLASTI}.items():
        if t["provoz"][k] is None:
            continue
        x = _sluzba(k, n, ok, podobne, t, lambda o: vlastni(o) / 100, 1)
        x["na_obyvatele"] = _srovnani(_provoz(t, k) / t["obyvatel"], [_provoz(o, k) / o["obyvatel"] for o in podobne if o["provoz"][k] is not None])
        sluzby.append(x)
    inv = lambda o: 100 * sum(o["investice"][CELKEM]) / sum(_vlastni(p[o["ico"]], r) for r in range(len(d["roky"])))
    podobne_inv = [o for o in podobne if None not in o["investice"][CELKEM]]
    return [
        {"id": "prijmy-obce", "nazev": f"Vlastní příjmy města v roce {rok}", **spolecne, "zdroj": zdroj, "obdobi": obdobi,
         **_srovnani(moje / t["obyvatel"], [vlastni(o) / o["obyvatel"] for o in velke]), "celkem": moje,
         "pronajem": {**na_ob("pronajem"), "celkem": p[ICO]["pronajem"][-1], "podil": round(100 * p[ICO]["pronajem"][-1] / moje)},
         "najem_lazni": najem, "najem_lazni_skutecnost": skutecny, "vypocet": "pipeline/srovnani_obci.py:_podle_prijmu",
         "definice": f"Skutečné daňové, nedaňové a kapitálové příjmy města v roce {rok} bez dotací a převodů mezi vlastními účty. DPH: ve výkazech neuvedeno.",
         "srovnatelnost": "Příjmy městských společností tu nejsou."},
        {"id": "sluzby-prijmy", "nazev": f"Výdaje na služby ze 100 Kč vlastních příjmů v roce {rok}", **spolecne, "zdroj": zdroj, "obdobi": obdobi,
         "jednotka": "Kč ze 100 Kč vlastních příjmů", "hodnota": _poradi_sluzeb(sluzby),
         "skupina": {"pasmo": round(100 * PASMO_PRIJMU), "obci": len(podobne), "od": min(o["obyvatel"] for o in podobne),
                     "do": max(o["obyvatel"] for o in podobne), "median_obyvatel": round(median(o["obyvatel"] for o in podobne))},
         "investice": _srovnani(inv(t), [inv(o) for o in podobne_inv]), "vypocet": "pipeline/srovnani_obci.py:_podle_prijmu",
         "definice": f"Skutečné výdaje v roce {rok} ze 100 Kč vlastních příjmů, tedy daňových, nedaňových a kapitálových bez dotací. Provoz jsou běžné výdaje bez oprav, u silnic s opravami. Prostřední hodnota se počítá pro každou službu zvlášť. DPH: ve výkazech neuvedeno.",
         "srovnatelnost": "Obce s podobnými příjmy jsou většinou větší a starají se o víc lidí. Nižší podíl v Třeboni proto sám neznamená, že na službu dává málo."},
    ] + _k_prijmum(d, p, velke, podobne, t, spolecne, obdobi, skutecny)


def _poradi_sluzeb(sluzby: list[dict]) -> list[dict]:
    """Celé město první, silnice poslední (u nich rozhodují opravy a investice), služby mezi nimi podle provozu."""
    return sorted(sluzby, key=lambda s: ({CELKEM: 0, "doprava": 2}.get(s["klic"], 1), -s["hodnota"]))


def sestav(d: dict | None, prijmy: dict | None = None, najem: dict | None = None,
           skutecny: dict | None = None) -> list[dict]:
    if not d:
        return []
    obce, roky = [o for o in d["obce"] if d["od_obyvatel"] <= o["obyvatel"] <= d["do_obyvatel"]], d["roky"]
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
    sluzby = [_sluzba(k, n, ok, obce, t, lambda o: o["obyvatel"]) for k, (n, ok) in {CELKEM: ("Celé město", None), **OBLASTI}.items() if t["provoz"][k] is not None]
    if prijmy:
        podobne = _podobne_prijmy(d, prijmy)
        for x in sluzby:
            x["podobne_prijmy"] = _median_provozu(x["klic"], podobne, lambda o: o["obyvatel"])
    return [
        {"id": "investice-obce", "nazev": f"Investice města {roky[0]} až {roky[-1]}", **spolecne, **inv, "celkem": celkem,
         "obdobi": {"od": f"{roky[0]}-01-01", "do": f"{roky[-1]}-12-31"}, "roky": [{"rok": r, "hodnota": v} for r, v in zip(roky, t["investice"][CELKEM])],
         "oblasti": oblasti, "otazka": OTAZKY["investice"] if inv["vyrazna"] else None,
         "definice": f"Skutečné kapitálové výdaje města za roky {roky[0]} až {roky[-1]}, vydělené počtem obyvatel k 1. 1. {roky[-1]}. DPH: ve výkazech neuvedeno.",
         "vypocet": "pipeline/srovnani_obci.py:sestav",
         "srovnatelnost": "Investice městských společností tu nejsou. Vysoká částka sama neříká, jestli byly peníze vynaložené dobře."},
        {"id": "sluzby-obce", "nazev": f"Výdaje na služby v roce {roky[-1]}", **spolecne, "hodnota": _poradi_sluzeb(sluzby),
         "obdobi": {"od": f"{roky[-1]}-01-01", "do": f"{roky[-1]}-12-31"},
         "definice": f"Skutečné výdaje města v roce {roky[-1]}, vydělené počtem obyvatel k 1. 1. {roky[-1]}. Provoz jsou běžné výdaje bez položky 5171 Opravy a udržování, u silnic včetně ní. Prostřední hodnota se počítá pro každou službu zvlášť. Příjmy, například poplatky za odpad, odečtené nejsou. DPH: ve výkazech neuvedeno.",
         "zdroj": _zdroj(roky[-1:]), "vypocet": "pipeline/srovnani_obci.py:sestav",
         "srovnatelnost": "Obce si služby zajišťují různě, někde je platí městská firma nebo jiná organizace mimo rozpočet. Vyšší výdaj neznamená lepší službu a nižší neznamená úsporu."},
    ] + (_podle_prijmu(d, prijmy, najem, spolecne, skutecny) if prijmy else [])
