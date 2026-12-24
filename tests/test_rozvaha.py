"""Rozvaha města z Monitoru (pipeline/zdroje/rozvaha.py, pipeline/rozvaha.py) bez sítě, na malém vzorku."""
import io
import json
import zipfile

import pytest

from pipeline import rozvaha as rv
from pipeline.zdroje import rozvaha as zr

HLAVICKA = ("ZC_VYKAZ:ZC_VYKAZ;ZC_VTAB:ZC_VTAB;0FISCPER:0FISCPER;ZC_UCJED:ZC_UCJED;ZC_ICO:ZC_ICO;0FM_AREA:0FM_AREA;"
            "ZC_KRAJ:ZC_KRAJ;ZC_NUTS:ZC_NUTS;ZC_POLVYK:ZC_POLVYK;ZSYN_UCET:ZC_SYNUC;ZU_AOBTTO:ZU_AOBTTO;"
            "ZU_AOKORR:ZU_AOKORR;ZU_AONET:ZU_AONET;ZU_MONET:ZU_MONET")


@pytest.fixture(autouse=True)
def male_prahy(monkeypatch):
    monkeypatch.setattr(zr, "MIN_JEDNOTEK", 50)
    monkeypatch.setattr(zr, "MIN_RADKU_MESTA", 10)


def radek(polozka, ucet, brutto, korekce, netto, minule="0.00", ico=zr.ICO, rok=2025, ucjed="1000003509"):
    return f"001;000100;{rok}012;{ucjed};{ico};;CZ031;CZ0313;{polozka};{ucet};{brutto} ;{korekce} ;{netto} ;{minule} "


MESTO = [
    radek("AKTIVA", "-", "5000.00", "1000.00", "4000.00"),
    radek("PASIVA", "-", "0.00", "0.00", "4000.00"),
    radek("A.II.3.", "021", "3000.00", "800.00", "2200.00"),
    radek("A.II.1.", "031", "300.00", "0.00", "300.00"),
    radek("A.II.8.", "042", "50.00", "0.00", "50.00"),
    radek("B.III.11.", "231", "100.10", "0.00", "100.10"),
    radek("B.III.12.", "236", "20.20", "0.00", "20.20"),
    radek("B.III.9.", "241", "0.00", "0.00", "0.00"),
    radek("B.III.4.", "244", "10.00", "0.00", "10.00"),
    radek("B.III.5.", "245", "1.00", "0.00", "1.00"),
    radek("B.II.30.", "381", "7.00", "0.00", "7.00"),
    radek("D.III.4.", "289", "0.00", "0.00", "5.00"),
    radek("D.II.1.", "451", "0.00", "0.00", "0.00"),
    radek("D.III.9.", "326", "0.00", "0.00", "2.50"),
    radek("B.II.24.", "363", "9.00", "0.00", "9.00"),
    radek("D.III.28.", "363", "0.00", "0.00", "7.00"),
    radek("C.I.5.", "406", "0.00", "0.00", "631.00-"),
]


def zip_(rok=2025, mesto=MESTO, jednotek=50, zaverecny=None, obdobi=None):
    cizi = [radek("AKTIVA", "-", "1.00", "0.00", "1.00", ico=f"{i:08d}", ucjed=str(i), rok=rok) for i in range(jednotek)]
    radky = [r.replace(f"{rok}012", obdobi or f"{rok}012") for r in cizi + [m.replace("2025012", f"{rok}012") for m in mesto]]
    n = len(radky) if zaverecny is None else zaverecny
    radky.append(f"ZZZ;;0000000;;00000000;;;;;;0.00 ;0.00 ;0.00 ;{n}.00 ")
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr(f"ROZV1_{rok}012.csv", "﻿" + HLAVICKA + "\r\n" + "\r\n".join(radky) + "\r\n")
        z.writestr(f"ROZV2_{rok}012.csv", HLAVICKA + "\r\n" + "ZZZ;;0000000;;00000000;;;;;;0.00 ;0.00 ;0.00 ;0.00 \r\n")
    return b.getvalue()


def test_cislo_zaporne_znamenko_na_konci():
    assert zr.cislo("631989653.97-") == -631989653.97 and zr.cislo("12.50 ") == 12.5


def test_hlavicka_podle_nazvu_ne_podle_poradi():
    obracene = ";".join(reversed(HLAVICKA.split(";")))
    idx = zr.sloupce(obracene)
    assert idx["netto"] == 1 and idx["ico"] == 9
    with pytest.raises(zr.ChybaRozvahy, match="chybí sloupce"):
        zr.sloupce(HLAVICKA.replace("ZU_AONET:ZU_AONET", "JINE:JINE"))


def test_vyber_radky_mesta_a_kontroly_uplnosti():
    hlavicka, radky, pocet = zr.vyber_radky(zip_(), 2025)
    assert len(radky) == len(MESTO) and pocet == 51
    with pytest.raises(zr.ChybaRozvahy, match="neúplný"):
        zr.vyber_radky(zip_(zaverecny=5), 2025)
    with pytest.raises(zr.ChybaRozvahy, match="neúplný"):
        zr.vyber_radky(zip_(jednotek=10), 2025)
    with pytest.raises(zr.ChybaRozvahy, match="období"):
        zr.vyber_radky(zip_(obdobi="2025011"), 2025)
    with pytest.raises(zr.ChybaRozvahy, match="není ZIP"):
        zr.vyber_radky(b"neni zip", 2025)


