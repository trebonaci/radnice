"""Statický web radnice.trebonaci.cz (#191): web/build.py."""
from web import build


def test_sestaveni_bez_zbylych_znacek():
    html = build.sestav()
    assert "__STITEK__" not in html and "__DATA__" not in html
    assert "neschváleno" not in html
    assert "Nejde o web Města Třeboň" in html


def test_nahled_je_oznaceny():
    assert "neschváleno ke zveřejnění" in build.sestav(nahled=True)


def test_datum_z_behu():
    assert build._datum({"zacatek": "2026-11-21T13:41:17+00:00"}) == "21. 11. 2026"
    assert build._datum({}) == ""


def test_usneseni_pro_web_odkaz_na_stranu_a_razeni():
    from web.build import usneseni_pro_web
    jd = [{"id": "rm-1", "organ": "rada", "cislo": "1", "datum": "2026-11-04", "dokument": {"url": "https://z.pdf"}},
          {"id": "zm-1", "organ": "zastupitelstvo", "cislo": "1", "datum": "2026-11-02", "dokument": {"url": "https://y.pdf"}}]
    us = [{"id": "zm-1-u1", "cislo": "ZM 1/2026-1", "jednani_id": "zm-1", "vysledek_hlasovani": "prijato",
           "shrnuti": "S", "shrnuti_ai": True, "kategorie": ["samosprava"], "citace": {"strany": [4]}},
          {"id": "rm-1-u1", "cislo": "RM 1/2026-1", "jednani_id": "rm-1", "vysledek_hlasovani": "neprijato",
           "pro_obcany": {"text": "P"}, "pro_obcany_ai": True, "kategorie": [], "citace": {"strany": []}}]
    r = usneseni_pro_web(us, jd)
    assert [x["id"] for x in r] == ["rm-1-u1", "zm-1-u1"]
    assert r[1]["url"] == "https://y.pdf#page=4" and r[0]["url"] == "https://z.pdf"
    assert r[0]["shrnuti"] == "P" and r[0]["kategorie"] == ["ostatni"] and r[0]["vysledek"] == "neprijato"


def test_co_se_deje_ma_sest_okruhu_a_sest_polozek_menu():
    import re
    html = build.sestav()
    okruhy = re.search(r"const OK=(\[.*?\]);\n", html)
    assert okruhy and okruhy.group(1).count('"popis"') == 6
    menu = re.search(r'<nav id="menu"[^>]*>(.*?)</nav>', html).group(1)
    assert re.findall(r'href="([^"]*)"', menu) == ["/", "/investice", "/projekty", "/usneseni", "/mista", "/mapa"]
    assert re.findall(r">([^<]+)</a>", menu) == ["Co se děje", "Investice a opravy", "Projekty", "Usnesení", "Místa a služby", "Mapa"]
    # Rozpočet, V číslech, Připravované a Dokončené zůstávají v patičce
    pata = re.search(r"<footer.*?</footer>", html, re.S).group(0)
    for h in ("/pripravovane", "/dokoncene", "/rozpocet", "/cisla"):
        assert f'href="{h}"' in pata
    assert "Tailwind" not in html and "fonts.googleapis" not in html and "cdn." not in html


def test_datum_posledniho_dokladu_a_filtr_bez_zelene_tecky():
    """#283: seznamová karta akce ukazuje datum posledního dokladu („Naposledy“); aktivní filtr má
    výplň + podsvícení (okruh ve své barvě), ne zelenou tečku vlevo."""
    html = build.sestav()
    assert 'class="od-datum"' in html and "Naposledy" in html
    # zelená (limetková) tečka u aktivního filtru je potlačená; aktivní okruh je ve své barvě + podsvícení
    assert ".chips button.on::before,.okr a.on::before{content:none}" in html
    assert ".okr a.on{background:var(--ok" in html and "box-shadow:0 0 0 3px var(--ok-tint" in html


def test_ai_je_znacka_ne_opakovana_veta_a_tlacitko_nahoru():
    """#283: místo opakované věty „…napsala AI, závazné je…“ u položky je kompaktní značka AI
    (vysvětlení v patičce) a je tu tlačítko „zpět na začátek“."""
    html = build.sestav()
    assert "napsala AI, závazné je znění" not in html  # dlouhá věta u položky je pryč
    assert 'class="ai-znacka"' in html and 'title="' in html
    assert 'id="nahoru"' in html and "Zpět na začátek" in html
    assert "U položek se značkou" in html  # vysvětlení AI v patičce


