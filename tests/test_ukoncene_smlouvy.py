"""Smlouvy, od kterých město odstoupilo: pipeline/ukoncene_smlouvy.py a jejich zpráva."""
import json
from pathlib import Path

import yaml

from pipeline import okruhy, ukoncene_smlouvy, zpravy

KOREN = Path(__file__).resolve().parent.parent
MANIFEST = {d["jednani_id"]: d for d in json.loads((KOREN / "raw" / "manifest.json").read_text(encoding="utf-8"))}


def _smlouva(verze="1"):
    return {"id": f"rs-{verze}", "id_smlouvy": "34322845", "predmet": "Kupní smlouva - prodej č. p. 114/I",
            "datum_uzavreni": "2026-01-15", "url": "https://example.cz/s", "strany": [], "cena_neuvedena": False,
            "castky": [{"hodnota": 11130000.0, "s_dph": True, "druh": "smluvni"}]}


def test_odstoupeni_plati_pro_vsechny_verze_a_ma_zdroj():
    s = [_smlouva("1"), _smlouva("2"), {"id": "rs-3", "id_smlouvy": "9"}]
    assert ukoncene_smlouvy.dopln(KOREN, s, MANIFEST) == []
    assert s[0]["ukonceni"]["url"].endswith("Z-28-26-04-20-A.pdf#page=4") and "ukonceni" in s[1] and "ukonceni" not in s[2]


def test_zprava_neukaze_castku_jako_platnou():
    s = [_smlouva()]
    ukoncene_smlouvy.dopln(KOREN, s, MANIFEST)
    z = zpravy.sestav({"smlouvy": s}, okruhy.nacti(KOREN))[0]
    assert z["castka"] is None and z["stitek"] == "Odstoupeno od smlouvy"
    assert z["shrnuti"].startswith("Prodej se neuskutečnil.") and len(z["zdroje"]) == 2


def test_chybna_citace_a_neznamy_zapis_jsou_chyba(tmp_path):
    (tmp_path / "anotace").mkdir()
    text = (KOREN / "anotace" / "ukoncene_smlouvy.yaml").read_text(encoding="utf-8")
    (tmp_path / "anotace" / "ukoncene_smlouvy.yaml").write_text(text, encoding="utf-8")
    s = [_smlouva()]
    assert "citace nenalezena" in ukoncene_smlouvy.dopln(tmp_path, s, MANIFEST)[0] and "ukonceni" not in s[0]
    assert "v manifestu není" in ukoncene_smlouvy.dopln(tmp_path, s, {})[0]


def test_vsechny_zaznamy_maji_smlouvu_v_datech():
    zaznamy = yaml.safe_load((KOREN / "anotace" / "ukoncene_smlouvy.yaml").read_text(encoding="utf-8"))
    data = json.loads((KOREN / "data" / "smlouvy.json").read_text(encoding="utf-8"))
    assert set(zaznamy) <= {s["id_smlouvy"] for s in data if s.get("ukonceni")}
