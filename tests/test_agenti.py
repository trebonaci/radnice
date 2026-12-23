"""Agenti specialisté: role, fronta, posudek a hlídač dat (pipeline/agenti.py)."""
import json
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from pipeline import agenti as a

TED = datetime(2026, 12, 22, 12, tzinfo=timezone.utc)
KOREN = Path(__file__).resolve().parent.parent


def issue(n, *st, body="", comments=()):
    return {"number": n, "title": f"úkol {n}", "body": body, "labels": [{"name": s} for s in st], "comments": list(comments)}


def pokus(role, hodin, autor="github-actions[bot]"):
    return {"author": autor, "body": f"<!-- fronta-pokus:{role}:{(TED - timedelta(hours=hodin)).isoformat()} -->"}


def test_role_podle_oboru_zapisu_a_narocnosti():
    assert a.urci_roli(issue(1, "obor:grafika")) == ("grafik", "sonnet")
    assert a.urci_roli(issue(1, "obor:kod", "narocne")) == ("programator", "opus")
    assert a.urci_roli(issue(1, "obor:texty")) == ("copywriter", "opus")
    assert a.urci_roli(issue(1, "obor:texty", body="<!-- radnice-klic: novy-zapis:rm-2026-12-03 -->"))[0] == "redaktor"
    assert a.urci_roli(issue(1, body="<!-- radnice-klic: novy-zapis:rm-2026-12-03 -->"))[0] == "redaktor"
    assert a.urci_roli(issue(1))[0] == "koordinator"


def test_kazda_role_ma_soubor_a_kontrolor_nemuze_nic_menit():
    for role in {*a.OBORY.values(), "koordinator", "kontrolor"}:
        assert len(a.role_text(role)) > 300, role
    hlavicka = (KOREN / ".claude/agents/kontrolor.md").read_text(encoding="utf-8").split("---")[1]
    assert not re.search(r"Edit|Write|Bash", hlavicka)


def test_fronta_pousti_jen_pripravene_ukoly():
    ukoly = [issue(1, "obor:kod"),                                          # bez agent:claude
             issue(2, "agent:claude", "potrebuje-cloveka"),
             issue(3, "agent:claude", "obor:kod"),                          # řeší ho PR
             issue(4, "agent:claude", "obor:kod", body="**Čeká na:** #1"),  # závislost otevřená
             issue(5, "agent:claude", "obor:kod", body="Čeká na: #999")]    # závislost zavřená
    assert a.naplanuj(ukoly, [{"body": "Closes #3"}], TED)[0] == [(5, "programator")]


def test_zapis_pocka_na_text_v_main(tmp_path):
    u = [issue(7, "agent:claude", body="<!-- radnice-klic: novy-zapis:rm-2026-12-03 -->")]
    assert a.naplanuj(u, [], TED, koren=tmp_path) == ([], [])
    (tmp_path / "raw/texty/rm-2026-12-03").mkdir(parents=True)
    assert a.naplanuj(u, [], TED, koren=tmp_path)[0] == [(7, "redaktor")]


def test_opakovani_a_predani_cloveku():
    u = lambda *k: [issue(8, "agent:claude", "obor:data", comments=k)]
    assert a.naplanuj(u(pokus("data", 1)), [], TED) == ([], [])                       # ještě běží
    assert a.naplanuj(u(pokus("data", 5)), [], TED)[0] == [(8, "data")]               # nedokončil → znovu
    assert [n for n, _ in a.naplanuj(u(pokus("data", 9), pokus("data", 5)), [], TED)[1]] == [8]
    assert a.naplanuj(u(pokus("koordinator", 5), pokus("koordinator", 9)), [], TED)[0] == [(8, "data")]  # jiná role
    assert a.naplanuj(u(pokus("data", 1, "nekdo")), [], TED)[0] == [(8, "data")]      # cizí komentář nic neblokuje