def test_hlavicka_ma_podporu_starostu_a_odkaz_na_hlavni_web():
    """Hlavička jako hlavní web: badge „s podporou Starostů“ (→ starostove.cz) a zpětná navigace na
    trebonaci.cz přes logo/název."""
    html = build.sestav()
    assert 'class="podpora"' in html and "s podporou Starostů" in html
    assert "https://www.starostove.cz" in html
    assert 'class="zn-name" href="https://trebonaci.cz"' in html  # zpět na hlavní web


def test_stare_adresy_se_presmeruji():
    html = build.sestav()
    assert 'stavby:"investice","casova-osa":"projekty"' in html
    assert "const [h0,...hz]=h.split" in html   # okruh za lomítkem zůstává (#stavby/skoly → #investice/skoly)
    assert "#stavby" not in html and "#casova-osa" not in html


def test_pisma_jsou_ve_webu_a_se_kopiruji(tmp_path, monkeypatch):
    import sys
    monkeypatch.setattr(sys, "argv", ["build", "--vystup", str(tmp_path)])
    build.main()
    for f in ("inter-latin.woff2", "inter-latin-ext.woff2", "OFL-Inter.txt"):
        assert (tmp_path / "fonts" / f).stat().st_size > 1000
    html = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert "url(/fonts/inter-latin.woff2)" in html  # absolutní cesta kvůli čistým adresám (#283)


def test_datova_json_a_cors_pro_modul_radnice(tmp_path, monkeypatch):
    """Modul /radnice/ na trebonaci.cz (#177): build vystaví prehled/ukazatele/beh.json
    do _site/data/ a _headers je zpřístupní cizí doméně (CORS), aby se denně aktualizovaly
    automaticky bez ručního uploadu do WordPressu."""
    import json
    import sys
    monkeypatch.setattr(sys, "argv", ["build", "--vystup", str(tmp_path)])
    build.main()
    for nazev in ("prehled", "ukazatele", "beh"):
        cesta = tmp_path / "data" / f"{nazev}.json"
        assert cesta.exists(), nazev
        json.loads(cesta.read_text(encoding="utf-8"))  # platné JSON
    hlavicky = (tmp_path / "_headers").read_text(encoding="utf-8")
    assert "/data/*" in hlavicky and "Access-Control-Allow-Origin: *" in hlavicky


def test_ciste_adresy_a_spa_fallback(tmp_path, monkeypatch):
    """Čisté adresy bez # (#283): router čte cestu (pathname), odkazy uvnitř jsou /cesta,
    #kotva zůstává vnitřní odkaz; SPA fallback zajišťuje Cloudflare Pages (bez _redirects)."""
    import sys
    monkeypatch.setattr(sys, "argv", ["build", "--vystup", str(tmp_path)])
    build.main()
    # SPA fallback dělá Cloudflare Pages sám (bez 404.html); _redirects s „/* /index.html 200“ by přepsal
    # i statické soubory (/data, /feed.xml, /fonts…) – nález Codexu v #307
    assert not (tmp_path / "_redirects").exists() and not (tmp_path / "404.html").exists()
    assert 'href="${r.odkaz}"' not in build.sestav()  # odkazy z dat (#akce) se převádějí na /akce
    assert 'href="#misto-' not in (build.KOREN / "web" / "site" / "mapa.js").read_text(encoding="utf-8")
    html = (tmp_path / "index.html").read_text(encoding="utf-8")
    # router podle cesty, ne podle #; reakce na popstate (zpět/vpřed)
    assert "function cesta()" in html and "location.pathname" in html
    assert 'addEventListener("popstate"' in html
    # navigační odkazy jsou /cesta
    assert 'href="/investice"' in html and 'href="/usneseni"' in html and 'href="/mapa"' in html
    # žádné routovací #odkazy nezůstaly (povolené jsou jen vnitřní kotvy)
    import re
    hashe = set(re.findall(r'href="#([a-z-]+)"', html))
    assert hashe <= {"paticka", "k-ceny", "projekty-seznam"}, hashe
    # aktiva absolutně, aby fungovala i na hluboké cestě (/investice/skoly)
    assert 'src="/obr/' in html and 'href="/feed.xml"' in html
    # pořád bez CDN
    assert "cdn." not in html and "fonts.googleapis" not in html and "Tailwind" not in html


