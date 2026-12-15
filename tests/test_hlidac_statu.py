"""OCR příloh smluv z Hlídače státu: pipeline/zdroje/hlidac_statu.py."""
import json

import pytest

from pipeline.zdroje import hlidac_statu, prilohy_smluv
from pipeline.zdroje.zapisy_mesta import ChybaZdroje

SOD = "https://smlouvy.gov.cz/smlouva/soubor/55/SOD%20sken.pdf"
TEXT = ("Smlouva o dílo. Smluvní strany: Jan Novák, Lesní 5, 379 01 Třeboň.\f"
        "Článek IV. Termín dokončení díla: 30. 9. 2027. Zhotovitel předá dílo objednateli.\f"
        "Podpisy: Jan Novák")


def _uloz(koren, zaznamy):
    (koren / "raw" / "smlouvy").mkdir(parents=True, exist_ok=True)
    (koren / "raw" / "smlouvy" / "terminy.json").write_text(json.dumps(zaznamy, ensure_ascii=False))


def _nacti(koren):
    return json.loads((koren / "raw" / "smlouvy" / "terminy.json").read_text())


def test_bez_textu():
    assert prilohy_smluv.bez_textu(["", "  \n", " x "])
    assert not prilohy_smluv.bez_textu([])
    assert not prilohy_smluv.bez_textu(["Termín dokončení díla " * 10])


def test_kandidati():
    k = hlidac_statu.je_kandidat
    assert k({"url": SOD, "stran": 3, "uryvky": [], "bez_textu": True})
    assert not k({"url": SOD, "stran": 3, "uryvky": [], "bez_textu": False})
    assert k({"url": SOD, "stran": 3, "uryvky": []})                       # starší záznam bez značky
    assert not k({"url": SOD, "stran": 3, "uryvky": [{"strana": 1, "text": "x"}]})
    assert not k({"url": SOD, "stran": 3, "uryvky": [], "bez_textu": True, "ocr": {"stav": "ok"}})
    assert not k({"url": "x.xlsx", "preskoceno": "není PDF"})


def test_parovani_prilohy():
    detail = {"Prilohy": [{"odkaz": "https://smlouvy.gov.cz/smlouva/soubor/54/A.pdf", "PlainTextContent": "a"},
                          {"odkaz": "https://smlouvy.gov.cz/smlouva/soubor/55/SOD%20sken.pdf", "PlainTextContent": "b"}]}
    assert hlidac_statu.najdi_prilohu(detail, {"url": SOD})["PlainTextContent"] == "b"
    # camelCase a párování podle hashe
    detail = {"prilohy": [{"odkaz": "", "hash": {"algoritmus": "sha256", "Value": "ABC"}, "plainTextContent": "c"}]}
    assert hlidac_statu.najdi_prilohu(detail, {"url": SOD, "sha256": "abc"})["plainTextContent"] == "c"
    # podle názvu souboru
    detail = {"Prilohy": [{"odkaz": None, "nazevSouboru": "SOD sken.pdf", "PlainTextContent": "d"}]}
    assert hlidac_statu.najdi_prilohu(detail, {"url": SOD})["PlainTextContent"] == "d"
    assert hlidac_statu.najdi_prilohu({"Prilohy": []}, {"url": SOD}) is None


def test_strany_textu():
    assert hlidac_statu.strany_textu("a\fb\f", 2) == ["a", "b"]
    assert hlidac_statu.strany_textu("jen jedna", 1) == ["jen jedna"]
    assert hlidac_statu.strany_textu("bez zalomeni", 5) is None


def test_doplni_uryvky_z_ocr_bez_osobnich_udaju(tmp_path):
    _uloz(tmp_path, {"rs-7": {"url": "https://smlouvy.gov.cz/smlouva/7", "verze": 2, "soubory": [
        {"url": SOD, "sha256": "x", "stran": 3, "uryvky": [], "bez_textu": True}]}})
    dotazy = []

    def nacti(i):
        dotazy.append(i)
        return {"Prilohy": [{"odkaz": SOD, "PlainTextContent": TEXT}]}
    pocty, chyby = hlidac_statu.dopln(tmp_path, nacti, pauza=0)
    assert (pocty, chyby, dotazy) == ({"ok": 1}, [], ["7"])
    s = _nacti(tmp_path)["rs-7"]["soubory"][0]
    assert s["uryvky"][0]["strana"] == 2 and "Termín dokončení díla: 30. 9. 2027" in s["uryvky"][0]["text"]
    assert s["ocr"]["stav"] == "ok" and s["ocr"]["url"] == "https://www.hlidacstatu.cz/Detail/7"
    assert "Novák" not in json.dumps(_nacti(tmp_path), ensure_ascii=False)
    # podruhé se už nedotazuje
    dotazy.clear()
    assert hlidac_statu.dopln(tmp_path, nacti, pauza=0) == ({}, []) and dotazy == []


