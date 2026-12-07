"""Komentář k dodatku (7. 12. 2026): AI věta s doslovnou citací; kód hlídá citaci, čísla a osobní údaje."""
import json

from pipeline import komentare_dodatku as k
from pipeline.ai import Brana
from pipeline.zdroje import prilohy_smluv

URYVEK = ("Tímto dodatkem se mění termín dokončení díla z důvodu nepříznivého počasí. "
          "Nový termín dokončení je 30. 6. 2027. Cena díla se nemění.")


def _raw(text=URYVEK):
    return {"rs-1": {"url": "https://smlouvy.gov.cz/smlouva/1", "uryvky_dodatku": True,
                     "soubory": [{"url": "https://smlouvy.gov.cz/smlouva/soubor/9/d.pdf", "sha256": "abc",
                                  "uryvky": [], "uryvky_dodatku": [{"strana": 1, "text": text}]}]}}


def _brana(odpoved: dict):
    konf = {"max_volani_za_beh": 5, "poskytovatele": {"claude_cli": {"vyrobce": "anthropic", "secret": "T"}},
            "role": {"anotace": [{"poskytovatel": "claude_cli", "model": "sonnet"}]}}
    return Brana(konf, env={"T": "x"}, adaptery={"claude_cli": lambda *a: json.dumps(odpoved, ensure_ascii=False)})


def _koren(tmp_path, raw):
    (tmp_path / "raw" / "smlouvy").mkdir(parents=True)
    (tmp_path / "raw" / "smlouvy" / "terminy.json").write_text(json.dumps(raw), encoding="utf-8")
    (tmp_path / "anotace").mkdir()
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "smlouvy.json").write_text(json.dumps(
        [{"id": "rs-1", "predmet": "Oprava mostu - dodatek č. 1", "datum_uzavreni": "2026-11-20"}]), encoding="utf-8")
    return tmp_path


def test_platny_komentar_se_ulozi_s_citaci_a_puvodem(tmp_path):
    koren = _koren(tmp_path, _raw())
    b = _brana({"komentar": "Posouvá termín dokončení na 30. 6. 2027 kvůli počasí, cena se nemění.",
                "citace": "Nový termín dokončení je 30. 6. 2027."})
    nove, chyby = k.dopln(koren, b)
    assert nove == 1 and not chyby
    ulozeno = k.nacti(koren / "anotace" / "dodatky.yaml")["rs-1"]
    assert ulozeno["komentar_ai"] is True and ulozeno["poskytovatel"] == "claude_cli"
    assert ulozeno["url"].endswith("#page=1")
    # podruhé se stejný dodatek nepíše znovu
    assert k.dopln(koren, b) == (0, [])


def test_citace_mimo_zdroj_se_neulozi(tmp_path):
    koren = _koren(tmp_path, _raw())
    b = _brana({"komentar": "Posouvá termín dokončení.", "citace": "termín se prodlužuje o tři měsíce"})
    nove, chyby = k.dopln(koren, b)
    assert nove == 0 and "citace" in chyby[0]


def test_cislo_ktere_ve_zdroji_neni_se_neulozi(tmp_path):
    koren = _koren(tmp_path, _raw())
    b = _brana({"komentar": "Prodlužuje termín o 90 dní.", "citace": "Nový termín dokončení je 30. 6. 2027."})
    nove, chyby = k.dopln(koren, b)
    assert nove == 0 and "čísla mimo zdroj" in chyby[0]


def test_bez_poskytovatele_se_krok_preskoci(tmp_path):
    koren = _koren(tmp_path, _raw())
    b = Brana({"poskytovatele": {"claude_cli": {"vyrobce": "anthropic", "secret": "T"}},
               "role": {"anotace": [{"poskytovatel": "claude_cli", "model": "sonnet"}]}}, env={})
    assert k.dopln(koren, b) == (0, [])


def test_pro_dodatek_jen_kdyz_citace_sedi():
    kom = {"rs-1": {"komentar": "Posouvá termín.", "citace": "Nový termín dokončení je 30. 6. 2027.", "url": "u"}}
    assert k.pro_dodatek("rs-1", kom, _raw())["text"] == "Posouvá termín."
    assert k.pro_dodatek("rs-1", kom, _raw("Jiný text dodatku o ceně.")) is None


def test_dodatky_ke_stazeni_z_prehledu_a_karet():
    zpravy = [{"id": "zprava-rs-5", "druh": "dodatek", "datum": "2026-11-01",
               "zdroje": [{"url": "https://smlouvy.gov.cz/smlouva/5"}]},
              {"id": "zprava-rs-6", "druh": "smlouva", "datum": "2026-11-02",
               "zdroje": [{"url": "https://smlouvy.gov.cz/smlouva/6"}]}]
    projekty = [{"casti": [{"role": "projekt", "dodatky": [{"zdroj_id": "rs-7", "url": "https://smlouvy.gov.cz/smlouva/7"}]}]}]
    assert dict(prilohy_smluv.dodatky_ke_stazeni(projekty, zpravy)) == {
        "rs-5": "https://smlouvy.gov.cz/smlouva/5", "rs-7": "https://smlouvy.gov.cz/smlouva/7"}


def test_uryvky_dodatku_bez_osobnich_udaju():
    strany = ["Smluvní strany se dohodly na změně předmětu díla. Zastoupený jednatelem, bytem Husova 1."]
    u = prilohy_smluv.uryvky(strany, prilohy_smluv.RE_KLIC_DODATKU)
    assert u and "Husova" not in u[0]["text"] and "dohodly" in u[0]["text"]


def test_jmeno_fyzicke_osoby_bez_titulu_se_neulozi(tmp_path):
    koren = _koren(tmp_path, _raw("Tímto dodatkem se mění nájemné pro Jana Nováka od 1. 1. 2027."))
    b = _brana({"komentar": "Mění nájemné pro Jana Nováka.", "citace": "se mění nájemné pro Jana Nováka"})
    nove, chyby = k.dopln(koren, b)
    assert nove == 0 and "jméno" in chyby[0]


def test_desetinna_carka_se_nezamieni():
    ur = [{"strana": 1, "url": "u", "text": "Tímto dodatkem se cena díla zvyšuje o 1,5 %."}]
    _, chyby = k.zkontroluj("Cena díla se zvyšuje o 15 %.", "cena díla zvyšuje o 1,5 %", ur, {"zastupitele": [], "urednici": []})
    assert any("čísla mimo zdroj" in c for c in chyby)
    _, chyby = k.zkontroluj("Cena díla se zvyšuje o 1,5 %.", "cena díla zvyšuje o 1,5 %", ur, {"zastupitele": [], "urednici": []})
    assert not chyby