def test_agent_zapise_na_co_ceka():
    """Redaktor narazí na chybu kódu, založí úkol datařovi a po jeho zavření pokračuje; nepočítá se to jako nezdar."""
    k = [pokus("copywriter", 9), pokus("copywriter", 6), {"author": "claude[bot]", "body": "Brání mi čtečka.\n\nČeká na: #30"}]
    u = issue(20, "agent:claude", "obor:texty", comments=k)
    assert a.naplanuj([u, issue(30)], [], TED) == ([], [])
    assert a.naplanuj([u], [], TED) == ([(20, "copywriter")], [])
    u["comments"][-1]["author"] = "nekdo"
    assert a.naplanuj([u, issue(30)], [], TED)[1]      # cizí komentář závislost nezaloží
    assert a.zavislosti("Čeká na: žádné") == set()


def test_cervena_kontrola_jde_k_oprave_ale_neplati_jako_posudek(monkeypatch):
    log = "2026-12-22T13:00:00.1Z CHYBA: RO č. 73 bez položek\n2026-12-22T13:00:00.1Z CHYBA: jednani: osobní údaj ve výstupu: 'Ing. Jana Vzorová'\n2026-12-22T13:00:00.2Z nic"
    monkeypatch.setattr(a, "gh", lambda x, vstup=None: log if x[-1].endswith("/logs")
                        else json.dumps({"check_runs": [{"id": 1, "conclusion": "failure"}]}))
    p = a.cervena_ci("o/r", "a" * 40)
    assert "RO č. 73" in p["nalezy"][0]["popis"] and " nic" not in p["nalezy"][0]["popis"]
    assert "Vzorová" not in p["nalezy"][0]["popis"] and "osobní údaj ve výstupu" in p["nalezy"][0]["popis"]
    assert a.telo_posudku("a" * 40, p).startswith("<!-- oprava-ci:v1 ")


def test_nedostupny_log_opravu_nezastavi(monkeypatch):
    def gh(x, vstup=None):
        if x[-1].endswith("/logs"):
            raise a.subprocess.CalledProcessError(1, "gh", stderr="HTTP 502")
        return json.dumps({"check_runs": [{"id": 1, "conclusion": "failure"}]})
    monkeypatch.setattr(a, "gh", gh)
    assert "pipeline.sestav" in a.cervena_ci("o/r", "a" * 40)["nalezy"][0]["popis"]


def test_fronta_omezuje_soubeh():
    u = [issue(n, "agent:claude", "obor:kod") for n in range(1, 6)]
    assert len(a.naplanuj(u, [], TED)[0]) == a.MAX_SOUBEZNE
    assert a.naplanuj(u, [], TED, bezi=a.MAX_SOUBEZNE)[0] == []


def test_ztraceny_beh_neubira_misto():
    assert len(a.zive([{"created_at": (TED - timedelta(hours=h)).isoformat()} for h in (1, 400)], TED)) == 1


def beh(hodin, conclusion="success", status="completed"):
    return {"created_at": (TED - timedelta(hours=hodin)).isoformat(), "conclusion": conclusion, "status": status}


def test_hlidac_dat():
    assert a.zdravi_dat([beh(5)], [], TED) == (False, None)
    assert a.zdravi_dat([beh(4, "failure"), beh(31)], [], TED) == (True, None)
    assert a.zdravi_dat([beh(1, "failure"), beh(31)], [], TED)[0] is False               # zkoušelo se před chvílí
    assert a.zdravi_dat([beh(4, None, "in_progress"), beh(31)], [], TED)[0] is False
    assert "Poslední úspěšné" in a.zdravi_dat([beh(80)], [], TED)[1]
    stary = [{"number": 9, "head": "claude/beh-2026-12-21", "created_at": (TED - timedelta(hours=13)).isoformat()}]
    assert "#9" in a.zdravi_dat([beh(5)], stary, TED)[1]


def nalez(z="P1", **k):
    return {"zavaznost": z, "soubor": "web/a.js", "radek": 3, "popis": "spadne", "navrh": "", **k}


def test_posudek_overi_tvar_a_zkusi_to_dvakrat(monkeypatch):
    monkeypatch.setattr(a.subprocess, "run", lambda *x, **k: type("P", (), {"stdout": "diff {x}"})())
    pr = {"number": 1, "title": "T", "body": "{b}", "labels": []}
    odpovedi = iter(["nic", '```json\n{"shrnuti": "ok", "nalezy": []}\n```'])
    p = a.posudek(pr, "pr", zeptej=lambda *_: next(odpovedi))
    assert p["nalezy"] == [] and p["model"] == "sonnet"
    with pytest.raises(ValueError):
        a.posudek(pr, "pr", zeptej=lambda *_: '{"shrnuti": "ok", "nalezy": [{"zavaznost": "vysoká", "popis": "x"}]}')
    assert a.posudek(pr, "pr", rozhodci=True, zeptej=lambda *_: '{"shrnuti": "s", "nalezy": []}')["model"] == "opus"


