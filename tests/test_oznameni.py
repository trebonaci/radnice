"""Testy oznámení z běhu: právě jedno issue na nový zápis, jedno issue „Běh selhal“, shrnutí."""
import json
import shutil
from pathlib import Path

import pytest

from conftest import jen_pilot
from pipeline import oznameni

KOREN = Path(__file__).resolve().parent.parent


class FakeGh:
    """Pamatuje si issue; `issue list` vrací, co bylo založeno."""
    def __init__(self, selze_spusteni: set[int] | None = None):
        self.issues, self.komentare, self.volani = [], [], []
        self.selze_spusteni = selze_spusteni if selze_spusteni is not None else set()

    def __call__(self, args):
        self.volani.append(args)
        if args[:2] == ["issue", "list"]:
            stav = args[args.index("--state") + 1]
            stitek = args[args.index("--label") + 1] if "--label" in args else None
            res = [{"number": i["number"], "title": i["title"], "body": i["body"],
                    "labels": [{"name": n} for n in i["labels"]]} for i in self.issues
                   if (stav == "all" or (stav == "open" and i["labels"])) and (stitek is None or stitek in i["labels"])]
            return json.dumps(res)
        if args[:2] == ["issue", "create"]:
            self.issues.append({"number": len(self.issues) + 41, "title": args[args.index("--title") + 1],
                                "body": args[args.index("--body") + 1], "labels": [args[args.index("--label") + 1]]})
            return f"https://github.com/trebonaci/radnice/issues/{self.issues[-1]['number']}\n"
        if args[:2] == ["workflow", "run"]:
            cislo = int(args[-1].split("=")[1])
            if cislo in self.selze_spusteni:
                raise RuntimeError("HTTP 500")
            return ""
        if args[:2] == ["label", "create"]:
            return ""
        if args[:2] == ["issue", "edit"]:
            next(i for i in self.issues if i["number"] == int(args[2]))["labels"].append(args[args.index("--add-label") + 1])
            return ""
        if args[:2] == ["issue", "comment"]:
            self.komentare.append((args[2], args[args.index("--body") + 1]))
            return ""
        if args[:2] == ["issue", "close"]:
            next(i for i in self.issues if i["number"] == int(args[2]))["labels"] = []  # zavřené = bez štítků
            return ""
        raise AssertionError(args)


@pytest.fixture
def koren(tmp_path):
    for d in ("raw", "anotace", "data"):
        shutil.copytree(KOREN / d, tmp_path / d)
    jen_pilot(tmp_path)
    return tmp_path


def pridej_novy_zapis(koren):
    m = json.loads((koren / "raw/manifest.json").read_text(encoding="utf-8"))
    novy = json.loads(json.dumps(m[0]))
    novy.update(dokument_id="zapis-rm-2026-12-02", jednani_id="rm-2026-12-02")
    (koren / "raw/manifest.json").write_text(json.dumps(m + [novy], ensure_ascii=False), encoding="utf-8")


def test_zapisy_s_anotaci_issue_nezaklada(koren):
    assert oznameni.zapisy_bez_anotace(koren) == []
    f = FakeGh()
    assert oznameni.zaloz_issue_zapisu([], f) == []
    assert f.issues == []


def test_novy_zapis_bez_anotace_vytvori_prave_jedno_issue_i_pri_opakovani(koren):
    pridej_novy_zapis(koren)
    f = FakeGh()
    for _ in range(3):
        oznameni.zaloz_issue_zapisu(oznameni.zapisy_bez_anotace(koren), f, vetev="claude/beh-2026-11-19")
    assert len(f.issues) == 1
    i = f.issues[0]
    assert i["labels"] == ["agent:claude"] and i["title"] == "Nový zápis: RM 2. 12. 2026"
    assert "anotace/rm-2026-12-02.yaml" in i["body"] and "novy-zapis:rm-2026-12-02" in i["body"]
    assert "claude/beh-2026-11-19" in i["body"]


def test_zavrene_issue_se_neduplikuje(koren):
    pridej_novy_zapis(koren)
    f = FakeGh()
    oznameni.zaloz_issue_zapisu(oznameni.zapisy_bez_anotace(koren), f)
    f.issues[0]["labels"] = []            # „zavřené“ – dál je vidět jen ve --state all
    assert oznameni.zaloz_issue_zapisu(oznameni.zapisy_bez_anotace(koren), f) == []