def test_feed_je_soucasti_buildu(tmp_path, monkeypatch):
    """Odběr novinek bez serveru (#283): build vystaví feed.xml a stránka na něj odkazuje
    v hlavičce (autodiscovery) i v patičce."""
    import sys
    from xml.dom.minidom import parse
    monkeypatch.setattr(sys, "argv", ["build", "--vystup", str(tmp_path)])
    build.main()
    feed_cesta = tmp_path / "feed.xml"
    assert feed_cesta.exists()
    d = parse(str(feed_cesta))  # well-formed XML
    assert d.documentElement.tagName == "feed"
    html = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert 'type="application/atom+xml"' in html  # autodiscovery v <head>
    assert 'href="/feed.xml"' in html  # odkaz v patičce


def test_usneseni_pro_web_nese_okruhy():
    from web.build import usneseni_pro_web
    r = usneseni_pro_web([{"id": "u", "jednani_id": "x", "okruh": "skoly", "okruhy": ["skoly", "rozvoj_sprava"]}], [])
    assert r[0]["okruh"] == "skoly" and r[0]["okruhy"] == ["skoly", "rozvoj_sprava"]


def test_mapa_po_okruzich():
    html = build.sestav()
    assert 'okruhChips("mapa")' in html and "data-gtema" not in html
    assert '["investice","projekty","usneseni","mista","mapa"].includes(str)' in html   # okruh v adrese i pro mapu a časovou osu


def test_stranky_okruhu_maji_vsechny_pomocne_funkce():
    """Usnesení a Místa používají radekOkruhu a PROCEDURALNI; bez nich se stránka nevykreslí."""
    html = build.sestav()
    for jmeno in ("function radekOkruhu(", "const PROCEDURALNI=", "function blokStranky("):
        assert jmeno in html, jmeno
def test_kpi_investic_jen_z_dat():
    def p(faze, castka, neuplne=()):
        return {"faze": faze, "souhrn": {"celkova_cena_s_dph": {"castka": castka, "neuplne": list(neuplne)}}}
    projekty = [p("probiha", 1000000.5), p("probiha", 2000000.25, ["dodatek"]), p("probiha", None),
                p("dokonceno", 9999999.0), p("soutezi_se", 5.0), p("pripravuje_se", None)]
    k = build.kpi_investic(projekty, {"rok": 2026, "bez_rezervy_po_zmenach": 268436840.0})
    assert k["pocty"] == {"probiha": 3, "soutezi_se": 1, "pripravuje_se": 1, "dokonceno": 1, "celkem": 6}
    # sečtou se jen probíhající akce, dokončené a chystané ne
    assert k["cena_probihajicich"] == {"castka": 3000000.75, "akci": 3, "akci_s_cenou": 2, "neuplnych": 1,
                                       "druh": "smluvni", "s_dph": True}
    assert k["rozpocet"]["castka"] == 268436840.0 and k["rozpocet"]["rok"] == 2026
    assert build.kpi_investic([], None)["rozpocet"]["castka"] is None


def test_kpi_v_datech_odpovida_projektum():
    import json
    projekty = json.loads((build.KOREN / "data" / "projekty.json").read_text(encoding="utf-8"))
    k = build.kpi_investic(projekty, None)
    assert k["pocty"]["celkem"] == len(projekty) == sum(k["pocty"][f] for f in ("probiha", "soutezi_se", "pripravuje_se", "dokonceno"))


def test_investice_nema_nedolozene_ukazatele():
    html = build.sestav()
    for zakazane in ("termínová spolehlivost", "Termínová spolehlivost", "z toho dotace", "zpoždění"):
        assert zakazane not in html
    assert "Jak evidujeme investice" in html


