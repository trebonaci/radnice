"""Termín dokončení stavby podle smlouvy (#205): pipeline/terminy.py a pipeline/zdroje/prilohy_smluv.py."""
import json

from pipeline import terminy
from pipeline.zdroje import prilohy_smluv


def test_datum_z_uryvku():
    t = terminy.z_uryvku("4.2 Termín zahájení díla: 1. 4. 2026 4.3 Termín dokončení díla: 30. 9. 2026 4.4 Zhotovitel")
    assert (t["druh"], t["datum"]) == ("datum", "2026-09-30")
    assert t["citace"].startswith("Termín dokončení díla") and t["citace"].endswith("30. 9. 2026")
    t = terminy.z_uryvku("Zhotovitel se zavazuje dokončit dílo a předat jej objednateli nejpozději do 15.12.2026.")
    assert t["datum"] == "2026-12-15"


def test_datum_zahajeni_se_nebere():
    assert terminy.z_uryvku("Termín předání staveniště a zahájení prací: 6. 10. 2026") is None


def test_lhuta_bez_data():
    t = terminy.z_uryvku("Termín dokončení díla: do 120 kalendářních dnů od předání a převzetí staveniště.")
    assert t["druh"] == "lhuta" and t["datum"] is None and "120 kalendářních dnů" in t["citace"]


def test_neplatne_datum():
    assert terminy.z_uryvku("Termín dokončení díla: 31. 11. 2026") is None


def test_dodatek_prodlouzeni_o_dny_cilove_datum_je_termin():
    """#282: dodatek „prodloužení termínu dokončení o 7 dnů, tedy do 30.10.2026“ – datum za „do“ je
    cílový termín (druh=datum), i když je ve větě lhůta; citace se neuřízne na tečce v datu."""
    t = terminy.z_uryvku("prodloužení) termínu dokončení díla o 7 kalendářních dnů tedy do 30.10.2026. Důvodem je něco.")
    assert (t["druh"], t["datum"]) == ("datum", "2026-10-30")
    assert t["citace"].endswith("30.10.2026") and "tedy do 30.10.2026" in t["citace"]


def test_podpisove_datum_ze_zmenoveho_listu_neni_termin():
    """#288: v tabulce změnového listu „Dopad na termín dokončení stavby: NE Objednatel: Datum: 4.6.2026“
    je 4.6.2026 datum podpisu dodatku, ne termín dokončení – nesmí se vzít."""
    assert terminy.z_uryvku("Dopad na termín dokončení stavby: NE Objednatel: Datum: 04.06.2026 ") is None
    assert terminy.z_uryvku("Dopad změny na termín dokončení díla: NE Přílohy: 1x rozpočet Datum: 20.08.2026 ") is None
    # skutečný termín za „Datum:“ se nebere, ale samostatný termín dál funguje
    assert terminy.z_uryvku("Termín dokončení díla: 14. 10. 2026.")["datum"] == "2026-10-14"


def test_lhuta_od_data_zustava_lhutou_a_citace_se_neurizne():
    """Protiklad: „120 dnů od předání dne 1. 4. 2026“ – datum je začátek lhůty, zůstává druh=lhuta,
    a citace nekončí uprostřed data („…dne 1“)."""
    t = terminy.z_uryvku("dokončit dílo do 120 kalendářních dnů od předání staveniště dne 1. 4. 2026.")
    assert t["druh"] == "lhuta" and t["datum"] is None
    assert t["citace"].endswith("1. 4. 2026")


def test_sestav_preferuje_datum_a_odkaz_na_stranu():
    raw = {"rs-1": {"url": "https://smlouvy.gov.cz/smlouva/1", "soubory": [
        {"url": "https://smlouvy.gov.cz/smlouva/soubor/9/SOD.pdf", "uryvky": [
            {"strana": 2, "text": "Termín dokončení díla: do 90 dnů od předání staveniště."},
            {"strana": 3, "text": "Termín dokončení stavby: 31. 3. 2027."}]}]}}
    v, chyby = terminy.sestav(raw)
    assert chyby == [] and v[0]["datum"] == "2027-03-31"
    assert v[0]["url"] == "https://smlouvy.gov.cz/smlouva/soubor/9/SOD.pdf#page=3" and v[0]["jistota"] == "dolozeno"


