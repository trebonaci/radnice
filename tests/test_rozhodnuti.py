"""Jeden seznam Rozhodnutí místo Co se děje, Usnesení a Míst a služeb (#433, docs/NAVRH-ZJEDNODUSENI.md)."""
import collections
import functools
import http.server
import json
import re
import shutil
import subprocess
import sys
import threading

import pytest

from web import build
from web.zpravy import rozhodnuti_pro_web, zpravy_pro_web


def _seznam():
    return rozhodnuti_pro_web(build.usneseni_pro_web(build._json("usneseni"), build._json("jednani")),
                              zpravy_pro_web(build._json("zpravy"))["zpravy"],
                              build._json("zmeny"))


def test_kazde_usneseni_je_v_seznamu_prave_jednou():
    r = _seznam()
    usneseni = [u["id"] for u in build._json("usneseni")]
    pocty = collections.Counter(x["id"] for x in r if x["typ"] == "u")
    assert set(pocty) == set(usneseni), "usnesení chybí nebo přebývá"
    assert all(n == 1 for n in pocty.values()) and len(usneseni) == len(set(usneseni))
    # usnesení se nevrací jako samostatná zpráva (změna, usnesení, rozpočtové opatření)
    zpravy = {x["id"] for x in r if x["typ"] == "z"}
    assert not any(x["druh"] in ("zmena", "usneseni", "rozpoctove_opatreni") for x in r if x["typ"] == "z")
    assert not {f"zprava-{u}" for u in usneseni} & zpravy


def test_veta_pro_lidi_je_uvnitr_usneseni():
    r = {x["id"]: x for x in _seznam()}
    zmeny = build._json("zmeny")
    assert zmeny, "data/zmeny.json je prázdné"
    for z in zmeny:
        assert r[z["usneseni_id"]]["pro_lidi"]["text"] == z["text"]
    assert sum(1 for x in r.values() if x.get("pro_lidi")) == len({z["usneseni_id"] for z in zmeny})


def test_seznam_je_od_nejnovejsiho_a_proceduralni_jsou_oznacena():
    r = _seznam()
    data = [x["datum"] or "" for x in r]
    assert data == sorted(data, reverse=True)
    assert any(x.get("proc") for x in r) and not any(x.get("proc") for x in r if x["typ"] == "z")


def test_parovani_na_vzorku():
    us = [{"id": "rm-1-u2", "datum": "2026-12-02", "organ": "rada", "cislo": "RM 2", "tema": "Program jednání rady",
           "shrnuti": "S2", "okruh": "rozvoj_sprava"},
          {"id": "rm-1-u10", "datum": "2026-12-02", "organ": "rada", "cislo": "RM 10", "tema": "Nájem hřiště",
           "shrnuti": "S10", "okruh": "sport_kultura"},
          {"id": "rm-1-u3", "datum": "2026-12-02", "organ": "rada", "cislo": "RM 3", "tema": "Rozpočtové opatření č. 1"}]
    zp = [{"id": "zprava-zmena-rm-1-u10", "druh": "zmena", "datum": "2026-12-02", "projekt_id": "hriste", "zdroje": []},
          {"id": "zprava-rm-1-u3", "druh": "rozpoctove_opatreni", "datum": "2026-12-02", "shrnuti": "Položky",
           "castka": {"hodnota": 5, "s_dph": None, "druh": "rozpoctove_opatreni"}, "jistota": "doloženo", "zdroje": []},
          {"id": "zprava-rs-1", "druh": "smlouva", "datum": "2026-12-05", "zdroje": []}]
    zm = [{"id": "zmena-rm-1-u10", "usneseni_id": "rm-1-u10", "text": "Hřiště bude otevřené.", "pro_obcany_ai": True}]
    r = rozhodnuti_pro_web(us, zp, zm)
    assert [x["id"] for x in r] == ["zprava-rs-1", "rm-1-u10", "rm-1-u3", "rm-1-u2"]   # číslo usnesení číselně
    u10, u3, u2 = r[1], r[2], r[3]
    assert u10["pro_lidi"] == {"text": "Hřiště bude otevřené.", "plati_od": None, "ai": True, "misto_id": None}
    assert u3["druh"] == "rozpoctove_opatreni" and u3["castka"]["hodnota"] == 5 and u3["shrnuti"] == "Položky"
    assert u2["proc"] and not u10["proc"]


# ---------- staré adresy v prohlížeči (headless Chromium; bez něj se test přeskočí) ----------
PROHLIZEC = next((shutil.which(p) for p in ("chromium", "chromium-browser", "google-chrome") if shutil.which(p)), None)