def test_lhuta_ze_smlouvy_se_na_karte_investice_escapuje():
    """Review #255 (P1): citace lhůty ze smlouvy je text z dokumentu, do HTML se vkládá přes esc()."""
    import re
    html = build.sestav()
    radek = re.search(r'<dl class="ak-d">.*?</dl>', html, re.S).group(0)
    assert "${esc(t.h||t.pozn)}" in radek and "${esc(t.pozn)}" in radek


def test_posuvne_pruhy_maji_naznak_pokracovani():
    """#282: vodorovně posuvné pruhy (menu, hero okruhy, filtry) mají náznak, že pokračují –
    pravý okraj zeslábne (mask) a tenký posuvník místo úplně skrytého (scrollbar-width:none)."""
    html = build.sestav()
    assert "scrollbar-width:none" not in html  # skrytý posuvník bez náhrady je pryč
    # fade na pravém okraji aspoň u menu a hero pruhu okruhů
    assert html.count("mask-image:linear-gradient(to right") >= 3


def test_usneseni_v_okruhu_se_pocita_hlavnim_okruhem_jednou():
    """#282: stránka Usnesení počítá usnesení v hlavním okruhu (každé jednou), shodně s „V číslech“ –
    ne přes všechny okruhy (překryv dával u Bydlení a péče 11 vs 14, součet 139 vs 144)."""
    html = build.sestav()
    assert "const usnVOkruhu=(u,o)=>u.okruh===o" in html
    assert "u.okruhy.includes(o)" not in html  # dřívější překrývající se počítání je pryč


def test_prehled_dodatky_zmeny():
    """#283: přehled „Dodatky, co zdražují nebo mění termín" – rollup po akcích (navýšení vs. původní
    smlouva, posun termínu)."""
    html = build.sestav()
    assert "function dodatkyZmeny()" in html
    assert "Dodatky, co zdražují nebo mění termín" in html
    assert "oproti původní smlouvě" in html
    assert "s DPH" in html


def test_dodatky_zmeny_pocita_navyseni(tmp_path):
    """#283: navýšení oproti původní smlouvě (s DPH), snížení, neznámé ceny, termíny."""
    import json
    import re
    import shutil
    import subprocess
    import pytest
    if not shutil.which("node"):
        pytest.skip("node není k dispozici")
    html = build.sestav()
    m = re.search(r"function dodatkyRadky\(projekty\).*?\n\}\n", html, re.S)
    assert m

    def cast(puv, po, dodatky):
        return {"puvodni": {"s_dph": puv} if puv is not None else None,
                "cena_po_dodatcich_s_dph": po, "dodatky": dodatky}
    projekty = [
        {"id": "a", "casti": [cast(1000, 1500, [{}]), cast(1000, 1100, [{}])]},  # +600 z 2000 = 30 %
        {"id": "b", "casti": [cast(1000, 800, [{}])]},                              # snížení
        {"id": "c", "casti": [cast(None, 500, [{}])]},                              # neznámá původní cena
        {"id": "d", "casti": [cast(1000, 1000, [{"jen_termin": True}])]},          # jen posun termínu
        {"id": "e", "casti": [cast(1000, 1200, [])]},                               # bez dodatků
        {"id": "f", "casti": [cast(1000, 1010, [{}])]},                             # +1 %
    ]
    js = (m.group(0) + "console.log(JSON.stringify(dodatkyRadky(" + json.dumps(projekty) + ")"
          ".map(r=>({id:r.p.id,navy:r.navy,pct:r.pct,nd:r.nd,term:r.term}))));")
    f = tmp_path / "t.js"
    f.write_text(js, encoding="utf-8")
    out = json.loads(subprocess.run(["node", str(f)], capture_output=True, text=True, check=True).stdout)
    assert out == [
        {"id": "a", "navy": 600, "pct": 30, "nd": 2, "term": False},
        {"id": "f", "navy": 10, "pct": 1, "nd": 1, "term": False},
        {"id": "d", "navy": 0, "pct": 0, "nd": 1, "term": True},
    ]


def test_karta_ma_nahlasit_chybu():
    """#283: karta akce má odkaz „Našli jste chybu?" – mailto na info@trebonaci.cz s předvyplněným názvem."""
    html = build.sestav()
    assert "mailto:info@trebonaci.cz" in html
    assert "Našli jste chybu" in html