def test_karta_bere_posledni_dodatek_s_terminem():
    k = {"casti": [{"role": "stavba", "puvodni": {"zdroj_id": "rs-1"},
                    "dodatky": [{"zdroj_id": "rs-2", "cislo": 1, "datum": "2026-11-01"},
                                {"zdroj_id": "rs-3", "cislo": 2, "datum": "2026-11-19"}]}]}
    t = {"rs-1": {"druh": "datum", "datum": "2026-12-31"}, "rs-2": {"druh": "datum", "datum": "2027-03-31"},
         "rs-3": {"druh": "lhuta", "datum": None}}
    r = terminy.pro_kartu(k, t)
    assert (r["druh"], r["podle"]) == ("lhuta", "dodatek č. 2")
    del t["rs-3"]
    assert terminy.pro_kartu(k, t)["podle"] == "dodatek č. 1"
    assert terminy.pro_kartu({"casti": [{"role": "projekt"}]}, t) is None


def test_stazeni_uklada_jen_uryvky(tmp_path):
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "projekty.json").write_text(json.dumps([{"casti": [
        {"role": "stavba", "puvodni": {"zdroj_id": "rs-7", "url": "https://smlouvy.gov.cz/smlouva/7"}, "dodatky": []},
        {"role": "projekt", "puvodni": {"zdroj_id": "rs-8", "url": "https://smlouvy.gov.cz/smlouva/8"}, "dodatky": []}]}]))
    stranka = '<a href="/smlouva/soubor/55/SOD%20podepsana.pdf">SOD</a> <a href="/smlouva/soubor/56/rozpocet.xlsx">x</a>'
    stazeno = []
    def ziskej(u):
        stazeno.append(u)
        return stranka.encode() if u.endswith("/7") else b"%PDF"
    def extrahuj(_):
        return ["Smluvní strany: Jan Novák, Lesní 5", "Článek IV. Termín dokončení díla: 30. 9. 2026. Další text"]
    nove, chyby = prilohy_smluv.stahni(tmp_path, ziskej, extrahuj)
    assert (nove, chyby) == (1, []) and "https://smlouvy.gov.cz/smlouva/8" not in stazeno
    ulozeno = json.loads((tmp_path / "raw" / "smlouvy" / "terminy.json").read_text())
    s = ulozeno["rs-7"]["soubory"]
    assert s[0]["url"] == "https://smlouvy.gov.cz/smlouva/soubor/55/SOD%20podepsana.pdf" and s[1]["preskoceno"] == "není PDF"
    text = json.dumps(ulozeno, ensure_ascii=False)
    assert "Novák" not in text and "Termín dokončení díla: 30. 9. 2026" in text
    # podruhé se už nestahuje
    stazeno.clear()
    assert prilohy_smluv.stahni(tmp_path, ziskej, extrahuj) == (0, []) and stazeno == []


def test_uryvky_odrizne_osobni_udaje_na_stejne_strane():
    u = prilohy_smluv.uryvky(["Kontaktní osoba objednatele: Jan Novák, Lesní 5. Termín dokončení díla: 30. 9. 2026. "
                              "Za zhotovitele podepsal Petr Svoboda, tel. 602 111 222."])
    text = " ".join(x["text"] for x in u)
    assert "30. 9. 2026" in text
    assert "Novák" not in text and "Svoboda" not in text and "602" not in text


def test_uryvky_odrizne_jmeno_s_titulem_ale_ne_bezny_text():
    u = prilohy_smluv.uryvky(["Termín dokončení díla: 30. 9. 2026. Smlouvu vyřizuje Ing. Karel Vzorový, Ph.D. "
                              "Za objednatele Mgr. Eva Příkladná."])
    text = " ".join(x["text"] for x in u)
    assert "30. 9. 2026" in text and "Vzorov" not in text and "Příkladn" not in text
    u = prilohy_smluv.uryvky(["Viz doc. v příloze. Termín dokončení díla: 30. 9. 2026 podle ing. normy a projektu."])
    assert "doc. v příloze" in u[0]["text"] and "ing. normy" in u[0]["text"]


def test_uryvky_odrizne_titul_za_jmenem_inicialu_a_hranu_okna():
    u = prilohy_smluv.uryvky(["Termín dokončení díla: 30. 9. 2026. Dozor: Karel Vzorový, Ph.D."])
    assert "Vzorov" not in u[0]["text"] and "Karel" not in u[0]["text"]
    u = prilohy_smluv.uryvky(["Termín dokončení díla: 30. 9. 2026. Vyřizuje Mgr. J. Vzorový a další."])
    assert "Vzorov" not in u[0]["text"]
    u = prilohy_smluv.uryvky(["Ing. Karel Vzorový " + "x" * 61 + " Termín dokončení díla: 30. 9. 2026."])
    assert "Vzorov" not in u[0]["text"] and "30. 9. 2026" in u[0]["text"]