def test_selhani_zalozi_jedno_issue_a_dalsi_selhani_jen_komentuje(koren):
    (koren / "data/beh.json").write_text(json.dumps(
        {"stav": "zastaveno", "zacatek": "2026-11-19T06:00:00", "zdroje": [{"nazev": "zapisy_mesta", "stav": "nedostupny"}],
         "chyby": ["zapisy_mesta: zdroj nedostupný: HTTP 503 `x`"], "upozorneni": []}), encoding="utf-8")
    f = FakeGh()
    assert oznameni.oznam_selhani("https://run/1", koren, f) == "issue"
    assert oznameni.oznam_selhani("https://run/2", koren, f) == "komentar"
    assert len(f.issues) == 1 and f.issues[0]["labels"] == ["potrebuje-cloveka"] and len(f.komentare) == 1
    assert "HTTP 503" in f.issues[0]["body"] and "https://run/1" in f.issues[0]["body"]


def test_shrnuti_obsahuje_pocty_a_zapisy_bez_anotace(koren):
    pridej_novy_zapis(koren)
    (koren / "data/beh.json").write_text(json.dumps(
        {"stav": "ok", "konec": "2026-11-19", "pocty": {"jednani": 2, "usneseni": 20, "hlasovani": 26},
         "nove_dokumenty": 1, "nove_verze": 0}), encoding="utf-8")
    t = oznameni.shrnuti(koren)
    assert "nové dokumenty 1" in t and "usnesení 20" in t and "rm-2026-12-02" in t


# --- health zdrojů: nedostupný zdroj → issue, po obnově se zavře (málo hlučné) -------------------

def test_nedostupny_zdroj_zalozi_prave_jedno_issue_a_dalsi_beh_uz_ne():
    f = FakeGh()
    assert oznameni.oznam_zdroje({"E-ZAK": "chyba"}, "odkaz", spust=f) == {"E-ZAK": "issue"}
    vytvorene = [a for a in f.volani if a[:2] == ["issue", "create"]]
    assert len(vytvorene) == 1
    assert vytvorene[0][vytvorene[0].index("--title") + 1] == "Zdroj nedostupný: E-ZAK"
    # další běh, zdroj stále padá → žádné nové issue, žádný komentář (nespamuje)
    assert oznameni.oznam_zdroje({"E-ZAK": "chyba"}, "odkaz", spust=f) == {}
    assert len([a for a in f.volani if a[:2] == ["issue", "create"]]) == 1
    assert not [a for a in f.volani if a[:2] == ["issue", "comment"]]


def test_obnoveny_zdroj_zavre_sve_issue():
    f = FakeGh()
    oznameni.oznam_zdroje({"Registr smluv": "chyba"}, "o", spust=f)
    assert oznameni.oznam_zdroje({"Registr smluv": "ok"}, "o", spust=f) == {"Registr smluv": "zavreno"}
    assert [a for a in f.volani if a[:2] == ["issue", "close"]]
    # po zavření už další ok nic nedělá
    assert oznameni.oznam_zdroje({"Registr smluv": "ok"}, "o", spust=f) == {}


def test_novy_vypadek_po_zavreni_zalozi_nove_issue():
    f = FakeGh()
    oznameni.oznam_zdroje({"SPRM": "chyba"}, "o", spust=f)   # 1. výpadek → issue
    oznameni.oznam_zdroje({"SPRM": "ok"}, "o", spust=f)      # obnova → zavře
    assert oznameni.oznam_zdroje({"SPRM": "chyba"}, "o", spust=f) == {"SPRM": "issue"}  # nový výpadek → nové issue
    assert len([a for a in f.volani if a[:2] == ["issue", "create"]]) == 2


def test_zdroj_ok_bez_issue_nic_nedela():
    f = FakeGh()
    assert oznameni.oznam_zdroje({"E-ZAK": "ok", "RÚIAN": "ok"}, "o", spust=f) == {}
    assert [a[:2] for a in f.volani] == [["issue", "list"]]   # jen dotaz, žádná akce