def test_karta_srovnani_vs_plan():
    """#283 (cesta b): karta akce ukazuje u ceny „X % vs plán" tam, kde je samostatný rozpočet i cena."""
    html = build.sestav()
    assert "% vs plán" in html
    assert ".vp.pod{color" in html and ".vp.nad{color" in html


def test_karta_procento_vs_plan_vypocet():
    """#283: procento vs plán se skutečně spočítá (znaménko, vynechání při chybějící částce)."""
    import json
    import re
    import shutil
    import subprocess

    import pytest

    if not shutil.which("node"):
        pytest.skip("node není k dispozici")
    html = build.sestav()
    m = re.search(r"const procVsPlan=.*?;\n", html)
    assert m, "funkce procVsPlan v šabloně chybí"
    kod = m.group(0) + "console.log(JSON.stringify([procVsPlan(110,100),procVsPlan(80,100),procVsPlan(100,100),procVsPlan(null,100),procVsPlan(100,null),procVsPlan(100,0)]))"
    out = subprocess.run(["node", "-e", kod], capture_output=True, text=True, check=True).stdout
    assert json.loads(out) == [10, -20, 0, None, None, None]


def test_prehled_akce_po_terminu():
    """#283: přehled „Akce po termínu" – stavby po smluvním termínu, co podle dokladů běží, s poctivým
    caveatem (skutečný postup prací v datech nemáme)."""
    html = build.sestav()
    assert "function poTerminu()" in html
    assert "Akce po termínu" in html
    assert "Skutečný postup prací v datech nemáme" in html


def test_barvy_okruhu_jsou_v_css_i_v_js_pro_kazdy_okruh():
    """Každý okruh má svou barvu v CSS (.o-<id>) i v JS (pruh rozložení) a obě sady se shodují."""
    import re

    import yaml

    html = build.SABLONA.read_text(encoding="utf-8")
    okruhy = yaml.safe_load((build.KOREN / "config" / "okruhy.yaml").read_text(encoding="utf-8"))["okruhy"]
    js = re.search(r"const BARVY_OKRUHU=\{(.*?)\};", html).group(1)
    barvy_js = dict(re.findall(r"(\w+):\"(#[0-9a-f]{6})\"", js))
    for o in okruhy:
        css = re.search(r"\.o-%s\{--ok:(#[0-9a-f]{6});--ok-tint:(#[0-9a-f]{6});--ok-ink:(#[0-9a-f]{6});--ok-tma:(#[0-9a-f]{6})\}" % o["id"], html)
        assert css, f"okruh {o['id']} nemá v CSS třídu .o-{o['id']}"
        assert barvy_js.get(o["id"]) == css.group(1), f"okruh {o['id']} má v JS jinou barvu než v CSS"
    assert len(barvy_js) == len(okruhy)
    assert len({c for c in barvy_js.values()}) == len(okruhy), "dva okruhy mají stejnou barvu"


def test_pripominky_24_11_filtr_menu_a_rozbalovani_stavu():
    """Připomínky 24. 11.: filtr nemění svislý posun, menu je lepkavé, stavy se rozbalují samostatně."""
    html = build.sestav()
    # filtr: render si pamatuje posun a při stejné stránce ho vrací (žádný skok na začátek)
    assert "yPosun=window.scrollY" in html and "function posun2(pred,nyni)" in html
    # nahoru se jde jen při přechodu na jinou stránku (posun2), na kartu akce a na kartu projektu v zásobníku (#348)
    assert html.count("window.scrollTo(0,0)") == 3
    # menu je samostatný prvek za hlavičkou, aby lepkavost platila pro celou stránku
    assert '</header>\n<nav id="menu"' in html
    assert "nav#menu.skryte{transform:translateY(-100%)}" in html
    # stavy na Investicích se rozbalují každý zvlášť
    assert '<details class="stav"' in html and 'Zobrazit další (${pocet-2})' in html
    assert '["Projektuje se",seznam,prip],["Hotovo",mrizka,hot],["Náměty ze Strategického plánu",namety,nam]' in html