def test_uryvky_odrizne_titul_bez_tecky_inicialu_a_konec_okna():
    u = prilohy_smluv.uryvky(["Termín dokončení díla: 30. 9. 2026. Vyřizuje RNDr Karel Vzorový Ph.D a další."])
    assert "Vzorov" not in u[0]["text"] and "30. 9. 2026" in u[0]["text"]
    u = prilohy_smluv.uryvky(["Termín dokončení díla: 30. 9. 2026. Dozor: J. Vzorový, Ph.D."])
    assert "Vzorov" not in u[0]["text"]
    u = prilohy_smluv.uryvky(["Termín dokončení díla: 30. 9. 2026. Dozor: Vzorový, CSc."])
    assert "Vzorov" not in u[0]["text"]
    # jméno s titulem za ním přesně na konci okna
    zacatek = "Termín dokončení díla: 30. 9. 2026."
    u = prilohy_smluv.uryvky([zacatek + " " + "x" * (prilohy_smluv.OKOLI - len(zacatek) + 40) + " Karel Vzorový, Ph.D."])
    assert "Vzorov" not in u[0]["text"]


def test_datum_zacatku_lhuty_neni_termin_dokonceni():
    t = terminy.z_uryvku("Termín dokončení díla: do 120 dnů od předání staveniště dne 1. 4. 2026.")
    assert t["druh"] == "lhuta" and t["datum"] is None


def test_slova_objednatel_a_zhotovitel_uryvek_nezkrati():
    u = prilohy_smluv.uryvky(["Lhůta pro dokončení prací: do 270 kalendářních dnů od převzetí staveniště zhotovitelem. "
                              "Objednatel převezme dílo."])
    assert "zhotovitelem" in u[0]["text"]
    u = prilohy_smluv.uryvky(["Termín dokončení díla: 30. 9. 2026. Kontaktní osoba: Jan Novák, tel. 777 123 456"])
    assert "Novák" not in u[0]["text"] and "30. 9. 2026" in u[0]["text"]


def test_klic_stahovani_odpovida_cteni_terminu():
    for veta in ("Zhotovitel se zavazuje dokončit stavbu do 30. 9. 2026.", "Datum dokončení díla: 30. 9. 2026."):
        u = prilohy_smluv.uryvky([veta])
        assert u and terminy.z_uryvku(u[0]["text"])["datum"] == "2026-09-30"


def test_dodatek_se_lhutou_nahrazuje_starsi_datum():
    k = {"casti": [{"role": "stavba", "puvodni": {"zdroj_id": "rs-1"},
                    "dodatky": [{"zdroj_id": "rs-2", "cislo": 1, "datum": "2026-11-01"}]}]}
    t = {"rs-1": {"druh": "datum", "datum": "2026-12-31"}, "rs-2": {"druh": "lhuta", "datum": None}}
    assert terminy.pro_kartu(k, t)["podle"] == "dodatek č. 1"


def test_dodatky_ze_stejneho_dne_podle_cisla():
    k = {"casti": [{"role": "stavba", "puvodni": {"zdroj_id": "rs-1"},
                    "dodatky": [{"zdroj_id": "rs-2", "cislo": 1, "datum": "2026-11-19"},
                                {"zdroj_id": "rs-3", "cislo": 2, "datum": "2026-11-19"}]}]}
    t = {"rs-2": {"druh": "datum", "datum": "2027-01-31"}, "rs-3": {"druh": "datum", "datum": "2027-03-31"}}
    assert terminy.pro_kartu(k, t)["datum"] == "2027-03-31"


def test_dodatek_s_dosavadnim_terminem_bere_novy():
    t = terminy.z_uryvku("změna dokončení díla – dosavadní termín dokončení díla byl dle SOD do 14.04.2025 - technologie "
                         "D+M. Dosavadní čl. 6. se tímto ruší a nahrazuje se následujícím zněním: - dokončení díla: do 30.05.2025 – rozvaděče")
    assert t["datum"] == "2025-05-30"
    t = terminy.z_uryvku("V článku V. Doba plnění se v odst. 1. ruší věta „Dokončení díla: do 90 kalendářních dnů od zahájení díla“ "
                         "a nahrazuje se větou „Dokončení díla: do 31. 10. 2025“.")
    assert t["datum"] == "2025-10-31"
    assert terminy.z_uryvku("Dosavadní termín dokončení díla byl dle SOD do 14.04.2025.") is None