def test_dodatek_a_priprava_dostanou_sve_uryvky(tmp_path):
    _uloz(tmp_path, {"rs-8": {"url": "https://smlouvy.gov.cz/smlouva/8", "uryvky_stupne": True, "soubory": [
        {"url": SOD, "stran": 1, "uryvky": [], "uryvky_stupne": []}]}})
    text = ("Předmětem smlouvy je zpracování dokumentace pro povolení stavby (DPS) v rozsahu přílohy č. 1 smlouvy. "
            "Zhotovitel zpracuje dokumentaci ve třech vyhotoveních a předá ji objednateli v elektronické podobě.")
    pocty, _ = hlidac_statu.dopln(tmp_path, lambda i: {"Prilohy": [{"odkaz": SOD, "PlainTextContent": text}]}, pauza=0)
    assert pocty == {"ok": 1}
    s = _nacti(tmp_path)["rs-8"]["soubory"][0]
    assert s["uryvky_stupne"] and s["uryvky_stupne"][0]["strana"] == 1 and "uryvky_dodatku" not in s


@pytest.mark.parametrize("detail, stav", [
    (None, "nenalezeno"),
    ({"Prilohy": []}, "priloha_nenalezena"),
    ({"Prilohy": [{"odkaz": SOD, "PlainTextContent": "-- anonymizovano serverem HlidacStatu.cz --"}]}, "bez_textu"),
    ({"Prilohy": [{"odkaz": SOD, "PlainTextContent": "Termín dokončení díla do 30. 9. 2027. " * 10}]}, "bez_stran"),
])
def test_stavy_bez_uryvku(tmp_path, detail, stav):
    _uloz(tmp_path, {"rs-9": {"url": "https://smlouvy.gov.cz/smlouva/9", "soubory": [
        {"url": SOD, "stran": 4, "uryvky": [], "bez_textu": True}]}})
    assert hlidac_statu.dopln(tmp_path, lambda i: detail, pauza=0) == ({stav: 1}, [])
    s = _nacti(tmp_path)["rs-9"]["soubory"][0]
    assert s["ocr"]["stav"] == stav and s["uryvky"] == []


def test_odmitnuty_token_zastavi_dalsi_dotazy(tmp_path):
    zaznam = {"soubory": [{"url": SOD, "stran": 2, "uryvky": [], "bez_textu": True}]}
    _uloz(tmp_path, {f"rs-{i}": zaznam | {"url": f"https://smlouvy.gov.cz/smlouva/{i}"} for i in (1, 2)})
    dotazy = []

    def nacti(i):
        dotazy.append(i)
        raise ChybaZdroje("Hlídač státu odmítl přístup (HTTP 401) – zkontrolovat secret HLIDAC_STATU_TOKEN")
    pocty, chyby = hlidac_statu.dopln(tmp_path, nacti, pauza=0)
    assert pocty == {} and len(chyby) == 1 and dotazy == ["1"]
    assert "ocr" not in _nacti(tmp_path)["rs-1"]["soubory"][0]     # zkusí se znovu příští běh


def test_strop_dotazu(tmp_path):
    zaznam = {"soubory": [{"url": SOD, "stran": 2, "uryvky": [], "bez_textu": True}]}
    _uloz(tmp_path, {f"rs-{i}": zaznam | {"url": f"https://smlouvy.gov.cz/smlouva/{i}"} for i in range(5)})
    pocty, _ = hlidac_statu.dopln(tmp_path, lambda i: None, max_smluv=2, pauza=0)
    assert pocty == {"nenalezeno": 2}


def test_bez_tokenu_se_krok_preskoci(monkeypatch, capsys):
    monkeypatch.delenv("HLIDAC_STATU_TOKEN", raising=False)
    assert hlidac_statu.main() == 0 and "není nastaven" in capsys.readouterr().out
