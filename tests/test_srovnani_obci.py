"""Peníze: Třeboň a podobně velké obce (Ondřej 24. 12. 2026)."""
import json
from pathlib import Path

import pytest

from pipeline import srovnani_obci
from pipeline.zdroje import vydaje_obci

KOREN = Path(__file__).resolve().parents[1]
KATI = ["sport", "skolstvi", "kultura", "doprava", "socialni", "odpady", "celkove_bezne"]


def _obec(ico, investice, odpady, doprava=0):
    prazdne = {k: [None] * 5 for k in KATI}
    return {"ico": ico, "nazev": ico, "obyvatel": 100, "investice": {**prazdne, "celkove_bezne": investice, "doprava": [doprava] * 5},
            "provoz": {**{k: None for k in KATI}, "odpady": odpady, "celkove_bezne": 1000}}


def _data(*obce):
    return {"roky": [2021, 2022, 2023, 2024, 2025], "od_obyvatel": 5000, "do_obyvatel": 9999, "obce": list(obce)}


def test_median_poradi_a_soucty():
    i, s = srovnani_obci.sestav(_data(_obec("00247618", [100, 200, 300, 400, 500], 400, 10), _obec("a", [100] * 5, 200),
                                      _obec("b", [1000] * 5, 300), _obec("c", [0] * 5, None)))
    assert (i["hodnota"], i["median"], i["poradi"], i["obci"], i["celkem"]) == (15, 10, 2, 4, 1500)
    assert [(o["klic"], o["hodnota"]) for o in i["oblasti"]] == [("doprava", 50), ("ostatni", 1450)]
    odpady, = s["hodnota"]                       # oblast bez záznamu Třeboně se neukazuje, obec bez záznamu není nula
    assert (odpady["hodnota"], odpady["median"], odpady["poradi"], odpady["obci"]) == (4, 3, 1, 3)
    assert odpady["otazka"]                      # 4 ku 3 je právě o třetinu víc


def test_otazka_jen_u_vyrazne_odchylky():
    i, s = srovnani_obci.sestav(_data(_obec("00247618", [100] * 5, 310), _obec("a", [100] * 5, 300), _obec("b", [100] * 5, 290)))
    assert i["otazka"] is None and s["hodnota"][0]["otazka"] is None


def test_vyber_odmitne_obec_bez_vykazu():
    d = {"meta": {"format": "compact-v2", "roky": [2021, 2022, 2023, 2024, 2025]}, "kati": KATI,
         "obce": [["00247618", "Třeboň", "J", 8000], ["2", "Malá", "J", 100]],
         "rec": [[0, r, 6, 10, 5, 0, 0, 0, 0, None] for r in range(5)]}
    assert [o["nazev"] for o in vydaje_obci.vyber(d)["obce"]] == ["Třeboň"]
    d["rec"].pop()
    with pytest.raises(ValueError):
        vydaje_obci.vyber(d)


def test_skutecna_data_trebone():
    """Součet pěti let souhlasí s ručně ověřeným závěrečným účtem 2025 (295 329 915 Kč) a rozpad dává celek."""
    d = srovnani_obci.nacti(KOREN)
    t = next(o for o in d["obce"] if o["ico"] == "00247618")
    assert t["investice"]["celkove_bezne"][-1] == 295329915 and t["obyvatel"] == 8270
    i = next(u for u in json.loads((KOREN / "data" / "ukazatele.json").read_text(encoding="utf-8")) if u["id"] == "investice-obce")
    assert i["celkem"] == sum(r["hodnota"] for r in i["roky"]) == sum(o["hodnota"] for o in i["oblasti"]) == 1059772345
    assert all(o["hodnota"] >= 0 for o in i["oblasti"])
