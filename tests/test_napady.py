"""Nápady občanů z mapy na trebonaci.cz (#350): stažení a vazba na položky zásobníku."""
import json
from datetime import date

from pipeline import zasobnik
from pipeline.zdroje import napady


def odpoved(n=12):
    return [{"id": i, "tema": f"Nápad &#8222;{i}&#8220;", "jmeno": "Jan Novák", "popis": "dlouhý text",
             "kategorie": "napad", "stav": "navrzeno", "stav_label": "Navrženo", "oblast_label": "Doprava",
             "created_ts": 1765000000, "lat": 49.0041234567, "lng": 14.7701234567, "votes": 3,
             "discussion_count": 2, "discussion": [{"text": "x"}]} for i in range(n, 0, -1)] + \
           [{"id": 999, "tema": "Výmol", "kategorie": "naprava", "lat": 49, "lng": 14}]


def test_stazeni_jen_omezena_pole(tmp_path):
    assert napady.stahni(tmp_path, lambda u: json.dumps(odpoved()).encode(), date(2026, 12, 14)) == []
    data = json.loads((tmp_path / "raw/napady/napady.json").read_text())
    assert len(data) == 12 and data[0]["id"] == 1                      # závada vynechána, seřazeno
    assert data[0]["nazev"] == "Nápad „1“"                              # HTML entity rozbalené
    assert set(data[0]) == {"id", "nazev", "stav", "stav_nazev", "oblast_nazev", "datum", "podpora", "diskuse", "bod"}
    assert "Novák" not in json.dumps(data, ensure_ascii=False)         # jméno podatele se neukládá
    assert data[0]["bod"] == [14.770123, 49.004123] and data[0]["podpora"] == 3
    m = json.loads((tmp_path / "raw/napady/manifest.json").read_text())
    assert m["polozek"] == 12 and m["stazeno"] == "2026-12-14"


def test_chyba_ponecha_data(tmp_path):
    assert napady.stahni(tmp_path, lambda u: json.dumps(odpoved()).encode()) == []
    for spatne in (b"<html>", json.dumps({"a": 1}).encode(), json.dumps(odpoved(3)).encode(),
                   json.dumps([{"id": "x", "tema": "A"}] * 12).encode()):
        chyby = napady.stahni(tmp_path, lambda u, s=spatne: s)
        assert chyby and "ponechána předchozí data" in chyby[0]
    assert len(json.loads((tmp_path / "raw/napady/napady.json").read_text())) == 12


def test_vazba_polozky_na_napad():
    zverejnene = {5: {"id": 5, "nazev": "Chodník k nádraží", "stav": "v_zasobniku", "stav_nazev": "V zásobníku",
                      "podpora": 7, "diskuse": 1}}
    p = {"id": "nadrazni", "nazev": "Nádražní", "oblast": "doprava", "vazby": {"hledat": ["Nádražní"]}, "napady": [5]}
    assert zasobnik.zkontroluj([p], {}, zverejnene) == []
    v = zasobnik.napady_polozky(p, zverejnene)
    assert v == [{"id": 5, "nazev": "Chodník k nádraží", "stav": "v_zasobniku", "stav_nazev": "V zásobníku",
                  "podpora": 7, "diskuse": 1, "url": "https://trebonaci.cz/nase-priority/#napad-5",
                  "jistota": "nase_propojeni"}]
    assert any("mezi zveřejněnými" in c for c in zasobnik.zkontroluj([p | {"napady": [6]}], {}, zverejnene))
    assert any("nejsou stažené" in c for c in zasobnik.zkontroluj([p], {}, None))
    assert any("není číslo" in c for c in zasobnik.zkontroluj([p | {"napady": ["x"]}], {}, zverejnene))
    assert zasobnik.napady_polozky({"id": "bez"}, None) == []


def test_vazby_napadu_a_odvozeny_stav():
    from pipeline import napady_vazby
    n = lambda i: {"id": i}
    zas = [{"typ": "polozka", "id": "a", "nazev": "A", "faze": "zasobnik", "napady": [n(5)]},
           {"typ": "polozka", "id": "b", "nazev": "B", "faze": "stavba", "napady": [n(5), n(7)]},
           {"typ": "polozka", "id": "c", "nazev": "C", "faze": "zasobnik", "napady": []},
           {"typ": "namet", "id": "sprm-1"}]
    v = napady_vazby.sestav(zas)
    assert [x["napad_id"] for x in v] == [5, 7]
    assert v[0]["stav_odvozeny"] == "realizuje_se" and v[0]["stav_nazev"] == "Realizuje se"   # nejdál pokročilý
    assert [p["id"] for p in v[0]["projekty"]] == ["a", "b"]
    assert v[0]["projekty"][0]["url"] == "https://radnice.trebonaci.cz/priprava-a"
    assert v[0]["projekty"][0]["jistota"] == "nase_propojeni"
    assert napady_vazby.sestav([{"typ": "polozka", "id": "d", "nazev": "D", "faze": "realizovano",
                                 "napady": [n(1)]}])[0]["stav_odvozeny"] == "hotovo"


