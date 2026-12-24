"""Skutečný nájem Slatinných lázní za 2025 (config/najem_lazni.yaml) proti uloženým stranám závěrečného účtu."""
import json
from pathlib import Path

import yaml

from pipeline.zdroje import zaverecny_ucet as zu

KOREN = Path(__file__).resolve().parent.parent
CFG = yaml.safe_load((KOREN / "config" / "najem_lazni.yaml").read_text(encoding="utf-8"))
RAW = KOREN / "raw" / "zaverecny_ucet" / str(CFG["rok"])


def vsechny():
    p = CFG["polozky"]
    return [p["zakladni"], p["pohybliva"], *CFG["dalsi"]]


def cislo(kc: int) -> str:
    return f"{kc:,}".replace(",", " ") + ",00"


def test_citace_je_doslova_ve_strane_a_castka_v_ni():
    for p in vsechny():
        text = (RAW / f"strana-{p['strana']}.txt").read_text(encoding="utf-8")
        assert p["citace"] in text
        assert cislo(p["skutecnost_kc"]) in p["citace"]
        assert p["druh"] == "skutecnost" and p["s_dph"] in ("s_dph", "bez_dph", "neuvedeno")


def test_poznamka_pohyblive_slozky():
    p = CFG["polozky"]["pohybliva"]
    text = (RAW / f"strana-{p['strana_poznamky']}.txt").read_text(encoding="utf-8")
    assert p["citace_poznamky"] in text
    assert "8.765,21 tis. Kč" in text and "24.000,00 tis. Kč" in text


def test_soucet_nepresahne_pronajem_mesta():
    obce = json.loads((KOREN / "raw" / "prijmy_obci" / "obce.json").read_text(encoding="utf-8"))
    mesto = next(o for o in obce["obce"] if o["ico"] == "00247618")
    pronajem = mesto["pronajem"][mesto["roky"].index(CFG["rok"])]
    assert pronajem == 171447451
    assert sum(p["skutecnost_kc"] for p in vsechny()) <= pronajem


def test_ulozene_strany_odpovidaji_manifestu_a_nemaji_jmena():
    m = json.loads((KOREN / "raw" / "zaverecny_ucet" / "manifest.json").read_text(encoding="utf-8"))[str(CFG["rok"])]
    soubory = sorted(int(f.stem.split("-")[1]) for f in RAW.glob("strana-*.txt"))
    assert soubory == m["ulozene_strany"]
    krestni = zu._krestni(KOREN)
    for i in soubory:
        assert not zu.ma_jmeno_osoby((RAW / f"strana-{i}.txt").read_text(encoding="utf-8"), krestni)


def test_vyber_stran_vynecha_stranu_se_jmenem():
    strany = ["nic", "Pronájem - nebytové prostory Slatinné lázně Třeboň  1  1  90 160 823,00",
              "Nájem Slatinné lázně Třeboň - pohyblivá složka a příjmy z pozůstalosti po panu Boleslavu Řezníčkovi"]
    vybrane, upoz = zu.vyber_strany(strany, set())
    assert list(vybrane) == [2] and len(upoz) == 1


def test_pojistka_zachyti_samotne_prijmeni_u_cizeho_vstupneho():
    assert zu.ma_jmeno_osoby("Cizí vstupné Novák   0,00", set())
    assert not zu.ma_jmeno_osoby("Cizí vstupné [příjmení vynecháno]   0,00", set())


def test_stahni_bez_site_zachova_data(tmp_path):
    from pipeline.zdroje import ChybaZdroje

    def padni(url):
        raise ChybaZdroje("404")
    assert zu.stahni(tmp_path, ziskej=padni)
    assert not (tmp_path / "raw" / "zaverecny_ucet").exists()


def test_vyber_stran_zacerni_prijmeni_u_cizeho_vstupneho():
    strana = ("Příjmy z pronájmu movitých věcí (lavičky - Slatinné lázně)   8,00  8,00  7 986,00  99,83\n"
              "9003  0 Cizí vstupné Novák     0,00  0,00  1 226,00  0,00\n")
    vybrane, upozorneni = zu.vyber_strany([strana], set())
    assert upozorneni == []
    assert "Cizí vstupné [příjmení vynecháno]" in vybrane[1]
    assert "Novák" not in vybrane[1]
