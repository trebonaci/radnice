"""Jeden seznam Projekty se zobrazením na mapě (#434, docs/NAVRH-ZJEDNODUSENI.md)."""
import functools
import html
import http.server
import json
import re
import shutil
import subprocess
import threading
from urllib.parse import quote

import pytest

from web import build

PROHLIZEC = next((shutil.which(p) for p in ("chromium", "chromium-browser", "google-chrome") if shutil.which(p)), None)
pytestmark = pytest.mark.skipif(not PROHLIZEC, reason="Chromium není k dispozici")

# před webem: zapamatuje si parametry testu (web je z adresy odstraní)
PRED = ("<script>window.T=new URLSearchParams(location.search);"
        "if(T.get('bez'))Object.defineProperty(window,'L',{get(){},set(){}})</script>")
# po webu: klik=<selektor>[|<selektor>] klepne, vse=1 zobrazí celý seznam; výsledek se zapíše na <body>
PO = """<script>{
  for(const s of (T.get("klik")||"").split("|").filter(Boolean)) document.querySelector(s).click();
  if(T.get("vyber")){const [id,v]=T.get("vyber").split(":");document.querySelector(`#${id} input[value="${v}"]`).click();}
  if(T.get("vse")) for(let b;(b=document.querySelector("[data-pvic]"));) b.click();
  const stisk=a=>[...document.querySelectorAll(`[data-${a}][aria-pressed=true]`)].map(b=>b.dataset[a]).join();
  const vybrano=id=>document.querySelector(`#${id} input:checked`)?.value||"";
  const ids=s=>[...document.querySelectorAll(s)].map(e=>e.dataset.pid||e.dataset.gisProject).join(" ");
  const d=document.body.dataset;
  d.url=location.pathname+location.search; d.stav=vybrano("pstav"); d.okruh=vybrano("pokruh"); d.zobr=stisk("pzobr");
  d.osa=[...document.querySelectorAll("[data-osa]")].map(e=>e.dataset.osa).join(" ");
  d.seznam=ids(".psez>li"); d.mapa=ids(".gis-list [data-gis-project]");
  d.fokus=[...document.querySelectorAll(".psez>li")].indexOf(document.activeElement);
  // bez=1: mapa se nenačte, projekt ze seznamu přesto ukáže kartu s odkazem
  if(T.get("bez")) setTimeout(()=>{document.querySelector(".gis-row").click();
    const k=document.querySelector(".gis-card");d.karta=k.offsetHeight>0&&k.querySelector(".gis-detail")?"ano":"ne";},1500);
  // osabez=1: hotové akce bez doloženého data dokončení osu neshodí a datum se nevymyslí
  if(T.get("osabez")){const h=projektySeznam().filter(e=>e.typ==="investice"&&e.stav==="hotovo").slice(0,3);
    h.forEach((e,i)=>{e.p.dokonceni=e.p.ukonceni_plneni=null;const r=HARM.find(x=>x.id===e.id);
      r.useky=i<2?[{faze:"priprava",od:"2026-03-01",do:null,otevreno:true}]:[{faze:"stavba",od:"2026-03-01",do:"2026-05-01",otevreno:false,konec_jistota:"posledni_doklad"}];});
    const x=osaHtml(h);d.delky=[["2026-10-29","2026-12-24"],["2026-12-08","2026-12-24"],["2025-01-31","2026-12-24"],["2024-12-24","2026-12-24"],["2026-01-31","2026-02-28"]].map(v=>osaDelka(...v)).join("|");
    d.neznama=x.split("datum neznáme").length-1;d.fajfek=x.split('class="osa-h" style').length-1;}
  // lom=1: popisky u částek a štítky, jejichž text zabírá víc řádků (na šířce telefonu)
  if(T.get("lom")){while(document.querySelector("[data-pvic],[data-rvic]"))document.querySelector("[data-pvic],[data-rvic]").click();
    const m=document.querySelectorAll(".psez .c small,.zpr .cena>*,.psez .pill,.zpr .pill,.psez .obl,.por-s th,.por-4 small,.por-4 b");d.merenych=m.length;d.sirka=innerWidth;
    d.lom=[...m].filter(e=>{const r=document.createRange();r.selectNodeContents(e);const q=[...r.getClientRects()].filter(x=>x.width>2);
      return q.length>1&&q[q.length-1].top-q[0].top>8||q.some(x=>x.right>innerWidth);}).map(e=>e.textContent).join("|");}
  if(T.get("kotva")) d.kotvy=JSON.stringify([{type:"MultiPoint",coordinates:[[14.7,49],[14.8,49.1]]},
    {type:"GeometryCollection",geometries:[{type:"Point",coordinates:[14.7,49]},{type:"LineString",coordinates:[[14.7,49],[14.8,49]]}]}].map(gisKotva));
  // gis=1: klepne na každý samostatný bod a ověří, že střed žádné značky nic nezakrývá
  if(T.get("gis")) setTimeout(()=>{
    const znacky=()=>[...document.querySelectorAll(".gis-marker")],plocha=document.querySelector(".gis-plocha");plocha.scrollIntoView();
    const zakryte=()=>{const c=plocha.getBoundingClientRect();return znacky().filter(e=>{const r=e.getBoundingClientRect(),x=r.x+r.width/2,y=r.y+r.height/2;
      if(x<c.x||x>c.right||y<c.y||y>c.bottom||y<0||y>innerHeight)return false;const t=document.elementFromPoint(x,y);
      return t&&!t.closest(".gis-card,.gis-ovladani,.gis-podklad,#menu")&&t.closest(".gis-marker")!==e;}).length;};
    let klepnuti=0,nesedi=0,kryte=zakryte();
    for(const id of znacky().map(e=>e.dataset.gisId).filter(i=>!i.includes(" "))){
      const e=znacky().find(m=>m.dataset.gisId===id);if(!e)continue;e.click();klepnuti++;kryte+=zakryte();
      if(document.querySelector(".gis-row[aria-pressed=true]")?.dataset.gisProject!==id||document.querySelector(".gis-card").hidden)nesedi++;}
    Object.assign(d,{klepnuti,nesedi,kryte,skupin:znacky().filter(e=>e.dataset.gisId.includes(" ")).length});
  },1500);
  d.zpet=document.querySelector(".zpet a")?.getAttribute("href")||"";
}</script>"""