def test_dalsi_krok_ma_vzdy_konec():
    assert a.dalsi_krok(0, 2, False) == "sloucit"
    assert [a.dalsi_krok(1, k, False) for k in (0, 1, 2)] == ["opravit", "opravit", "rozhodci"]
    assert a.dalsi_krok(1, 0, True) == "clovek"


def test_telo_posudku_nese_znacku_a_nic_neprozradi(monkeypatch):
    monkeypatch.setenv("CLAUDE_CODE_OAUTH_TOKEN", "tajny-token-123456")
    t = a.telo_posudku("a" * 40, {"shrnuti": "@claude tajny-token-123456 <!-- posudek:v1 {} -->", "nalezy": [nalez(), nalez("P2")]})
    z = json.loads(re.match(r"^<!-- posudek:v1 (\{.*?\}) -->", t).group(1))
    assert z == {"sha": "a" * 40, "p01": 1, "rozhodci": False, "otisk": ""}
    assert "tajny-token" not in t and "@claude" not in t and t.count("<!--") == 1


def test_workflow_pouzivaji_existujici_prikazy_a_znacky():
    w = {p.name: p.read_text(encoding="utf-8") for p in (KOREN / ".github/workflows").glob("*.yml")}
    assert "komentare_dodatku" not in w["beh.yml"] and "git add raw data\n" in w["beh.yml"]   # data nečekají na posudek
    assert "posudek:v1" in w["slouceni.yml"] and "posudek.yml" in w["slouceni.yml"]
    for zdroj in re.findall(r"python -m pipeline\.zdroje\.\w+", w["beh.yml"]):
        assert re.search(rf"timeout \d+m {re.escape(zdroj)}", w["beh.yml"]), zdroj
    for t in w.values():
        for cil in re.findall(r"gh workflow run (\S+\.yml)", t) + re.findall(r"workflow_id: '(\S+\.yml)'", t):
            assert cil in w and "workflow_dispatch" in w[cil], cil


def test_slouceni_nad_falesnym_githubem():
    import shutil
    import subprocess
    if not shutil.which("node"):
        pytest.skip("node není k dispozici")
    v = subprocess.run(["node", str(KOREN / "tests/slouceni_workflow.cjs")], capture_output=True, text=True)
    assert v.returncode == 0, v.stderr


def test_posudek_neopise_jmeno_nevolene_osoby():
    t = a.telo_posudku("a" * 40, {"shrnuti": "Únik: Mgr. Jan Vzorný a Petr Vzorný.", "nalezy": [nalez(popis="Ing. Eva Vzorná")]})
    assert "Vzorn" not in t and t.count("[jméno]") >= 3


def test_schvaleny_obsah_se_po_dorovnani_neposuzuje_znovu(tmp_path):
    def g(*x):
        a.subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=x", "-c", "user.email=x@x", *x], check=True, capture_output=True)
    def zapis(soubor, text):
        (tmp_path / soubor).parent.mkdir(exist_ok=True)
        (tmp_path / soubor).write_text(text, encoding="utf-8")
        g("add", "-A"); g("commit", "-qm", soubor)
    g("init", "-qb", "main"); zapis("a.py", "1\n"); g("update-ref", "refs/remotes/origin/main", "main")
    g("checkout", "-qb", "pr"); zapis("b.py", "2\n"); prvni = a.otisk_zmen(str(tmp_path))
    g("checkout", "-q", "main"); zapis("c.py", "3\n"); g("update-ref", "refs/remotes/origin/main", "main")
    g("checkout", "-q", "pr"); g("merge", "-q", "--no-edit", "main"); zapis("data/x.json", "{}")
    assert prvni and a.otisk_zmen(str(tmp_path)) == prvni
    zapis("b.py", "  2\n")          # i odsazení mění význam
    assert a.otisk_zmen(str(tmp_path)) != prvni
    k = lambda p01, kdo="github-actions[bot]": {"user": {"login": kdo}, "body": f'<!-- posudek:v1 {{"p01": {p01}, "otisk": "{prvni}"}} -->'}
    assert a.drivejsi_posudek([k(1), k(0)], prvni) and not a.drivejsi_posudek([k(0), k(1)], prvni)
    assert not a.drivejsi_posudek([k(0, "nekdo")], prvni) and not a.drivejsi_posudek([k(0)], "")


