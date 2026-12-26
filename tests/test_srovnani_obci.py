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
            "provoz": {**{k: None for k in KATI}, "odpady": odpady, "celkove_bezne": 1000}, "opravy": {k: 0 for k in KATI}}


def _data(*obce):
    return {"roky": [2021, 2022, 2023, 2024, 2025], "od_obyvatel": 1, "do_obyvatel": 9999, "obce": list(obce)}


def test_median_poradi_a_soucty():
    i, s = srovnani_obci.sestav(_data(_obec("00247618", [100, 200, 300, 400, 500], 400, 10), _obec("a", [100] * 5, 200),
                                      _obec("b", [1000] * 5, 300), _obec("c", [0] * 5, None)))
    assert (i["hodnota"], i["median"], i["poradi"], i["obci"], i["celkem"]) == (15, 10, 2, 4, 1500)
    assert [(o["klic"], o["hodnota"]) for o in i["oblasti"]] == [("doprava", 50), ("ostatni", 1450)]
    _, odpady = s["hodnota"]                       # oblast bez záznamu Třeboně se neukazuje, obec bez záznamu není nula
    assert (odpady["hodnota"], odpady["median"], odpady["poradi"], odpady["obci"]) == (4, 3, 1, 3)
    assert odpady["otazka"]                      # 4 ku 3 je právě o třetinu víc


def test_otazka_jen_u_vyrazne_odchylky():
    i, s = srovnani_obci.sestav(_data(_obec("00247618", [100] * 5, 310), _obec("a", [100] * 5, 300), _obec("b", [100] * 5, 290)))
    assert i["otazka"] is None and all(x["otazka"] is None for x in s["hodnota"])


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


def test_hlavni_cislo_sluzby_je_provoz_bez_oprav_a_investic():
    """Ondřej 26. 12. 2026: všude jedno číslo, opravy a investice Třeboně jen slovy vedle."""
    def obec(ico, bezne, investice, opravy):
        o = _obec(ico, [100] * 5, None)
        o["provoz"]["kultura"], o["opravy"]["kultura"], o["investice"]["kultura"] = bezne, opravy, [None] * 4 + [investice]
        return o
    s = srovnani_obci.sestav(_data(obec("00247618", 1000, 5000, 600), obec("a", 900, None, 0), obec("b", 1000, 0, 0)))[1]
    k = next(x for x in s["hodnota"] if x["klic"] == "kultura")
    assert (k["hodnota"], k["median"], k["slozky"]) == (4, 9, {"opravy": 6, "investice": 50}) and k["otazka"]
    assert k["poznamka"] is None                 # s opravami 10 proti 10, tedy ne víc


def test_kultura_trebone_bez_oprav_je_pod_stredem():
    u = next(u for u in json.loads((KOREN / "data" / "ukazatele.json").read_text(encoding="utf-8")) if u["id"] == "sluzby-obce")
    k = {x["klic"]: x for x in u["hodnota"]}
    assert (k["kultura"]["hodnota"], k["kultura"]["median"], k["kultura"]["slozky"]["opravy"]) == (1232, 2058, 1415)
    assert (k["sport"]["hodnota"], k["sport"]["median"], k["sport"]["slozky"]) == (1481, 1075, {"opravy": 56, "investice": 17246})
    assert k["kultura"]["poznamka"] and k["skolstvi"]["poznamka"] and not k["sport"]["poznamka"] and not k["socialni"]["poznamka"]
    assert (k["doprava"]["hodnota"], k["doprava"]["slozky"]["opravy"]) == (1272, None)


