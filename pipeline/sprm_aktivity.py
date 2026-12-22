"""Rozpracování aktivit Strategického plánu (#331): `data/sprm_aktivity.yaml` + evidence → `data/sprm_aktivity.json`.

Evidence z trebonaci.cz (`raw/sprm/projekty.json`) zůstává zdrojem aktivit (název, osa, opatření, redakční stav,
geometrie). Tento modul k ní přidává naši hodnotící a mapovací vrstvu: stav podle pevné škály a napojení na
konkrétní kartu investice, položku zásobníku nebo ORG v rozpočtu. Žádné regulární výrazy – napojení je ruční
a každé má `jistota`.

Záznam v YAML (`aktivity:` seznam):
- `id`        – id aktivity v evidenci
- `stav`      – v_priprave / v_realizaci / nezahajeno / splneno / nesplneno (náš hodnotící stav)
- `typ`       – projekt / rozvojovy_ukol
- `garant`    – odbor nebo role (volený jménem, úředník funkcí)
- `napojeni[]`– {`druh` projekt_id / zasobnik_id / rozpocet_org, `hodnota`, `jistota` dolozeno / nase_propojeni,
                `potvrzeno` (true/false), `doklad`? (u `dolozeno` povinný: id usnesení, smlouvy nebo zakázky)}
- `cil`       – připravené pole, v 1. kole se nevyplňuje (cílový stav / výsledkový indikátor)
- `zdroj`, `poznamka`
"""
from __future__ import annotations

from pathlib import Path

import yaml

STAVY = {"v_priprave": "v přípravě", "v_realizaci": "v realizaci", "nezahajeno": "nezahájeno",
         "splneno": "splněno", "nesplneno": "nesplněno"}
TYPY = {"projekt", "rozvojovy_ukol"}
DRUHY_NAPOJENI = {"projekt_id", "zasobnik_id", "rozpocet_org"}
JISTOTY = {"dolozeno", "nase_propojeni"}
# stav, který bez napojení s dokladem nesmí být označen jako doložený
STAVY_S_DOKLADEM = {"v_realizaci", "splneno"}


def nacti(koren: Path) -> list[dict]:
    cesta = koren / "data" / "sprm_aktivity.yaml"
    if not cesta.exists():
        return []
    return (yaml.safe_load(cesta.read_text(encoding="utf-8")) or {}).get("aktivity") or []


def zkontroluj(zaznamy: list[dict], evidence: dict, projekty: set[str], zasobnik: set[str],
               organizace: set[str], doklady: set[str] | None = None) -> list[str]:
    """Chyby ručně vedené vrstvy proti evidenci, kartám, zásobníku a rozpočtu."""
    chyby, videno = [], set()
    for z in zaznamy:
        i = z.get("id")
        pre = f"sprm_aktivity {i!r}:"
        if not isinstance(i, int) or isinstance(i, bool):
            chyby.append(f"{pre} id musí být číslo aktivity v evidenci")
            continue
        if i in videno:
            chyby.append(f"{pre} duplicitní id")
        videno.add(i)
        if i not in evidence:
            chyby.append(f"{pre} aktivita není v evidenci")
        if z.get("stav") not in STAVY:
            chyby.append(f"{pre} stav {z.get('stav')!r} není ze škály {sorted(STAVY)}")
        if z.get("typ") not in TYPY:
            chyby.append(f"{pre} typ {z.get('typ')!r} není z {sorted(TYPY)}")
        if not z.get("garant"):
            chyby.append(f"{pre} chybí garant (odbor nebo role)")
        if z.get("cil"):
            chyby.append(f"{pre} pole cil se v 1. kole nevyplňuje")
        dolozene = False
        for n in z.get("napojeni") or []:
            druh, hodnota, jistota = n.get("druh"), n.get("hodnota"), n.get("jistota")
            if druh not in DRUHY_NAPOJENI:
                chyby.append(f"{pre} napojení s neznámým druhem {druh!r}")
                continue
            if jistota not in JISTOTY:
                chyby.append(f"{pre} napojení {druh} {hodnota!r}: jistota povinná (dolozeno / nase_propojeni)")
            if not isinstance(n.get("potvrzeno"), bool):
                chyby.append(f"{pre} napojení {druh} {hodnota!r}: potvrzeno musí být true/false")
            existuje = {"projekt_id": projekty, "zasobnik_id": zasobnik, "rozpocet_org": organizace}[druh]
            if str(hodnota) not in existuje:
                chyby.append(f"{pre} napojení {druh} {hodnota!r} neexistuje")
            if jistota == "dolozeno":
                if not n.get("doklad"):
                    chyby.append(f"{pre} napojení {druh} {hodnota!r}: dolozeno vyžaduje doklad")
                elif doklady is not None and str(n["doklad"]) not in doklady:
                    chyby.append(f"{pre} napojení {druh} {hodnota!r}: doklad {n['doklad']!r} neexistuje")
                else:
                    dolozene = True
        if z.get("stav") in STAVY_S_DOKLADEM and not dolozene and not z.get("zdroj"):
            chyby.append(f"{pre} stav {z['stav']} bez dokladu (napojení s jistotou dolozeno nebo zdroj)")
        if not z.get("zdroj") and not dolozene:
            chyby.append(f"{pre} chybí zdroj stavu")
    return chyby


def sestav(koren: Path, vystup: dict, evidence: dict) -> tuple[list[dict], list[str]]:
    """Spojí evidenci s naší vrstvou. `evidence` = aktivity podle id (`projekty.nacti_sprm`)."""
    zaznamy = nacti(koren)
    projekty = {p["id"] for p in vystup.get("projekty", [])}
    zasobnik = {z["id"] for z in vystup.get("zasobnik", []) if z.get("typ") == "polozka"}
    organizace = {str(r["org"]) for r in vystup.get("rozpoctova_opatreni", []) if r.get("org")}
    doklady = ({str(u["id"]) for u in vystup.get("usneseni", [])}
               | {str(s["id"]) for s in vystup.get("smlouvy", [])}
               | {str(z["id"]) for z in vystup.get("zakazky", [])})
    chyby = zkontroluj(zaznamy, evidence, projekty, zasobnik, organizace, doklady)
    if chyby:
        return [], chyby
    vysledek = []
    for z in sorted(zaznamy, key=lambda x: x["id"]):
        a = evidence[z["id"]]
        vysledek.append({
            "id": z["id"], "aktivita": a.get("aktivita"), "osa": a.get("osa_nazev"), "opatreni": a.get("opatreni"),
            "stav_v_evidenci": a.get("stav"), "komentar_v_evidenci": a.get("komentar") or None,
            "geometrie": a.get("geometrie"),
            "stav": z["stav"], "stav_nazev": STAVY[z["stav"]], "typ": z["typ"], "garant": z["garant"],
            "napojeni": [{"druh": n["druh"], "hodnota": n["hodnota"], "jistota": n["jistota"],
                          "potvrzeno": n["potvrzeno"], "doklad": n.get("doklad")} for n in z.get("napojeni") or []],
            "cil": None, "zdroj": z.get("zdroj"), "poznamka": z.get("poznamka"),
        })
    return vysledek, []