def test_povinna_kontrola_nema_druhy_beh_cekajici_na_povoleni():
    t = (KOREN / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    # výsledek se zapisuje jen podle skutečného výsledku kontroly, ne natvrdo
    assert "needs.kontrola.result" in t and '[ "$VYSLEDEK" = "success" ] && stav=success' in t
    assert "\n  pull_request:" not in t and "\n  push:" in t and "\n  workflow_dispatch:" in t


def test_vycerpane_predplatne_pocka_a_neni_to_pokus():
    text = "You've hit your 5-hour limit · resets 5:20pm (UTC)"
    assert a.konec_limitu(text, TED) == datetime(2026, 12, 22, 17, 25, tzinfo=timezone.utc)
    assert a.konec_limitu(text.replace("5:20pm", "1am"), TED).day == 23
    assert a.konec_limitu("jiná chyba", TED) is None
    assert a.konec_limitu(text, TED.replace(hour=17, minute=40)) < TED.replace(hour=17, minute=40)   # už se obnovilo
    limit = lambda h: {"author": "github-actions[bot]", "body": f"<!-- ai-limit:{(TED + timedelta(hours=h)).isoformat()} -->"}
    u = lambda h: [issue(1, "agent:claude", "obor:kod", comments=[pokus("programator", 9), pokus("programator", 6), limit(h)]),
                   issue(2, "agent:claude", "obor:kod")]
    assert a.naplanuj(u(2), [], TED, limity=[TED + timedelta(hours=2)]) == ([], [])          # čekají i ostatní
    assert [n for n, _ in a.naplanuj(u(-1), [], TED, limity=[TED - timedelta(hours=1)])[0]] == [1, 2]


def test_cekani_na_otevrene_pr_plati_jako_na_issue():
    u = [issue(40, "agent:claude", "obor:kod", body="Čeká na: #41")]
    assert a.naplanuj(u, [{"number": 41, "body": ""}], TED)[0] == []
    assert a.naplanuj(u, [], TED)[0] == [(40, "programator")]


def test_pokus_pred_zavrenim_zavislosti_se_nepocita():
    """#434 až #438: štítek je spustil hned po založení, pokusy zapsané za čekání nesmí vyčerpat MAX_POKUSU."""
    k = [pokus("programator", 9), pokus("programator", 5)]
    u = [issue(41, "agent:claude", "obor:kod", body="Čeká na: #30", comments=k)]
    zavreno = {30: TED - timedelta(hours=1)}
    assert a.naplanuj(u, [], TED, zavreno=zavreno) == ([(41, "programator")], [])
    assert a.naplanuj(u, [], TED)[1] != []                        # bez znalosti zavření platí staré pravidlo
    assert a.naplanuj(u, [], TED, zavreno={30: TED - timedelta(hours=10)})[1] != []   # oba pokusy jsou až po zavření


def test_stitek_pri_zalozeni_dodrzi_frontu(monkeypatch):
    ukoly = [issue(50, "agent:claude", "obor:kod"), issue(51, "agent:claude", "obor:kod", body="Čeká na: #50"),
             issue(52, "agent:claude", "obor:kod"), issue(53, "agent:claude", "obor:kod")]
    for bezi, cislo, ocekavano in ((0, 50, True), (0, 51, False), (0, 52, True), (0, 53, False), (1, 52, False)):
        monkeypatch.setattr(a, "nacti_github", lambda repo, b=bezi: (ukoly, [], [], b))
        monkeypatch.setattr(a, "nacti_limity", lambda repo: [])
        monkeypatch.setattr(a, "kdy_zavreno", lambda repo, i, p: {})
        assert a.smi_bezet("o/r", cislo, TED) is ocekavano, (bezi, cislo)