def test_vyberove_rizeni_je_soutez_na_dodavatele_stavby():
    """Krok „Výběrové řízení“ v pruhu fází bere soutěž na dodavatele stavby (role==="stavba"),
    ne první soutěž bez ohledu na roli – ta u akcí s výběrkem na PD ukazovala datum výběrka na projekt.
    Regrese k #270."""
    import re
    html = build.sestav()
    telo = re.search(r"function pruhFazi\(p\)\{(.*?)\n\}", html, re.S)
    assert telo, "funkce pruhFazi ve webu chybí"
    telo = telo.group(1)
    # „Výběrové řízení“ se počítá z proměnné soutez
    assert '["Výběrové řízení",soutez?.datum' in telo
    # a ta filtruje soutěže na roli stavba a vynechává zrušené
    assert 'const soutez=' in telo
    sout = re.search(r"const soutez=(.*?);", telo).group(1)
    assert 'e.typ==="soutez"' in sout and 'e.role==="stavba"' in sout and '!e.zruseno' in sout
    # původní chyba: první soutěž bez ohledu na roli
    assert 'prvni("soutez")' not in telo


def test_harmonogram_filtr_stavu_a_oddeleni_v_kategoriich():
    """Harmonogram (návrh 25. 11.): filtr podle stavu (vše/běžící/plánované/dokončené) a oddělení stavů
    uvnitř kategorie; jen z dat harmonogramu, nic vymyšleného."""
    html = build.sestav()
    # stavový filtr a jeho logika
    assert "function harmFiltr" in html
    # přestavba 7. 12. 2026: dlaždice se součty jsou zároveň filtrem stavu (žádná druhá řada tlačítek)
    assert 'class="pj-kpi"' in html and "class=\"harm-tabs\"" not in html
    for s, n in (("beh", "Staví se"), ("plan", "Připravuje se"), ("hot", "Hotovo")):
        assert f'dl("{s}","{n}"' in html
    # osa: výchozí okno od loňska, celé období na přepnutí; skluz jen z termínu ve smlouvě
    assert 'const OD=HARM_CELE?"2023-01-01":(rok-1)+"-01-01"' in html and "function harmRozsah()" in html
    assert 'td?.druh==="datum"' in html and "po termínu ${pl(dni" in html
    assert "%  hotovo" not in html and "postup prací" not in html.split("function harmonogram(){")[1].split("function cisla")[0]
    # stav řádku a oddělené podskupiny v kategorii
    assert "const stavRadku=" in html and 'data-stav="${stavRadku(r)}"' in html
    assert 'class="sub" data-stav=' in html and 'class="sub-h"' in html
    assert 'class="harm" data-f="vse"' in html
    # pořád bez CDN
    assert "cdn." not in html and "fonts.googleapis" not in html and "Tailwind" not in html


def test_detail_investice_v2_jen_dolozena_data():
    """Nový layout karty investice (návrh 24. 11.): bohatší vzhled, ale jen doložená data –
    skluz termínu a zaplaceno dle E-ZAK (jen když souhlasí s cenou), rozpad nákladů ze skladby,
    zástupná ilustrace (ne vizualizace stavby). Žádné odhadované procento postupu."""
    html = build.sestav()
    # doložitelné metriky místo odhadovaného „% postupu"
    assert "function postupVeta(p)" in html
    assert "souhlas_zaplaceno" in html  # zaplaceno se ukáže jen když souhlasí se smluvní cenou
    assert "Skutečný postup prací v datech není" in html  # fyzický postup se netvrdí
    # rozpad nákladů jde ze souhrnu, ne z ručních čísel
    assert "function rozpadNakladu(p)" in html and "skladba_s_dph" in html
    # zástupná ilustrace dle okruhu, s možností nahradit reálným foto (p.foto)
    assert "Zástupná ilustrace" in html and "p.foto" in html
    # feed s filtrem
    assert "function histFiltr" in html and 'data-kind=' in html
    # pořád bez CDN
    assert "cdn." not in html and "fonts.googleapis" not in html and "Tailwind" not in html


