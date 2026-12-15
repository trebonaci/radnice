"""Vazby nápadů občanů na projekty pro trebonaci.cz (#353) → `data/napady_vazby.json`.

Zpětný směr k bloku „Nápady občanů“ na kartě projektu: detail nápadu na trebonaci.cz si podle `napad_id` načte,
ke kterému projektu nápad vedl, a stav nápadu od zásobníku dál **odvodí z projektu** (rozhodnutí 14. 12. 2026:
ručně se ve WordPressu nastavuje jen navrženo / rozpracovává se / zamítnuto / mimo rozsah).

Odvození stavu z fáze položky zásobníku: `zasobnik` → `v_zasobniku`, `stavba` (soutěží se stavba) →
`realizuje_se`, `realizovano` → `hotovo`. Víc projektů u jednoho nápadu → stav nejdál pokročilého.
Karta investice: `pripravuje_se` → `v_akcnim_planu` (akce je v rozpočtu), `soutezi_se`/`probiha` →
`realizuje_se`, `dokonceno` → `hotovo`. Vazba je naše propojení (ruční `napady: [id]` v `data/zasobnik.yaml`
nebo v `data/projekty/<id>.yaml`).
"""
from __future__ import annotations

WEB = "https://radnice.trebonaci.cz"
STAV_ZE_ZASOBNIKU = {"zasobnik": "v_zasobniku", "stavba": "realizuje_se", "realizovano": "hotovo"}
PORADI = ["v_zasobniku", "v_akcnim_planu", "realizuje_se", "hotovo"]
NAZEV = {"v_zasobniku": "V zásobníku", "v_akcnim_planu": "V akčním plánu", "realizuje_se": "Realizuje se",
         "hotovo": "Hotovo"}


# Karta investice (`data/projekty/*.yaml`, #350): je v rozpočtu města, tedy aspoň v akčním plánu.
STAV_Z_INVESTICE = {"pripravuje_se": "v_akcnim_planu", "soutezi_se": "realizuje_se", "probiha": "realizuje_se",
                    "dokonceno": "hotovo"}


def sestav(zasobnik: list[dict], projekty: list[dict] | None = None) -> list[dict]:
    vazby: dict[int, list[dict]] = {}
    for k in projekty or []:
        for n in k.get("napady") or []:
            vazby.setdefault(n["id"], []).append({
                "id": k["id"], "nazev": k["nazev"], "druh": "investice", "faze": k.get("faze"),
                "stav": STAV_Z_INVESTICE.get(k.get("faze"), "v_akcnim_planu"),
                "url": f"{WEB}/{k['id']}", "jistota": "nase_propojeni"})
    for z in zasobnik:
        if z.get("typ") != "polozka":
            continue
        for n in z.get("napady") or []:
            vazby.setdefault(n["id"], []).append({
                "id": z["id"], "nazev": z["nazev"], "druh": "zasobnik", "faze": z.get("faze"),
                "stav": STAV_ZE_ZASOBNIKU.get(z.get("faze"), "v_zasobniku"),
                "url": f"{WEB}/priprava-{z['id']}", "jistota": "nase_propojeni"})
    vysledek = []
    for napad_id, projekty in sorted(vazby.items()):
        stav = max((p["stav"] for p in projekty), key=PORADI.index)
        vysledek.append({"napad_id": napad_id, "stav_odvozeny": stav, "stav_nazev": NAZEV[stav],
                         "projekty": sorted(projekty, key=lambda p: p["id"])})
    return vysledek