def test_nacti_stav_zdroju_posledni_vyhrava_a_ignoruje_smeti(tmp_path):
    p = tmp_path / "stav.txt"
    p.write_text("E-ZAK=chyba\nRegistr smluv=ok\nE-ZAK=ok\nšpatný řádek\nRÚIAN=neznámé\n", encoding="utf-8")
    assert oznameni.nacti_stav_zdroju(p) == {"E-ZAK": "ok", "Registr smluv": "ok"}


def test_klic_zdroje_bez_mezer_a_stabilni():
    assert oznameni.klic_zdroje("Registr smluv") == "zdroj-nedostupny:registr-smluv"
    assert oznameni.klic_zdroje("E-ZAK") == "zdroj-nedostupny:e-zak"
    assert " " not in oznameni.klic_zdroje("Přílohy smluv na stavbu")


def test_dedup_a_zavreni_incidentu_nezavisi_na_stitku():
    # maintainer může incident přeštítkovat (potrebuje-cloveka → agent:claude, viz telo_zdroje);
    # dedup i auto-zavření musí dál fungovat podle klíče v těle, ne podle štítku (#326/#328).
    f = FakeGh()
    oznameni.oznam_zdroje({"E-ZAK": "chyba"}, "o", spust=f)
    f.issues[0]["labels"] = ["agent:claude"]                       # přeštítkováno
    assert oznameni.oznam_zdroje({"E-ZAK": "chyba"}, "o", spust=f) == {}          # žádná duplicita
    assert len([a for a in f.volani if a[:2] == ["issue", "create"]]) == 1
    assert oznameni.oznam_zdroje({"E-ZAK": "ok"}, "o", spust=f) == {"E-ZAK": "zavreno"}  # i tak se zavře


# --- zápisy, které web města nabízí, ale běh je přeskočil ----------------------------------------

def _beh(koren, stav, upozorneni, zacatek="2026-12-29T05:17:00+00:00"):
    (koren / "data").mkdir(exist_ok=True)
    (koren / "data" / "beh.json").write_text(json.dumps(
        {"zacatek": zacatek, "zdroje": [{"nazev": "zapisy_mesta", "stav": stav}], "upozorneni": upozorneni}), encoding="utf-8")


def test_preskocene_zapisy_z_behu(tmp_path):
    zjisti = lambda: oznameni.preskocene_zapisy(tmp_path, dnes="2026-12-29")
    skok = oznameni.PRESKOCENO + "https://x/Z-5.pdf"
    _beh(tmp_path, "ok", ["jiné upozornění", skok])
    assert zjisti() == ["https://x/Z-5.pdf"]
    _beh(tmp_path, "ok", [])
    assert zjisti() == []
    _beh(tmp_path, "chyba", [])                                        # web nešel přečíst: issue nezavírat
    assert zjisti() is None
    _beh(tmp_path, "ok", [oznameni.NEDOSTUPNY_VYPIS + "https://x"])    # chybí jeden výpis: nevíme všechno
    assert zjisti() is None
    _beh(tmp_path, "ok", [skok], zacatek="2026-12-28T05:17:00+00:00")  # záznam ze včerejška
    assert zjisti() is None


def test_prikaz_zdroje_ohlasi_preskocene_a_pak_zavre(tmp_path, monkeypatch):
    f, puvodni = FakeGh(), oznameni.oznam_zdroje
    monkeypatch.setattr(oznameni, "oznam_zdroje", lambda *a, **k: puvodni(*a, spust=f, **k))
    nalez = {"odkazy": ["https://x/Z-5.pdf"]}
    monkeypatch.setattr(oznameni, "preskocene_zapisy", lambda: nalez["odkazy"])
    prikaz = ["zdroje", str(tmp_path / "stav.txt"), "odkaz"]
    oznameni.main(prikaz)
    oznameni.main(prikaz)                             # druhý běh nezakládá duplicitu
    assert [i["title"] for i in f.issues] == [oznameni.PRESKOCENE]
    assert "https://x/Z-5.pdf" in f.issues[0]["body"]
    nalez["odkazy"] = []
    oznameni.main(prikaz)
    assert [a for a in f.volani if a[:2] == ["issue", "close"]]