def test_stranka_dodavatele():
    """Proklik z jména dodavatele na stránku dodavatele se součtem jeho zakázek (#283, B4).
    Sčítají se jen smluvní ceny z částí akcí (registr/E-ZAK), odděleně od rozpočtu; fyzické
    osoby bez jména se do odkazu nedávají (zůstávají anonymní)."""
    html = build.sestav()
    # stránka a její směrování
    assert "function strankaDodavatele(" in html
    assert 'str==="dodavatel"' in html  # route v renderObsah
    # agregace z částí akcí, oddělená od rozpočtu
    assert "function DODget(" in html and "cena_po_dodatcich_s_dph" in html
    assert "Dodavatel města" in html
    # proklik z karty i z detailu jde přes dodOdkaz; anonymní FO se nelinkuje
    assert "const dodOdkaz=" in html and "/dodavatel/" in html
    assert 'jm==="fyzická osoba"' in html
    # pořád bez CDN
    assert "cdn." not in html and "fonts.googleapis" not in html and "Tailwind" not in html


def test_dodavatel_soucet_cen(tmp_path):
    """Součet zakázek dodavatele (#283, B4; nález Codexu v #307): cena po dodatcích, jinak původní s DPH;
    části bez ceny se nesčítají; fyzická osoba se nevypisuje; stejný dodavatel napříč akcemi se sloučí."""
    import json, re, shutil, subprocess
    import pytest
    if not shutil.which("node"):
        pytest.skip("node není k dispozici")
    html = build.sestav()
    kod = "".join(re.search(p, html, re.S).group(0) for p in (
        r"const dodSlug=.*?;\n", r"let _DOD=null;\nfunction DODget\(\).*?return _DOD;\}"))
    P = [{"id": "a", "nazev": "A", "okruh": "x", "casti": [
            {"dodavatel": "Stavby s.r.o.", "role": "stavba", "cena_po_dodatcich_s_dph": 1500, "puvodni": {"s_dph": 1000}},
            {"dodavatel": "Projekt a.s.", "role": "projekt", "cena_po_dodatcich_s_dph": None, "puvodni": {"s_dph": 200}},
            {"dodavatel": "fyzická osoba", "role": "bozp", "puvodni": {"s_dph": 50}}]},
         {"id": "b", "nazev": "B", "okruh": "x", "casti": [
            {"dodavatel": "Stavby s.r.o.", "role": "stavba", "puvodni": {"s_dph": 700}},
            {"dodavatel": "Stavby s.r.o.", "role": "stavba", "puvodni": None}]}]
    js = (f"const P={json.dumps(P, ensure_ascii=False)};const kdo=d=>d;" + kod +
          ";const d=DODget();console.log(JSON.stringify(Object.values(d).map(x=>[x.slug,x.total,x.polozky.length])));")
    f = tmp_path / "t.js"
    f.write_text(js, encoding="utf-8")
    out = json.loads(subprocess.run(["node", str(f)], capture_output=True, text=True, check=True).stdout)
    assert sorted(out) == [["projekt-a-s", 200, 1], ["stavby-s-r-o", 2200, 3]]


def test_vnitrni_odkazy_bez_hash():
    """Po přechodu na čisté adresy (#307) nesmí nová část webu odkazovat na akci přes #id (přehled dodatků #302)."""
    import re
    html = build.sestav()
    assert not re.search(r'href="#\$\{(?:r\.)?p\.id\}"', html)


def test_dodatky_neuplna_cena_a_termin_s_cenou(tmp_path):
    """Nálezy Codexu (P2) v #302: dodatek bez ceny → „nejméně“; termín i u dodatku, který mění cenu."""
    import json, re, shutil, subprocess
    import pytest
    if not shutil.which("node"):
        pytest.skip("node není k dispozici")
    m = re.search(r"function dodatkyRadky\(projekty\).*?\n\}\n", build.sestav(), re.S)
    projekty = [
        {"id": "a", "casti": [{"puvodni": {"s_dph": 1000}, "cena_po_dodatcich_s_dph": 1200,
                               "neuplne_cena_po_dodatcich_s_dph": ["dodatek č. 1 bez ceny"], "dodatky": [{}, {}]}]},
        {"id": "b", "casti": [{"puvodni": {"s_dph": 1000}, "cena_po_dodatcich_s_dph": 1100,
                               "dodatky": [{"duvod": {"text": "vícepráce (a změna termínu dokončení)"}}]}]},
    ]
    js = m.group(0) + "console.log(JSON.stringify(dodatkyRadky(" + json.dumps(projekty) + ").map(r=>[r.p.id,r.neu,r.term])));"
    f = tmp_path / "t.js"
    f.write_text(js, encoding="utf-8")
    out = json.loads(subprocess.run(["node", str(f)], capture_output=True, text=True, check=True).stdout)
    assert out == [["a", True, False], ["b", False, True]]