def test_vazby_napadu_z_karty_investice():
    """#350: nápad propojený s kartou investice – stav podle fáze karty, odkaz na /<id>."""
    from pipeline import napady_vazby
    n = lambda i: {"id": i}
    zas = [{"typ": "polozka", "id": "a", "nazev": "A", "faze": "zasobnik", "napady": [n(5)]}]
    proj = [{"id": "x", "nazev": "X", "faze": "pripravuje_se", "napady": [n(9)]},
            {"id": "y", "nazev": "Y", "faze": "probiha", "napady": [n(5)]},
            {"id": "z", "nazev": "Z", "faze": "dokonceno"}]
    v = {x["napad_id"]: x for x in napady_vazby.sestav(zas, proj)}
    assert v[9]["stav_odvozeny"] == "v_akcnim_planu" and v[9]["projekty"][0]["url"] == "https://radnice.trebonaci.cz/x"
    assert v[5]["stav_odvozeny"] == "realizuje_se" and [p["druh"] for p in v[5]["projekty"]] == ["zasobnik", "investice"]
    assert napady_vazby.sestav([], [{"id": "h", "nazev": "H", "faze": "dokonceno",
                                    "napady": [n(1)]}])[0]["stav_odvozeny"] == "hotovo"


def test_kontrola_napadu_spolecna():
    from pipeline import zasobnik
    assert zasobnik.chyby_napadu("projekt p", [1], {1: {}}) == []
    assert zasobnik.chyby_napadu("projekt p", [2], {1: {}}) == ["projekt p: nápad 2 mezi zveřejněnými nápady není"]
    assert zasobnik.chyby_napadu("projekt p", [1], None)[0].endswith("nejsou stažené (raw/napady/napady.json)")


def test_chybne_id_napadu_u_investice_jen_nahlasi(tmp_path, monkeypatch):
    """Úklid #326 (nález Codexu v #363): nečíselné id nápadu u karty investice je chyba kontroly, ne pád."""
    from pipeline import projekty, zasobnik
    monkeypatch.setattr(projekty, "nacti_projekty", lambda koren: [
        {"id": "p", "nazev": "P", "vazby": {"hledat": ["x"]}, "napady": ["x"]}])
    monkeypatch.setattr(projekty, "nacti_sprm", lambda koren: ({}, []))
    monkeypatch.setattr(zasobnik, "nacti_napady", lambda koren: {1: {"id": 1}})
    monkeypatch.setattr(projekty, "sestav_projekt", lambda p, data: {"id": p["id"]})
    vysledek, chyby = projekty.sestav(tmp_path, {})
    assert any("není číslo" in c for c in chyby) and "napady" not in vysledek[0]


def test_napad_u_automaticke_karty(tmp_path):
    """Automatická karta nemá YAML, vazba na nápad je v config/napady_investic.yaml."""
    from pipeline.projekty import napady_automatickych
    (tmp_path / "config").mkdir()
    cesta = tmp_path / "config/napady_investic.yaml"
    napady_z = {5: {"id": 5, "nazev": "Hřiště", "stav": "bez_stavu"}}
    karty = [{"id": "auto-vz-1", "automaticka": True}, {"id": "rucni"}]
    assert napady_automatickych(tmp_path, karty, napady_z) == []   # bez souboru nic
    cesta.write_text("auto-vz-1: [5]\n", encoding="utf-8")
    assert napady_automatickych(tmp_path, karty, napady_z) == []
    assert karty[0]["napady"][0]["url"] == "https://trebonaci.cz/nase-priority/#napad-5"
    cesta.write_text("auto-vz-1: [6]\nrucni: [5]\n", encoding="utf-8")
    assert len(napady_automatickych(tmp_path, karty, napady_z)) == 1   # neznámý nápad; ruční karta se přeskočí
    assert "napady" not in karty[1]


def test_vazby_automatickych_karet_plati():
    """Karta, která dostane vlastní YAML nebo zanikne, by o vazbu tiše přišla."""
    import yaml
    from pathlib import Path
    koren = Path(__file__).resolve().parent.parent
    vazby = yaml.safe_load((koren / "config/napady_investic.yaml").read_text(encoding="utf-8"))
    karty = {k["id"]: k for k in json.loads((koren / "data/projekty.json").read_text(encoding="utf-8"))}
    for pid, ids in vazby.items():
        assert [n["id"] for n in karty[pid].get("napady", [])] == ids, pid