@pytest.fixture(scope="module")
def web(tmp_path_factory):
    cil = tmp_path_factory.mktemp("site")
    stranka = build.sestav().replace("<head>", "<head>" + PRED, 1)
    if PRED not in stranka:
        stranka = PRED + stranka
    (cil / "index.html").write_text(stranka + PO, encoding="utf-8")
    shutil.copytree(build.SABLONA.parent / "leaflet", cil / "leaflet")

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


def _otevri(url, okno=None, **test):
    if test:
        url += ("&" if "?" in url else "?") + "&".join(f"{k}={quote(str(v))}" for k, v in test.items())
    p = subprocess.run([PROHLIZEC, "--headless", "--no-sandbox", "--disable-gpu", "--virtual-time-budget=5000", *([f"--window-size={okno}"] if okno else []),
                        "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",   # bez mapových dlaždic ze sítě
                        "--enable-logging=stderr", "--v=0", "--dump-dom", url],
                       capture_output=True, text=True, timeout=90)
    assert "Uncaught" not in p.stderr, p.stderr[-2000:]
    body = re.search(r"<body([^>]*)>", p.stdout).group(1)
    d = {k: html.unescape(v) for k, v in re.findall(r'data-([\w-]+)="([^"]*)"', body)}
    return d, p.stdout


def _vsechny():
    return ([f"investice/{p['id']}" for p in build._json("projekty")]
            + [f"zasobnik/{x['id']}" for x in build._json("zasobnik") if x["typ"] == "polozka"]
            + [f"aktivita/{r['id']}" for r in build._json("harmonogram") if r["typ"] == "aktivita"])


def test_kazdy_projekt_je_v_seznamu_prave_jednou(web):
    d, dom = _otevri(web + "/projekty", vse=1)
    seznam = d["seznam"].split()
    assert sorted(seznam) == sorted(_vsechny()) and len(seznam) == len(set(seznam))
    for namet in (x for x in build._json("zasobnik") if x["typ"] == "namet"):
        assert f'data-pid="zasobnik/{namet["id"]}"' not in dom
    # výchozí pořadí: v realizaci, připravuje se, hotovo
    faze = {f"investice/{p['id']}": {"probiha": 1 if p["stavba_zaplacena"] else 0, "dokonceno": 3}.get(p["faze"], 2) for p in build._json("projekty")}
    poradi = [faze[i] for i in seznam if i in faze]
    assert poradi == sorted(poradi)