@pytest.fixture(scope="module")
def web(tmp_path_factory):
    cil = tmp_path_factory.mktemp("site")
    # ?oblast=<id> po načtení vybere oblast ve filtru (přechod uvnitř webu)
    klik = """<script>{const k=new URLSearchParams(location.search).get("oblast");
      if(k){const n=history.length;document.querySelector(`#roblast input[value="${k}"]`).click();
        Object.assign(document.body.dataset,{pribylo:history.length-n,fokus:document.activeElement.name+":"+document.activeElement.value,url:location.pathname});}}</script>"""
    (cil / "index.html").write_text(build.sestav() + klik, encoding="utf-8")

    class H(http.server.SimpleHTTPRequestHandler):
        def send_head(self):   # jako Cloudflare Pages: neznámá cesta → index.html
            if not (cil / self.path.split("?")[0].lstrip("/")).is_file():
                self.path = "/index.html"
            return super().send_head()

        def log_message(self, *a):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(H, directory=str(cil)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


def _otevri(url):
    p = subprocess.run([PROHLIZEC, "--headless", "--no-sandbox", "--disable-gpu", "--virtual-time-budget=5000",
                        "--enable-logging=stderr", "--v=0", "--dump-dom", url],
                       capture_output=True, text=True, timeout=90)
    assert "Uncaught" not in p.stderr, p.stderr[-2000:]
    return p.stdout


def _stranka(dom):
    return re.search(r'<body[^>]*data-str="([^"]*)"', dom).group(1)


def _oblast(dom):
    m = re.search(r'<fieldset class="volby" id="roblast">(.*?)</fieldset>', dom, re.S)
    if not m:
        return None
    v = re.search(r'value="(\w*)" checked', m.group(1))
    return v.group(1) if v else ""


def test_prakticky_odkaz_z_anotace_dojde_do_rozhodnuti():
    """#486: odkaz z anotace (ceník vodného 2027) se neztrácí; bez odkazu nebo s adresou mimo https nic."""
    r = {x["id"]: x for x in _seznam() if x["typ"] == "u"}
    odkaz = r["rm-2026-j3-u62"]["pro_lidi"]["odkaz"]
    assert odkaz["url"] == "https://www.mv-trebon.cz/c-13-vodne-a-stocne.html" and "2027" in odkaz["text"]
    us = [{"id": "a-u1", "datum": "2026-12-02", "organ": "rada", "cislo": "1"},
          {"id": "a-u2", "datum": "2026-12-02", "organ": "rada", "cislo": "2"}]
    zm = [{"id": "zmena-a-u1", "usneseni_id": "a-u1", "text": "T", "odkaz": {"url": "http://x.cz", "text": "X"}},
          {"id": "zmena-a-u2", "usneseni_id": "a-u2", "text": "T"}]
    assert all("odkaz" not in x["pro_lidi"] for x in rozhodnuti_pro_web(us, [], zm))


@pytest.mark.skipif(not PROHLIZEC, reason="Chromium není k dispozici")
def test_karta_ukazuje_odkaz_na_cenik_i_v_obcanskem_filtru(web):
    """#486: v DOM karty usnesení RM 62/2026-3 je vedle odkazu na zápis klikací odkaz na ceník 2027."""
    dom = _otevri(web + "/rm-2026-j3-u62")
    karta = re.search(r'<li id="rm-2026-j3-u62".*?</li>', dom, re.S).group(0)
    assert re.search(r'<a href="https://www\.mv-trebon\.cz/c-13-vodne-a-stocne\.html"[^>]*rel="noopener"[^>]*>'
                     r'Ceník vodného a stočného pro rok 2027', karta)
    assert "Z-3-26-12-03-A.pdf" in karta


@pytest.mark.skipif(not PROHLIZEC, reason="Chromium není k dispozici")
def test_stare_adresy_vedou_na_rozhodnuti(web):
    usn = build._json("usneseni")
    proc = next(u["id"] for u in usn if re.search(r"ověřovatel|program\w* jednání", u.get("tema") or "", re.I))
    zm = next(u["id"] for u in usn if u["id"].startswith("zm-"))
    misto = build._json("mista")[0]
    kat = usn[0]["kategorie"][0]
    ocekavane = {   # adresa → (stránka, vybraná oblast, co musí být na stránce)
        "/": ("domu", "", 'id="rseznam"'),
        "/deje": ("domu", "", 'id="rseznam"'),
        "/deje/skoly": ("domu", "skoly", 'id="rseznam"'),
        "/usneseni": ("domu", "", 'id="rseznam"'),
        "/usneseni/skoly": ("domu", "skoly", 'id="rseznam"'),
        "/mista": ("domu", "", 'id="rseznam"'),
        "/mista/bydleni_pece": ("domu", "bydleni_pece", 'id="rseznam"'),
        f"/usneseni-{kat}": ("domu", "", "data-rkat"),
        f"/{proc}": ("domu", "", f'id="{proc}" class="o-'),
        f"/{zm}": ("domu", "", f'id="{zm}" class="o-'),
        f"/misto-{misto['id']}": ("misto", None, "Vybraná usnesení"),
        "/misto-neexistuje": ("domu", "", 'id="rseznam"'),
        "/rm-2026-j999-u1": ("domu", "", 'id="rseznam"'),
        "/investice": ("projekty", None, 'id="vysledky"'),
        "/projekty": ("projekty", None, "<h1"),
    }
    for adresa, (stranka, oblast, obsah) in ocekavane.items():
        dom = _otevri(web + adresa)
        assert _stranka(dom) == stranka, adresa
        if oblast is not None:
            assert _oblast(dom) == oblast, adresa
        assert obsah in dom, adresa
    # procedurální usnesení je jinak skryté, otevřené odkazem je vidět a zvýrazněné
    assert f'id="{proc}"' not in _otevri(web + "/")
    assert re.search(rf'id="{proc}" class="o-\w+ cil"', _otevri(web + f"/{proc}"))


@pytest.mark.skipif(not PROHLIZEC, reason="Chromium není k dispozici")
def test_zvyraznene_usneseni_nezustane_po_prechodu_na_oblast(web):
    proc = next(u for u in build._json("usneseni") if re.search(r"ověřovatel|program\w* jednání", u.get("tema") or "", re.I))
    jina = next(o["id"] for o in build._json("okruhy") if o["id"] != proc["okruh"])
    dom = _otevri(web + f"/{proc['id']}?oblast={jina}")
    assert _oblast(dom) == jina
    assert f'id="{proc["id"]}"' not in dom


def test_misto_a_uvod_nevydavaji_cast_usneseni_za_celek():
    s = (build.KOREN / "web" / "site" / "sablona.html").read_text(encoding="utf-8")
    assert "neznamená to, že nepadlo" in s
    assert "z ostatních jen ty od 500 000 Kč" in s   # práh je v pipeline/zpravy.py (PRAH)
    assert "Zatím žádné rozhodnutí" not in s and "Rozhodnutí o tomto místě" not in s


def test_web_se_sestavi_bez_zavislosti():
    """web.yml neinstaluje requirements.txt, sestavení si musí vystačit se standardní knihovnou."""
    kod = ("import sys\n"
           "for m in ('yaml', 'requests', 'bs4', 'lxml', 'pdfplumber', 'pypdf'): sys.modules[m] = None\n"
           "from web import build\nassert len(build.sestav()) > 1000")
    p = subprocess.run([sys.executable, "-c", kod], cwd=build.KOREN, capture_output=True, text=True, timeout=120)
    assert p.returncode == 0, p.stderr[-2000:]


@pytest.mark.skipif(not PROHLIZEC, reason="Chromium není k dispozici")
def test_usneseni_k_vice_projektum_uvadi_vsechny(web):
    projekty = {}
    for p in build._json("projekty"):
        for u in p.get("usneseni") or []:
            projekty.setdefault(u["id"], set()).add(p["id"])
    uid, ocekavane = next((u, p) for u, p in sorted(projekty.items()) if len(p) > 1)
    dom = _otevri(web + f"/{uid}")
    polozka = re.search(rf'<li id="{uid}".*?</li>', dom, re.S).group(0)
    assert "Projekty (naše propojení)" in polozka
    assert all(f'href="/{p}"' in polozka for p in ocekavane)


@pytest.mark.skipif(not PROHLIZEC, reason="Chromium není k dispozici")
def test_zmena_oblasti_nepridava_krok_v_historii_a_nechava_fokus(web):
    """Posudek #448: stejně jako v Projektech; tlačítko Zpět nemá procházet jednotlivé volby filtru."""
    dom = _otevri(web + "/?oblast=skoly")
    body = re.search(r"<body[^>]*>", dom).group(0)
    assert 'data-pribylo="0"' in body and 'data-fokus="roblast:skoly"' in body and 'data-url="/deje/skoly"' in body
    assert _oblast(dom) == "skoly"
