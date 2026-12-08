"""Rozpracování aktivit SPRM (#331): pipeline/sprm_aktivity.py."""
import yaml

from pipeline import sprm_aktivity as sa

EVIDENCE = {1: {"id": 1, "aktivita": "A", "osa_nazev": "Doprava", "opatreni": "1", "stav": "Plánováno"},
            2: {"id": 2, "aktivita": "B", "osa_nazev": "Doprava", "opatreni": "1", "stav": "Hotovo"}}


def kontrola(zaznamy):
    return sa.zkontroluj(zaznamy, EVIDENCE, {"karta"}, {"zas"}, {"6201"}, {"usn-1"})


def dobry(**x):
    z = {"id": 1, "stav": "v_priprave", "typ": "projekt", "garant": "odbor investic", "zdroj": {"url": "https://x"},
         "napojeni": [{"druh": "projekt_id", "hodnota": "karta", "jistota": "nase_propojeni", "potvrzeno": False}]}
    z.update(x)
    return z


def test_platny_zaznam_bez_chyb():
    assert kontrola([dobry()]) == []
    assert kontrola([]) == []


def test_id_stav_typ_a_duplicita():
    chyby = kontrola([dobry(id=99), dobry(id=2, stav="hotovo"), dobry(id=2, typ="jiny")])
    assert any("není v evidenci" in c for c in chyby)
    assert any("není ze škály" in c for c in chyby)
    assert any("typ" in c for c in chyby)
    assert any("duplicitní" in c for c in chyby)


def test_napojeni_musi_existovat_a_mit_jistotu():
    n = {"druh": "zasobnik_id", "hodnota": "chybi", "potvrzeno": False}
    chyby = kontrola([dobry(napojeni=[n, {"druh": "rozpocet_org", "hodnota": "9", "jistota": "nase_propojeni",
                                            "potvrzeno": "ano"}, {"druh": "xx", "hodnota": 1}])])
    assert any("jistota povinná" in c for c in chyby)
    assert sum("neexistuje" in c for c in chyby) == 2
    assert any("potvrzeno musí být" in c for c in chyby)
    assert any("neznámým druhem" in c for c in chyby)


def test_dolozeno_vyzaduje_existujici_doklad():
    n = {"druh": "rozpocet_org", "hodnota": "6201", "jistota": "dolozeno", "potvrzeno": True}
    assert any("vyžaduje doklad" in c for c in kontrola([dobry(napojeni=[n])]))
    assert any("neexistuje" in c for c in kontrola([dobry(napojeni=[{**n, "doklad": "usn-X"}])]))
    assert kontrola([dobry(stav="v_realizaci", napojeni=[{**n, "doklad": "usn-1"}])]) == []


def test_stav_bez_dokladu_neni_dolozeny():
    z = dobry(stav="splneno", zdroj=None)
    assert any("bez dokladu" in c for c in kontrola([z]))
    assert any("chybí zdroj" in c for c in kontrola([dobry(zdroj=None)]))


def test_cil_se_v_prvnim_kole_nevyplnuje():
    assert any("cil" in c for c in kontrola([dobry(cil="do 2030")]))


def test_sestaveni_spoji_evidenci_s_vrstvou(tmp_path):
    (tmp_path / "data").mkdir()
    (tmp_path / "data/sprm_aktivity.yaml").write_text(yaml.safe_dump({"aktivity": [dobry(id=2)]}), encoding="utf-8")
    vystup = {"projekty": [{"id": "karta"}], "zasobnik": [], "rozpoctova_opatreni": [], "usneseni": [],
              "smlouvy": [], "zakazky": []}
    radky, chyby = sa.sestav(tmp_path, vystup, EVIDENCE)
    assert chyby == []
    assert radky[0]["stav_v_evidenci"] == "Hotovo" and radky[0]["stav"] == "v_priprave"
    assert radky[0]["cil"] is None and radky[0]["napojeni"][0]["jistota"] == "nase_propojeni"


def test_chyba_zastavi_sestaveni(tmp_path):
    (tmp_path / "data").mkdir()
    (tmp_path / "data/sprm_aktivity.yaml").write_text(yaml.safe_dump({"aktivity": [dobry(id=99)]}), encoding="utf-8")
    radky, chyby = sa.sestav(tmp_path, {}, EVIDENCE)
    assert radky == [] and chyby


def test_bez_souboru_je_vystup_prazdny(tmp_path):
    assert sa.sestav(tmp_path, {}, {}) == ([], [])