@pytest.mark.parametrize("adresa", ["/projekty", "/projekty?stav=hotovo", "/projekty/doprava_prostor?stav=pripravuje",
                                    "/projekty?q=Branná", "/projekty?po-terminu=1"])
def test_mapa_ukazuje_totez_co_seznam(web, adresa):
    seznam, _ = _otevri(web + adresa, vse=1)
    mapa, _ = _otevri(web + adresa, klik='[data-pzobr="mapa"]')
    assert mapa["zobr"] == "mapa" and "mapa=1" in mapa["url"]
    assert sorted(mapa["mapa"].split()) == sorted(seznam["seznam"].split())


@pytest.mark.parametrize("adresa", ["/projekty", "/projekty?stav=pripravuje", "/projekty/doprava_prostor"])
def test_casova_osa_ukazuje_totez_co_seznam(web, adresa):
    """Ondřej 24. 12. 2026: třetí zobrazení projektů. Projekt bez doložených dat je v ose uvedený jménem."""
    seznam, _ = _otevri(web + adresa, vse=1)
    skupiny = {e.split("/")[0] for e in seznam["seznam"].split()}
    vse = "|".join(f'[data-osa-cele="{s}"]' for s in ("pripravuje", "hotovo") if s in adresa or "stav=" not in adresa)
    osa, dom = _otevri(web + adresa + ("&" if "?" in adresa else "?") + "osa=vse", klik=vse)
    assert osa["zobr"] == "osa" and skupiny
    assert sorted(osa["osa"].split()) == sorted(seznam["seznam"].split())


def test_casova_osa_kresli_faze_a_termin_jen_z_dokladu(web):
    p = next(h for h in build._json("harmonogram") if h["typ"] == "investice" and h["faze"] == "dokonceno" and len(h["useky"]) == 3)
    _, dom = _otevri(web + "/projekty?osa=vse&stav=hotovo", klik='[data-osa-cele="hotovo"]')
    radek = re.search(rf'data-osa="investice/{re.escape(p["id"])}".*?</li>', _karty(dom), re.S).group(0)
    assert [radek.count(f"osa-u u-{f}") for f in ("priprava", "soutez", "stavba", "plan")] == [1, 1, 1, 0]
    assert radek.count("osa-h") == 1 and "osa-t" not in radek      # u hotové akce se termín nekreslí


def test_casova_osa_netvrdi_vic_nez_doklady(web):
    """Posudek #465: podpis smlouvy není začátek stavby, hotová akce bez data dokončení nemá fajfku ani datum."""
    d, dom = _otevri(web + "/projekty?osa=1", osabez=1)
    assert (d["neznama"], d["fajfek"]) == ("3", "0")
    assert d["delky"] == "1 měsíc|16 dní|1 rok 10 měsíců|2 roky|28 dní"      # „nejméně“ jen celé uplynulé měsíce
    dom = _karty(_otevri(web + "/projekty?osa=1")[1])
    assert "Staví se od" not in dom and "Smlouvy sledujeme" not in dom
    for h in build._json("harmonogram"):
        plan = (h["useky"][-1].get("planovany_konec") or {}).get("datum") if h["faze"] == "probiha" else None
        if plan and plan < "2026-12-20":
            assert re.search(rf'data-osa="investice/{re.escape(h["id"])}".*?ukončení nezapsané', dom, re.S)


def test_casova_osa_bez_useku_vypise_projekty_jmenem(web):
    """Posudek #465: hotová položka zásobníku začátek doložený má, jen se na ose nekreslí."""
    d, dom = _otevri(web + "/projekty?osa=1&q=" + quote("Chmelnici"))
    dom = _karty(dom)
    assert d["osa"] == "zasobnik/mk-na-chmelnici" and "Hotovo, na ose je nezobrazujeme" in dom
    assert "Bez doloženého začátku" not in dom and "osa-hlava" not in dom