def test_stara_verze_uryvku_se_stahne_znovu(tmp_path):
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "projekty.json").write_text(json.dumps([{"casti": [
        {"role": "stavba", "puvodni": {"zdroj_id": "rs-7", "url": "https://smlouvy.gov.cz/smlouva/7"}, "dodatky": []}]}]))
    (tmp_path / "raw" / "smlouvy").mkdir(parents=True)
    (tmp_path / "raw" / "smlouvy" / "terminy.json").write_text(json.dumps({"rs-7": {"url": "u", "soubory": []}}))
    nove, _ = prilohy_smluv.stahni(tmp_path, lambda u: b"", lambda _: [])
    assert nove == 1
    assert json.loads((tmp_path / "raw" / "smlouvy" / "terminy.json").read_text())["rs-7"]["verze"] == prilohy_smluv.VERZE_URYVKU


def test_preskoceny_stary_termin_nespolkne_novy():
    t = terminy.z_uryvku("bod „dokončení díla“, smlouvy o dílo se tímto ruší a nahrazuje se následujícím zněním: "
                         "- dokončení díla: do 30.05.2025 – zemní elektrické rozvaděče")
    assert t["datum"] == "2025-05-30"


def test_podpisove_datum_bez_dvojtecky_neni_termin():
    """Nález Codexu (P2) v #288: změnový list rs-39303451 str. 7 – „Datum 20.08.2026“ je podpis, ne termín."""
    from pipeline.terminy import z_uryvku
    t = "termín dokončení díla: NE Přílohy: 1x položkový rozpočet ZL 11 Datum 20.08.2026"
    assert (z_uryvku(t) or {}).get("datum") != "2026-08-20"


def test_prilohy_main_vraci_nenulu_pri_castecnem_vypadku(monkeypatch):
    # částečný úspěch (něco staženo) + zbylé chyby → nenulově, ať `oznameni zdroje`
    # nezamění částečný výpad za „ok" a nezavře falešně incident (#326/#328).
    monkeypatch.setattr(prilohy_smluv, "stahni", lambda *a, **k: (2, ["rs-123: HTTP 503"]))
    assert prilohy_smluv.main() == 1
    monkeypatch.setattr(prilohy_smluv, "stahni", lambda *a, **k: (3, []))
    assert prilohy_smluv.main() == 0


def test_stazeni_smluv_pripravy_ze_zasobniku(tmp_path):
    """Zásobník (15. 12. 2026): u původních smluv na projekt se ukládají úryvky o rozsahu (DVPS, DPS)."""
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "projekty.json").write_text("[]")
    (tmp_path / "data" / "zasobnik.json").write_text(json.dumps([{"typ": "polozka", "doklady": [
        {"typ": "smlouva", "id": "rs-5", "text": "Zpracování projektové dokumentace", "url": "https://smlouvy.gov.cz/smlouva/5"},
        {"typ": "smlouva", "id": "rs-6", "text": "Zpracování PD - dodatek č. 1", "dodatek": True,
         "url": "https://smlouvy.gov.cz/smlouva/6"},
        {"typ": "zakazka", "id": "ezak-VZ-1", "text": "Zpracování PD", "url": "https://x"}]}]))
    stazeno = []
    def ziskej(u):
        stazeno.append(u)
        return b'<a href="/smlouva/soubor/1/SOD.pdf">S</a>' if u.endswith("/5") else b"%PDF"
    def extrahuj(_):
        return ["Zpracování PD ve stupni pro vydání povolení stavby (dále „DVPS“). "
                "Zpracování PD ve stupni pro zadání a provedení stavby (dále „DZS/DPS“). Kontakt: Jan Novák"]
    assert prilohy_smluv.stahni(tmp_path, ziskej, extrahuj) == (1, [])
    assert "https://smlouvy.gov.cz/smlouva/6" not in stazeno and "https://x" not in stazeno
    z = json.loads((tmp_path / "raw" / "smlouvy" / "terminy.json").read_text())["rs-5"]
    assert z["uryvky_stupne"] is True
    text = z["soubory"][0]["uryvky_stupne"][0]["text"]
    assert "provedení stavby" in text and "Novák" not in text
    stazeno.clear()
    assert prilohy_smluv.stahni(tmp_path, ziskej, extrahuj) == (0, []) and stazeno == []