def test_karta_projektu_v_zasobniku():
    """#348: připravovaný projekt má vlastní kartu na /priprava-<id>, seznam na ni odkazuje a šablona částky nesčítá."""
    html = build.sestav()
    assert "function kartaPripravy(x)" in html
    assert 'if(h.startsWith("priprava-")){const x=zVse().find(' in html
    assert 'href="/priprava-${esc(x.id)}"' in html
    karta = html[html.index("function kartaPripravy(x)"):html.index("function zasobnik(){")]
    assert "sm.s_dph+" not in karta and "sm.bez_dph+" not in karta


def test_karta_pripravy_napady_a_presmerovani():
    """#350: blok nápadů na kartě, odznak v seznamu a přesměrování na kartu investice."""
    html = build.sestav()
    assert 'class="kp-napady"' in html and 'class="zn-napad"' in html
    assert "projekt přešel do investic (#350)" in html


def test_karta_realizovaneho_projektu():
    """#350: realizovaný projekt ze zásobníku má kartu (odkazují na něj nápady), jen ho nevypisuje seznam."""
    html = build.sestav()
    assert 'const zVse=()=>Z.filter(x=>x.typ==="polozka");' in html
    assert 'const x=zVse().find(y=>"priprava-"+y.id===h)' in html
    assert "stavba má ukončené plnění" in html and 'const hotovo=x.faze==="realizovano",krok=hotovo?4:1;' in html
    assert '(x.stavby||[]).filter(z=>z.stav==="ukončeno plnění")' in html   # doklad o dokončení (Codex #355)


def test_napady_na_karte_investice():
    """#350: blok nápadů občanů sdílí karta přípravy i karta investice."""
    html = build.sestav()
    assert "function blokNapadu(napady)" in html
    assert "${blokNapadu(p.napady)}" in html and "${blokNapadu(x.napady)}" in html


def test_stupen_pripravy_citace_a_nevime():
    """Stupeň z textu smlouvy má citaci; u obecného „projektu“ karta nepíše „zatím ne“, ale „nevíme“."""
    html = build.sestav()
    assert 'const obecnyProjekt=x.pripravenost.stupen==="projekt";' in html
    assert 'Podle textu smlouvy (${x.pripravenost.citace.strana?"str. "+x.pripravenost.citace.strana:' in html
    # citace ze skenu bez čísla strany (OCR Hlídače státu, 16. 12. 2026) nesmí ukázat „str. null“
    assert '"sken převedený na text Hlídačem státu"' in html
    assert '${t.strana?"strana "+t.strana:"text naskenované smlouvy na Hlídači státu"}' in html


def test_ilustracni_obrazky_akci():
    """#396: každý obrázek má akci, popis pro nevidomé, obě velikosti do 250 kB a na kartě štítek, že jde o AI ilustraci."""
    import json
    slozka = build.SABLONA.parent / "obr" / "akce"
    popisy = json.loads((slozka / "popisy.json").read_text(encoding="utf-8"))
    akce = {p["id"] for p in json.loads((build.KOREN / "data" / "projekty.json").read_text(encoding="utf-8"))}
    assert popisy and set(popisy) <= akce
    ocekavane = {f"{i}-{s}.webp" for i in popisy for s in (640, 1280)}
    assert {f.name for f in slozka.glob("*.webp")} == ocekavane
    for f in slozka.glob("*.webp"):
        assert f.stat().st_size <= 250_000, f.name
    for i, x in popisy.items():
        assert x["popis"].endswith("."), i
        assert set(x.get("faze", [])) <= {"pripravuje_se", "soutezi_se", "probiha", "dokonceno"}, i
    assert len({x["popis"] for x in popisy.values()}) == len(popisy)   # žádný popis zkopírovaný od jiné akce
    html = build.sestav()
    assert "Ilustrační obrázek (AI)" in html and popisy["auto-vz-970"]["popis"] in html