def test_zmena_filtru_v_mape_zmeni_mapu(web):
    mapa, _ = _otevri(web + "/projekty?mapa=1", vyber="pstav:hotovo")
    seznam, _ = _otevri(web + "/projekty?stav=hotovo", vse=1)
    assert sorted(mapa["mapa"].split()) == sorted(seznam["seznam"].split())


@pytest.mark.parametrize("adresa,url,stav,okruh,zobr", [
    ("/investice", "/projekty", "", "", ""),
    ("/investice/skoly", "/projekty/skoly", "", "skoly", ""),
    ("/stavby/skoly", "/projekty/skoly", "", "skoly", ""),
    ("/pripravovane", "/projekty?stav=pripravuje", "pripravuje", "", ""),
    ("/zasobnik", "/projekty?stav=pripravuje", "pripravuje", "", ""),
    ("/dokoncene", "/projekty?stav=hotovo", "hotovo", "", ""),
    ("/mapa", "/projekty?mapa=1", "", "", "mapa"),
    ("/mapa/sport_kultura", "/projekty/sport_kultura?mapa=1", "", "sport_kultura", "mapa"),
    ("/mapa?kreslit=abc", "/projekty?mapa=1&kreslit=abc", "", "", "mapa"),
    ("/harmonogram", "/projekty?osa=1", "", "", "osa"),
    ("/casova-osa", "/projekty?osa=1", "", "", "osa"),
    ("/projekty/skoly?osa=vse", "/projekty/skoly?osa=vse", "", "skoly", "osa"),
    ("/priprava-neexistuje", "/projekty?stav=pripravuje", "pripravuje", "", ""),
])
def test_stare_adresy(web, adresa, url, stav, okruh, zobr):
    d, _ = _otevri(web + adresa)
    assert (d["str"], d["url"], d["stav"], d["okruh"], d["zobr"]) == ("projekty", url, stav, okruh, zobr)


def test_karty_a_dodavatel_funguji(web):
    p = build._json("projekty")[0]
    x = next(x for x in build._json("zasobnik") if x["typ"] == "polozka")
    assert _otevri(web + f"/{p['id']}")[0]["str"] == "detail"
    assert _otevri(web + f"/priprava-{x['id']}")[0]["str"] == "pripravovane"
    firma = next(c["dodavatel"]["nazev"] for p in build._json("projekty") for c in p["casti"]
                 if c["dodavatel"]["nazev"].endswith("s.r.o."))
    _, dom = _otevri(web + "/projekty?q=" + quote(firma), klik=".psez a")
    slug = re.search(r'href="/dodavatel/([a-z0-9-]+)"', dom).group(1)
    d, dom = _otevri(web + f"/dodavatel/{slug}")
    assert d["str"] == "dodavatel" and "Dodavatel města" in dom


def test_filtry_se_neprenaseji_a_zpet_vede_na_vybrany_seznam(web):
    menu = 'nav#menu a[href="/projekty"]'
    for adresa in ("/projekty/skoly?stav=hotovo", "/deje/skoly"):
        d, _ = _otevri(web + adresa, klik=menu)
        assert (d["url"], d["stav"], d["okruh"]) == ("/projekty", "", ""), adresa
    d, _ = _otevri(web + "/projekty?stav=hotovo", klik=".psez a")
    assert d["str"] == "detail" and d["zpet"] == "/projekty?stav=hotovo"
    d, _ = _otevri(web + "/projekty?stav=hotovo", klik=".psez a|.zpet a")
    assert (d["url"], d["stav"]) == ("/projekty?stav=hotovo", "hotovo")


def test_zobrazit_dalsi_preda_fokus_prvni_nove_polozce(web):
    d, _ = _otevri(web + "/projekty", klik="[data-pvic]")
    assert d["fokus"] == "30" and len(d["seznam"].split()) == 60


def test_prazdny_vyber_netvrdi_ze_projekt_neexistuje(web):
    _, dom = _otevri(web + "/projekty?q=xyzxyzxyz")
    assert "Mezi projekty, které sledujeme, takový není. Neznamená to, že neexistuje." in dom


