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
    b = _brana({"komentar": "Posouvá termín dokončení na 30. 6. 2027 kvůli počasí.",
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
    kom = {"rs-1": {"komentar": "Posouvá termín.", "citace": "Nový termín dokončení je 30. 6. 2027.", "url": "u", "verze": k.VERZE}}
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


def test_castka_a_komentar_o_uryvcich_se_neulozi():
    """7. 12. 2026: komentář bez částek (web ukazuje ceny s DPH zvlášť) a bez řečí o úryvcích."""
    ur = [{"strana": 1, "url": "u", "text": URYVEK + " Cena se zvyšuje o 812.585,43 Kč bez DPH."}]
    o = {"zastupitele": [], "urednici": []}
    _, ch = k.zkontroluj("Zvyšuje cenu o 812.585,43 Kč bez DPH.", "Cena se zvyšuje o 812.585,43 Kč bez DPH.", ur, o)
    assert any("částku" in c for c in ch)
    _, ch = k.zkontroluj("Úryvky neuvádějí, co se mění.", "Tímto dodatkem se mění termín", ur, o)
    assert any("úryvcích" in c for c in ch)


def test_prazdny_komentar_se_neptá_znovu_a_nezobrazi(tmp_path):
    koren = _koren(tmp_path, _raw())
    b = _brana({"komentar": "", "citace": ""})
    assert k.dopln(koren, b) == (1, [])
    assert k.dopln(koren, b) == (0, [])
    assert k.pro_dodatek("rs-1", k.nacti(koren / "anotace" / "dodatky.yaml"), _raw()) is None


def test_stara_verze_se_nezobrazi_a_prepise(tmp_path):
    kom = {"rs-1": {"komentar": "Posouvá termín.", "citace": "Nový termín dokončení je 30. 6. 2027.", "url": "u", "verze": 1}}
    assert k.pro_dodatek("rs-1", kom, _raw()) is None


def test_desetinna_carka_se_nezamieni():
    ur = [{"strana": 1, "url": "u", "text": "Tímto dodatkem se cena díla zvyšuje o 1,5 %."}]
    _, chyby = k.zkontroluj("Cena díla se zvyšuje o 15 %.", "cena díla zvyšuje o 1,5 %", ur, {"zastupitele": [], "urednici": []})
    assert any("čísla mimo zdroj" in c for c in chyby)
    _, chyby = k.zkontroluj("Cena díla se zvyšuje o 1,5 %.", "cena díla zvyšuje o 1,5 %", ur, {"zastupitele": [], "urednici": []})
    assert not chyby


def test_cislo_z_nazvu_smlouvy_je_dolozene():
    ur = [{"strana": 1, "url": "u", "text": "Tímto dodatkem se prodlužuje doba plnění o 14 kalendářních dnů."}]
    o = {"zastupitele": [], "urednici": []}
    _, ch = k.zkontroluj("Pátý dodatek (č. 5) prodlužuje dobu plnění o 14 dnů.", "prodlužuje doba plnění o 14 kalendářních dnů", ur, o)
    assert any("čísla mimo zdroj" in c for c in ch)
    _, ch = k.zkontroluj("Pátý dodatek (č. 5) prodlužuje dobu plnění o 14 dnů.", "prodlužuje doba plnění o 14 kalendářních dnů", ur, o,
                         "Sportovní hala - dodatek č. 5")
    assert not ch


def test_cislovka_slovem_mimo_zdroj():
    """Review #324: „pět změnových listů“, ve zdroji jsou vyjmenované listy 10, 11, 12, 13, 14 a 16."""
    ur = [{"strana": 1, "url": "u", "text": "Dodatek č. 3 (ZL č. 10-14 a 16) – podlahy, elektro, klimatizace."}]
    o = {"zastupitele": [], "urednici": []}
    _, ch = k.zkontroluj("Dodatek přidává práce z pěti změnových listů (podlahy, elektro).", "podlahy, elektro, klimatizace", ur, o)
    assert any("číslovky" in c for c in ch)
    _, ch = k.zkontroluj("Dodatek přidává práce ze změnových listů (podlahy, elektro).", "podlahy, elektro, klimatizace", ur, o)
    assert not ch