def test_obce_s_podobnymi_prijmy_se_srovnavaji_podilem():
    """Ondřej 24. 12. 2026: srovnání i podle vlastních příjmů bez dotací, přepočet na obyvatele u větších měst zkresluje."""
    def prijem(ico, dane, nedane=0):
        return {"ico": ico, "nazev": ico, "dane": [dane] * 5, "nedane": [nedane] * 5, "kapitalove": [0] * 5,
                "transfery": [10 ** 9] * 5, "pronajem": [nedane] * 5, "transfery_bezne": [dane] * 5, "transfery_kapitalove": [400] * 5}
    velka = {**_obec("velka", [100] * 5, 60), "obyvatel": 20000}
    d = {**_data(_obec("00247618", [100] * 5, 50), _obec("chuda", [100] * 5, 50), velka), "do_obyvatel": 9999}
    prijmy = {"roky": d["roky"], "obce": [prijem("00247618", 600, 400), prijem("chuda", 500), prijem("velka", 1200)]}
    p, s, bezne, celkove = srovnani_obci.sestav(d, prijmy)[2:]
    # Třeboň: běžné 600+400+600, celkové navíc 400 investičních dotací; skupina jsou stejně velké obce, velká město jen vedle
    assert (bezne["prijmy"]["castka"], celkove["prijmy"]["castka"]) == (1600, 2000)
    b, c = (next(x for x in u["hodnota"] if x["klic"] == "odpady") for u in (bezne, celkove))
    assert (b["hodnota"], b["median"], b["obci"], b["podobne_prijmy"]) == (3.1, 4.1, 2, {"median": 2.8, "obci": 2})
    assert (c["hodnota"], c["median"]) == (2.5, 3.0)
    assert (p["celkem"], p["obci"], p["poradi"], p["pronajem"]["podil"]) == (1000, 2, 1, 40)      # dotace se nepočítají
    assert s["skupina"]["obci"] == 2 and s["skupina"]["do"] == 20000                                # chudá obec sem nepatří
    odpady = next(x for x in s["hodnota"] if x["klic"] == "odpady")
    assert (odpady["hodnota"], odpady["median"]) == (5.0, 5.0)
    d["roky"] = [2020, 2021, 2022, 2023, 2024]
    with pytest.raises(ValueError):
        srovnani_obci.sestav(d, prijmy)


def test_skutecne_prijmy_a_najem_lazni():
    u = {x["id"]: x for x in json.loads((KOREN / "data" / "ukazatele.json").read_text(encoding="utf-8"))}
    p = u["prijmy-obce"]
    assert (p["hodnota"], p["median"], p["poradi"], p["pronajem"]["podil"]) == (59090, 32234, 1, 35)
    n = srovnani_obci.najem_lazni(KOREN)
    text = (KOREN / "raw" / "rozpocet" / str(n["rok"]) / "rozpocet" / f"strana-{n['strana']}.txt").read_text(encoding="utf-8")
    assert n["citace"] in text and n["citace"].endswith(f"{n['hodnota']:,}".replace(",", " ") + ",00")


def test_celkove_prijmy_trebone_sedi_se_zaverecnym_uctem():
    """530 160 439,80 Kč je celkový příjem po konsolidaci ze závěrečného účtu 2025."""
    u = {x["id"]: x for x in json.loads((KOREN / "data" / "ukazatele.json").read_text(encoding="utf-8"))}
    assert abs(u["sluzby-celkove-prijmy"]["prijmy"]["castka"] - 530160439.80) < 5
    b = u["sluzby-bezne-prijmy"]
    assert b["odecteno"]["hodnota"] == 90160823 + 32765205 and b["prijmy"]["castka"] == 518412813 and b["prijmy"]["zaklad"] == 518412813 - 122926028
    mesto = next(x for x in b["hodnota"] if x["klic"] == "celkove_bezne")
    assert (mesto["hodnota"], mesto["median"], b["odecteno"]["s_najmem"]) == (67.3, 70.7, 51.3)
    assert u["sluzby-celkove-prijmy"]["odecteno"] is None      # celkové příjmy zůstávají úplné
    for i in ("sluzby-obce", "sluzby-bezne-prijmy", "sluzby-celkove-prijmy"):
        assert all(x["obci"] <= 143 and x["podobne_prijmy"]["obci"] <= 58 for x in u[i]["hodnota"])


def test_najem_lazni_za_jiny_rok_se_neodecte():
    d, p = srovnani_obci.nacti(KOREN), srovnani_obci.nacti_prijmy(KOREN)
    n = srovnani_obci.najem_lazni_skutecnost(KOREN)
    with pytest.raises(ValueError):
        srovnani_obci.sestav(d, p, None, {**n, "rok": n["rok"] - 1})