def test_stare_adresy_rozpoctu_a_cisel_vedou_na_penize(web):
    for stara in ("/rozpocet", "/cisla"):
        d, dom = _otevri(web + stara)
        assert (d["str"], d["url"]) == ("penize", "/penize"), stara
        assert "Dodatky, co zdražují nebo mění termín" in dom and "Cena probíhajících akcí" in dom
        assert "Investice v rozpočtu" in dom and "Smlouvy, zakázky a dotace" in dom
    dom = _karty(_otevri(web + "/penize")[1])
    assert "Kolik Třeboň investuje proti podobným obcím" in dom and dom.count('class="otz"') == 5 + 2 + 3   # na obyvatele, běžné (bez nájmu lázní) a celkové příjmy
    # přepínač na obyvatele / běžné příjmy / celkové příjmy ukáže vždy právě jeden základ
    assert re.findall(r'data-srov="([^"]*)"(?! hidden)', dom) == [""]
    for zaklad in ("sluzby-bezne-prijmy", "sluzby-celkove-prijmy"):
        klik = _karty(_otevri(web + "/penize", klik=f'[data-srovnat="{zaklad}"]')[1])
        assert re.findall(r'data-srov="([^"]*)"(?! hidden)', klik) == [zaklad]
    maj = dom.split('id="pen-majetek"', 1)[1].split("</section>", 1)[0]
    assert "<b>0\u00a0Kč</b>" in maj.replace("0 Kč", "0\u00a0Kč") and "181,8" in maj and "github.com" not in dom
    assert dom.count("Cena probíhajících akcí") == 1 and dom.count("Dodatky, co zdražují nebo mění termín") == 1


def _karty(dom):
    """Vykreslený obsah stránky bez zdrojového kódu skriptu, který je v DOM také."""
    return dom.split('id="karty"', 1)[1].split("</main>", 1)[0]


def test_souhrnne_hodnoty_nejsou_na_dvou_strankach(web):
    # souhrny peněz jsou jen na /penize; Projekty a Rozhodnutí je neopakují
    for adresa in ("/projekty", "/"):
        dom = _karty(_otevri(web + adresa)[1])
        assert "Cena probíhajících akcí" not in dom and "Dodatky, co zdražují" not in dom, adresa
    dom = _karty(_otevri(web + "/penize")[1])
    assert "usnesení</small>" not in dom and "investičních akcí</small>" not in dom


# ---------- proti návratu duplicit (#438) ----------
def test_zadny_projekt_ve_dvou_seznamech_a_zadne_usneseni_na_dvou_strankach(web):
    """Stránky z menu se berou ze šablony, takže test projde i nově přidanou stránku."""
    menu = re.search(r'<nav id="menu".*?</nav>', build.SABLONA.read_text(encoding="utf-8"), re.S).group(0)
    stranky = re.findall(r'href="(/[^"]*)"', menu)   # odkaz na hlavní web není stránka Radnice
    assert "/" in stranky and "/projekty" in stranky
    projekty, usneseni = [], []
    for adresa in stranky:
        dom = _karty(_otevri(web + adresa, vse=1)[1])
        if 'data-pid="' in dom:
            projekty.append(adresa)
        ids = re.findall(r'<li id="((?:rm|zm)-[\w-]+)"', dom)
        assert len(ids) == len(set(ids)), adresa
        if ids:
            usneseni.append(adresa)
    assert projekty == ["/projekty"] and usneseni == ["/"]


def test_usneseni_patri_nejvys_k_jednomu_mistu():
    """Stránka místa opakuje jen „svá“ usnesení (návrh: jedna stránka na místo), nikdy tatáž na dvou místech."""
    zmeny = build._json("zmeny")
    mista = {}
    for m in build._json("mista"):
        ids = set(m.get("zmeny") or []) | {z["id"] for z in zmeny if z.get("misto_id") == m["id"]}
        for u in {z["usneseni_id"] for z in zmeny if z["id"] in ids}:
            mista.setdefault(u, []).append(m["id"])
    assert mista and all(len(v) == 1 for v in mista.values()), {u: v for u, v in mista.items() if len(v) > 1}


