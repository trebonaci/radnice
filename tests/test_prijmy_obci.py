"""Příjmy obcí z FIN 2-12 M (pipeline/zdroje/prijmy_obci.py) bez sítě, na malém vzorku."""
import io
import json
import zipfile

import pytest

from pipeline.zdroje import prijmy_obci as po

HLAVICKA = ('"""Výkaz"""ZC_VYKAZ:ZC_VYKAZ;"""Tabulka výkazu"""ZC_VTAB:ZC_VTAB;"""Fiskální období"""0FISCPER:0FISCPER;'
            '"""Účetní jednotka"""ZC_UCJED:ZC_UCJED;"""IČO"""ZC_ICO:ZC_ICO;"""Kraj"""/BIC/ZC_KRAJ:ZC_KRAJ;'
            '"""NUTS"""/BIC/ZC_NUTS:ZC_NUTS;"""Typ"""CI_TYPE:0CI_TYPE;"""Paragraf"""FUNC_AREA:0FUNC_AREA;'
            '"""Položka"""/BIC/ZCMMT_ITM:ZCMMT_ITM;"""Rozpočet"""KYF_0001:ZU_ROZSCH;"""Upravený"""KYF_0002:ZU_ROZPZM;'
            '"""Výsledek"""KYF_0003:ZU_ROZKZ;"""Příznak"""/BIC/ZC_FCOPY:ZC_FCOPY')
HLAVICKA_CISELNIK = ('"/BIC/ZC_UCJED Účetní jednotka";"DATETO Platí do";"/BIC/ZC_ICO IČO";'
                     '"/BIC/ZC_DUIF Druh účetní jednotky";"TXTXL Dlouhý text"')


@pytest.fixture(autouse=True)
def male_prahy(monkeypatch):
    monkeypatch.setattr(po, "MIN_JEDNOTEK", 3)


def radek(ico, polozka, vysledek, rok=2025, tab="000100", typ="2", paragraf="0000", ucjed=None):
    return f"051;{tab};{rok}012;{ucjed or '1' + ico};{ico};CZ031;CZ0313;{typ};{paragraf};{polozka};0.00 ;0.00 ;{vysledek} ;"


def zip_z(radky, rok=2025, zaverecny=None):
    n = zaverecny if zaverecny is not None else len(radky)
    text = "\n".join([HLAVICKA, *radky, f"ZZZ;;0000000;;00000000;;;0;;;0.00 ;0.00 ;{n}.00 ;"]) + "\n"
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr(f"FINM201_{rok}012.csv", text)
        z.writestr(f"FINM202_{rok}012.csv", "nesouvisi\n")
    return b.getvalue()


def vzorek(rok=2025):
    return [
        radek("00247618", "1111", "100.50", rok), radek("00247618", "1511", "50.25-", rok),
        radek("00247618", "2132", "10.05", rok), radek("00247618", "2141", "1.00", rok),
        radek("00247618", "3111", "3.00", rok), radek("00247618", "4116", "20.00", rok),
        radek("00247618", "4134", "5.00", rok),
        radek("00247618", "5011", "999.00", rok, tab="000200", typ="3"),       # výdaj se nepočítá
        radek("11111111", "1111", "1000.00", rok), radek("11111111", "2132", "1.00", rok),   # kraj
        radek("22222222", "1111", "7.00", rok),                                   # malá obec
    ]


def test_halere_a_zaokrouhleni():
    assert po.halere("123.45 ") == 12345
    assert po.halere("0.5") == 50
    assert po.halere("123.45-") == -12345
    with pytest.raises(po.ChybaPrijmu):
        po.halere("abc")
    assert po.kc(12350) == 124 and po.kc(12349) == 123 and po.kc(-12350) == -124


def test_secti_rok_podle_trid_a_pronajmu():
    s = po.secti_rok(zip_z(vzorek()), 2025)
    t = s["00247618"]
    assert t == {"dane": 5025, "nedane": 1105, "kapitalove": 300,
                 "transfery": 2500, "pronajem": 1005, "prevody_fondy": 500,
                 "transfery_bezne": 2000, "transfery_kapitalove": 0}
    assert s["11111111"]["dane"] == 100000


def test_transfery_bezne_a_kapitalove():
    radky = vzorek() + [radek("00247618", "4216", "7.00"), radek("00247618", "4122", "3.00")]
    t = po.secti_rok(zip_z(radky), 2025)["00247618"]
    assert t["transfery_bezne"] == 2300 and t["transfery_kapitalove"] == 700 and t["prevody_fondy"] == 500
    assert t["transfery"] == 3500 == t["transfery_bezne"] + t["transfery_kapitalove"] + t["prevody_fondy"]
    with pytest.raises(po.ChybaPrijmu, match="mimo podseskupení 41 a 42"):
        po.secti_rok(zip_z(vzorek() + [radek("00247618", "4311", "1.00")]), 2025)


