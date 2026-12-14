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
                  "podpora": 7, "diskuse": 1, "url": "https://trebonaci.cz/podnety/#napad-5",
                  "jistota": "nase_propojeni"}]
    assert any("mezi zveřejněnými" in c for c in zasobnik.zkontroluj([p | {"napady": [6]}], {}, zverejnene))
    assert any("nejsou stažené" in c for c in zasobnik.zkontroluj([p], {}, None))
    assert any("není číslo" in c for c in zasobnik.zkontroluj([p | {"napady": ["x"]}], {}, zverejnene))
    assert zasobnik.napady_polozky({"id": "bez"}, None) == []