def test_radky_dodatku_a_dodavatele_maji_nazev_oblasti(web):
    """Posudek #448: barevný pruh u řádku zanikl, oblast musí být napsaná slovy."""
    nazvy = [o["nazev"] for o in build._json("okruhy")]
    def oblasti(adresa, trida):
        dom = _karty(_otevri(web + adresa)[1])
        radky = re.findall(rf'<li class="o-[\w]+">.*?<span class="{trida}">(.*?)</a></li>', dom)
        assert radky, adresa
        for r in radky:
            assert any(html.escape(n, quote=False) in r for n in nazvy), (adresa, r)
    oblasti("/penize", "dz-n")
    firma = next(c["dodavatel"]["nazev"] for p in build._json("projekty") for c in p["casti"]
                 if c["dodavatel"]["nazev"].endswith("s.r.o."))
    _, dom = _otevri(web + "/projekty?q=" + quote(firma), klik=".psez a")
    oblasti("/dodavatel/" + re.search(r'href="/dodavatel/([a-z0-9-]+)"', dom).group(1), "dl-n")


@pytest.mark.skipif(not PROHLIZEC, reason="Chromium není k dispozici")
def test_na_kazdou_znacku_v_mape_jde_klepnout_i_pri_vyberu_jine(web):
    """Ondřej 24. 12. 2026: u některých bodů nefungovalo kliknutí, když byl vybraný jiný bod."""
    d, _ = _otevri(web + "/projekty?mapa=1", gis=1)
    assert int(d["klepnuti"]) >= 5 and int(d["skupin"]) >= 1
    assert d["nesedi"] == "0" and d["kryte"] == "0"


@pytest.mark.skipif(not PROHLIZEC, reason="Chromium není k dispozici")
def test_karta_projektu_funguje_i_kdyz_se_mapa_nenacte(web):
    d, dom = _otevri(web + "/projekty?mapa=1", bez=1)
    assert "Mapu se nepodařilo načíst" in dom and d["karta"] == "ano"


@pytest.mark.skipif(not PROHLIZEC, reason="Chromium není k dispozici")
def test_poloha_s_vice_body_ma_misto_pro_znacku(web):
    d, _ = _otevri(web + "/projekty?mapa=1", kotva=1)
    kotvy = json.loads(d["kotvy"])
    assert kotvy[0] == [49, 14.7] and kotvy[1] == pytest.approx([49, 14.75])


@pytest.mark.skipif(not PROHLIZEC, reason="Chromium není k dispozici")
@pytest.mark.parametrize("adresa", ["/projekty", "/", "/penize"])
def test_popisky_u_castek_se_na_telefonu_nelamou(web, adresa):
    """Ondřej 24. 12. 2026: „cena přípravy podle / smluv“ se lámalo do dvou řádků."""
    d, _ = _otevri(web + adresa, okno="390,844", lom=1)
    assert int(d["merenych"]) > 5 and int(d["sirka"]) <= 500
    assert d["lom"] == ""


def test_studie_ani_zaplacena_stavba_netvrdi_vic(web):
    """Ondřej 26. 12. 2026: zadaná studie není příprava projektu; zaplacená stavba bez zapsaného konce není „v realizaci“ (#476)."""
    studie = [x["id"] for x in build._json("zasobnik") if x["typ"] == "polozka" and x["faze"] == "zasobnik" and x["pripravenost"]["stupen"] == "studie"]
    zaplacene = [p["id"] for p in build._json("projekty") if p["stavba_zaplacena"]]
    if studie:
        dom = _karty(_otevri(web + f"/priprava-{studie[0]}")[1])
        assert "V zásobníku · zadaná studie" in dom
        assert re.search(r'class="ted"><b>Zadaná studie</b><span>tady je teď', dom) and "Zadání projektu v dokladech zatím nemáme" in dom
    if zaplacene:
        dom = _karty(_otevri(web + f"/{zaplacene[0]}")[1])
        assert "Stavba zaplacená, dokončení město nezapsalo" in dom and "Staví se" not in dom and "Stavba probíhá" not in dom
        assert f"investice/{zaplacene[0]}" not in _otevri(web + "/projekty?stav=realizace", vse=1)[0]["seznam"].split()
        assert f"investice/{zaplacene[0]}" in _otevri(web + "/projekty?stav=zaplaceno", vse=1)[0]["seznam"].split()