def test_vadne_soubory():
    with pytest.raises(po.ChybaPrijmu, match="neúplný"):
        po.secti_rok(zip_z(vzorek(), zaverecny=3), 2025)
    with pytest.raises(po.ChybaPrijmu, match="období"):
        po.secti_rok(zip_z(vzorek(2024)), 2025)
    with pytest.raises(po.ChybaPrijmu, match="dvojitý"):
        po.secti_rok(zip_z(vzorek() + [radek("00247618", "1111", "1.00")]), 2025)
    with pytest.raises(po.ChybaPrijmu, match="mimo třídy"):
        po.secti_rok(zip_z(vzorek() + [radek("00247618", "5999", "1.00")]), 2025)
    with pytest.raises(po.ChybaPrijmu, match="není ZIP"):
        po.secti_rok(b"nic", 2025)
    with pytest.raises(po.ChybaPrijmu, match="jen 2 jednotek"):
        po.secti_rok(zip_z([radek("00247618", "1111", "1.00"), radek("11111111", "1111", "1.00")]), 2025)


def ciselnik(radky):
    return ("\n".join([HLAVICKA_CISELNIK, *(";".join(f'"{c}"' for c in r) for r in radky)]) + "\n").encode()


CISELNIK = ciselnik([
    ("1", "20251231", "00247618", "04", "Město Třeboň"),
    ("1", "20201231", "00247618", "04", "Staré jméno"),
    ("2", "20251231", "11111111", "03", "Jihočeský kraj"),
    ("3", "20251231", "22222222", "04", "Obec Malá"),
])


def test_ciselnik_a_nazev():
    c = po.nacti_ciselnik(CISELNIK)
    assert c["00247618"]["nazev"] == "Město Třeboň" and c["11111111"]["druhy"] == {"03"}
    assert po.kratky_nazev("Statutární město Kladno") == "Kladno"
    assert po.kratky_nazev("Hlavní město Praha") == "Praha"
    assert po.kratky_nazev("Městys Křivoklát") == "Křivoklát"


def test_vytah_jen_obce_nad_prahem(monkeypatch):
    monkeypatch.setattr(po, "PRAH_HALERE", 1000)
    roky = [2024, 2025]
    soucty = {2024: po.secti_rok(zip_z(vzorek(2024), 2024), 2024), 2025: po.secti_rok(zip_z(vzorek()), 2025)}
    soucty[2024].pop("00247618")
    v = po.sestav_vytah(soucty, po.nacti_ciselnik(CISELNIK), roky)
    assert [o["ico"] for o in v] == ["00247618"]        # kraj ani malá obec ne
    assert v[0]["nazev"] == "Třeboň" and v[0]["dane"] == [None, 50] and v[0]["pronajem"] == [None, 10]


def test_kontrola_trebone(monkeypatch):
    soucty = {2025: po.secti_rok(zip_z(vzorek()), 2025)}
    with pytest.raises(po.ChybaPrijmu, match="kontrola Třeboně 2025.*rozpad"):
        po.zkontroluj_trebon(soucty)
    monkeypatch.setattr(po, "KONTROLA_TREBON", {"rok": 2025, "halere": 5025 + 1105 + 300 + 2500 - 500})
    po.zkontroluj_trebon(soucty)


def priprav(tmp_path, nazvy_obci=()):
    (tmp_path / "raw" / "vydaje_obci").mkdir(parents=True)
    (tmp_path / "raw" / "vydaje_obci" / "manifest.json").write_text(json.dumps(
        {"vykazy": [f"https://x/FinM/{r}_12_Data_CSUIS_FINM.zip" for r in (2024, 2025)]}), encoding="utf-8")
    (tmp_path / "raw" / "vydaje_obci" / "obce.json").write_text(json.dumps(
        {"obce": [{"ico": i, "nazev": n} for i, n in nazvy_obci]}), encoding="utf-8")


def test_stahni_ulozi_vytah_a_manifest(tmp_path, monkeypatch):
    monkeypatch.setattr(po, "PRAH_HALERE", 1000)
    monkeypatch.setattr(po, "KONTROLA_TREBON", {"rok": 2025, "halere": 5025 + 1105 + 300 + 2500 - 500})
    priprav(tmp_path, [("00247618", "Třeboň"), ("22222222", "Malá")])
    zipy = {2024: zip_z(vzorek(2024), 2024), 2025: zip_z(vzorek())}
    chyby = po.stahni(tmp_path, [2024, 2025], ziskej_zip=lambda u: zipy[int(u.split("/")[-1][:4])],
                      ziskej_ciselnik=lambda u: CISELNIK)
    assert chyby == []
    d = json.loads((tmp_path / "raw/prijmy_obci/obce.json").read_text(encoding="utf-8"))
    assert d["roky"] == [2024, 2025] and d["obci"] == 1 and d["obce"][0]["ico"] == "00247618"
    m = json.loads((tmp_path / "raw/prijmy_obci/manifest.json").read_text(encoding="utf-8"))
    assert len(m["vykazy"]["2025"]["sha256_zip"]) == 64 and len(m["ciselnik"]["sha256"]) == 64
    assert [x["ico"] for x in m["chybi_z_vydaju_obci"]] == ["22222222"]
    assert "pod hranicí" in m["chybi_z_vydaju_obci"][0]["duvod"]


def test_chyba_kontroly_nic_neulozi(tmp_path):
    priprav(tmp_path)
    chyby = po.stahni(tmp_path, [2025], ziskej_zip=lambda u: zip_z(vzorek()), ziskej_ciselnik=lambda u: CISELNIK)
    assert len(chyby) == 1 and "kontrola Třeboně" in chyby[0]
    assert not (tmp_path / "raw" / "prijmy_obci").exists()