def test_nevyrovnana_rozvaha_a_dvojity_radek():
    h = HLAVICKA
    with pytest.raises(zr.ChybaRozvahy, match="není vyrovnaná"):
        zr.rozloz_radky(h, [radek("AKTIVA", "-", "1", "0", "10.00"), radek("PASIVA", "-", "0", "0", "11.00")])
    with pytest.raises(zr.ChybaRozvahy, match="dvojitý"):
        zr.rozloz_radky(h, MESTO + [MESTO[2]])


def test_url_z_katalogu_ne_hadana():
    sada = {"distribuce": [{"iri": "x/sluzba-distribuce"},
                           {"iri": "x/csv", "soubor_ke_stažení": "https://example.cz/a.zip"}]}
    assert zr.url_souboru(2025, lambda u: sada)[1] == "https://example.cz/a.zip"
    with pytest.raises(zr.ChybaRozvahy, match="distribuce"):
        zr.url_souboru(2025, lambda u: {"distribuce": []})


def stahni(tmp_path, roky=(2025,), **kw):
    sada = {"distribuce": [{"iri": "x/csv", "soubor_ke_stažení": "https://example.cz/r.zip"}]}
    return zr.stahni(tmp_path, roky, ziskej_zip=lambda u: zip_(), ziskej_json=lambda u: sada, **kw)


def test_stahni_uklada_jen_mesto_a_manifest(tmp_path):
    assert stahni(tmp_path) == []
    text = (tmp_path / "raw/rozvaha/2025.csv").read_text(encoding="utf-8")
    assert text.count("\n") == len(MESTO) + 1 and "00000001" not in text
    m = json.loads((tmp_path / "raw/rozvaha/manifest.json").read_text())["2025"]
    assert m["url"] == "https://example.cz/r.zip" and len(m["sha256_zip"]) == 64 and m["radku_mesta"] == len(MESTO)
    assert not list((tmp_path / "raw/rozvaha").glob("*.zip"))


def test_chyba_jednoho_roku_nezastavi_ostatni(tmp_path):
    sada = {"distribuce": [{"iri": "x/csv", "soubor_ke_stažení": "https://example.cz/r.zip"}]}

    def zip_roku(url):
        return b"x" if "2024" in url else zip_()
    def katalog(iri):
        return {"distribuce": [{"iri": "x/csv", "soubor_ke_stažení": f"https://example.cz/{iri[-20:]}.zip"}]}
    chyby = zr.stahni(tmp_path, (2024, 2025), ziskej_zip=zip_roku, ziskej_json=katalog)
    assert len(chyby) == 1 and "2024" in chyby[0]
    assert (tmp_path / "raw/rozvaha/2025.csv").exists() and not (tmp_path / "raw/rozvaha/2024.csv").exists()


def vystup(tmp_path):
    assert stahni(tmp_path) == []
    majetek, chyby = rv.nacti(tmp_path)
    assert chyby == []
    return majetek


def test_hodnoty_roku_a_soucty(tmp_path):
    z, = vystup(tmp_path)
    assert z["rok"] == 2025 and z["aktiva_celkem"]["hodnota"] == 4000.0
    assert z["stavby"]["netto"]["hodnota"] == 2200.0 and z["stavby"]["brutto"]["hodnota"] == 3000.0
    assert z["stavby"]["netto"]["sloupec"].startswith("ZU_AONET") and z["stavby"]["brutto"]["sloupec"].startswith("ZU_AOBTTO")
    assert z["pozemky"]["netto"]["hodnota"] == 300.0 and z["nedokonceny_majetek"]["netto"]["hodnota"] == 50.0
    penize = z["penize_na_uctech"]
    assert penize["soucet"]["hodnota"] == 131.3 and [c["ucet"] for c in penize["ucty"]] == list(rv.UCTY_PENIZE)
    # 241 je ve výkazu s nulou → 0.0, ne null
    assert next(c for c in penize["ucty"] if c["ucet"] == "241")["hodnota"] == 0.0
    assert all(c["strana"] == "aktiva" and c["rok"] == 2025 and c["polozka_vykazu"] for c in penize["ucty"])
    assert rv.zkontroluj([z]) == []


def test_chybejici_radek_je_null_a_soucet_null(tmp_path):
    z, = vystup(tmp_path)
    dluh = z["dluh"]
    c281 = next(c for c in dluh["ucty"] if c["ucet"] == "281")
    assert c281["hodnota"] is None and "není to nula" in c281["poznamka"]
    assert dluh["soucet"]["hodnota"] is None and any("281" in p for p in z["poznamky"])
    assert next(c for c in dluh["ucty"] if c["ucet"] == "289")["hodnota"] == 5.0
    assert rv.zkontroluj([z]) == []


def test_ucet_se_rozlisuje_podle_strany(tmp_path):
    # účet 363 je v aktivech (9.00) i v pasivech (7.00); dluh bere jen pasiva
    radky = zr.rozloz_radky(HLAVICKA, MESTO)
    assert rv._radek(radky, "aktiva", "363")["netto"] == 9.0
    assert rv._radek(radky, "pasiva", "363")["netto"] == 7.0
    assert rv.strana("C.I.5.") == "pasiva" and rv.strana("AKTIVA") == "aktiva"


def test_soucet_pouziva_desetinna_cisla_presne():
    c = [{"hodnota": 0.1, "ucet": "a"}, {"hodnota": 0.2, "ucet": "b"}]
    assert rv.soucet(c) == (0.3, None)
    assert rv.soucet(c + [{"hodnota": None, "ucet": "c"}])[0] is None


def test_kontrola_odhali_spatny_soucet(tmp_path):
    z, = vystup(tmp_path)
    z["penize_na_uctech"]["soucet"]["hodnota"] += 1
    assert any("součet penize_na_uctech" in c for c in rv.zkontroluj([z]))
